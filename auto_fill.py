"""ITS course/lecturer questionnaire helper.

Safe by default: read-only preview unless --submit is supplied. Even with
--submit, every course and lecturer submission requires a separate interactive
confirmation. This script never logs credentials or session-cookie values.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import logging
import os
import re
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urljoin

import requests
from bs4 import BeautifulSoup
from Crypto.Cipher import PKCS1_v1_5
from Crypto.PublicKey import RSA

try:
    import settings as _settings
except ImportError:
    _settings = None

CLIENT_ID = getattr(_settings, "CLIENT_ID", "")
DEFAULT_PENILAIAN = getattr(_settings, "DEFAULT_PENILAIAN", 3)
SCORE_SCALE_CONFIRMED = getattr(_settings, "SCORE_SCALE_CONFIRMED", False)
NONCE = getattr(_settings, "NONCE", "")
NRP = getattr(_settings, "NRP", "")
PASSWORD = getattr(_settings, "PASSWORD", "")
SEMESTER_TERM = getattr(_settings, "SEMESTER_TERM", "")
STATE = getattr(_settings, "STATE", "")
TAHUN_AJARAN = getattr(_settings, "TAHUN_AJARAN", "")
PROXY_URL = getattr(_settings, "PROXY_URL", None)
REQUEST_TIMEOUT = getattr(_settings, "REQUEST_TIMEOUT", (5, 20))
ATTEMPT_LEDGER_PATH = Path(__file__).with_name("submission_attempts.sqlite3")

LOG = logging.getLogger("its_ipd")
LOGIN_URL = "https://my.its.ac.id/signin"
COURSE_URL = "https://akademik.its.ac.id/ipd_kuesionermk.php"
LECTURER_URL = "https://akademik.its.ac.id/ipd_kuesionerdosen.php"
PORTAL_HOME = "https://akademik.its.ac.id/home.php"


def encrypt(username: str, password: str, public_key_pem: str) -> str:
    """Encrypt credentials using the portal's documented legacy RSA format."""
    public_key = RSA.import_key(public_key_pem)
    cipher = PKCS1_v1_5.new(public_key)
    payload = {"u": username, "p": password, "dm": "", "ps": ""}
    encrypted = cipher.encrypt(json.dumps(payload).encode("utf-8"))
    return base64.b64encode(encrypted).decode("ascii")


def request(
    session: requests.Session, method: str, url: str, **kwargs: Any
) -> requests.Response:
    kwargs.setdefault("timeout", REQUEST_TIMEOUT)
    kwargs.setdefault("verify", True)
    response = session.request(method, url, **kwargs)
    response.raise_for_status()
    return response


def login(session: requests.Session) -> None:
    query = urlencode({
        "response_type": "code",
        "redirect_uri": "https://portal.its.ac.id/api/auth",
        "client_id": CLIENT_ID,
        "nonce": NONCE,
        "state": STATE,
        "scope": "group resource role openid",
    })
    response = request(session, "GET", f"{LOGIN_URL}?{query}")
    soup = BeautifulSoup(response.text, "html.parser")
    field = soup.find("input", {"id": "pubkey"})
    if field is None or not field.get("value"):
        raise RuntimeError("Portal did not provide its public-key field.")
    public_key = field["value"].replace("\t", "")
    encrypted_content = encrypt(NRP, PASSWORD, public_key)
    response = request(
        session,
        "POST",
        LOGIN_URL,
        data={
            "client_id": CLIENT_ID,
            "response_type": "code",
            "scope": "group resource role openid",
            "state": STATE,
            "prompt": "",
            "redirect_uri": "https://portal.its.ac.id/api/auth",
            "nonce": NONCE,
            "content": encrypted_content,
            "password_state": True,
            "device_method": "",
        },
        allow_redirects=True,
    )
    if "portal.its.ac.id" not in response.url:
        raise RuntimeError("Login did not reach the expected ITS portal callback.")
    LOG.info("Login completed; session established (cookie values withheld).")


def get_courses(session: requests.Session) -> list[tuple[str, str]]:
    request(session, "GET", PORTAL_HOME, allow_redirects=True)
    response = request(session, "GET", COURSE_URL, allow_redirects=True)
    soup = BeautifulSoup(response.text, "html.parser")
    select = soup.find("select", {"name": "mk_kuesioner", "id": "mk_kuesioner"})
    if select is None:
        raise RuntimeError("Course selector was not found; refusing to guess course IDs.")
    courses = []
    for option in select.find_all("option"):
        code = (option.get("value") or "").strip()
        detail = option.get_text(" ", strip=True)
        if code and detail and not option.has_attr("disabled"):
            courses.append((code, detail))
    if not courses:
        raise RuntimeError("No selectable courses were returned by the portal.")
    return courses


def change_to_course(session: requests.Session, code: str) -> bool:
    response = request(
        session,
        "POST",
        COURSE_URL,
        data={
            "semesterTerm": SEMESTER_TERM,
            "thnAjaran": TAHUN_AJARAN,
            "act": "mkchange",
            "key": "",
            "scroll": "",
            "page": "1",
            "sort": "1",
            "filter": "",
            "mk_kuesioner": code,
        },
    )
    if "Anda sudah mengisi kuesioner untuk matakuliah ini" in response.text:
        return False
    return True


def submit_course(session: requests.Session) -> requests.Response:
    return request(
        session,
        "POST",
        COURSE_URL,
        data={
            "act": "inputKuesioner",
            **{f"MK{i}": DEFAULT_PENILAIAN for i in range(1, 11)},
            "txtKomentar": "",
            "chkPermanent": "1",
            "button": "SIMPAN",
        },
    )


def get_lecturers(session: requests.Session, code: str) -> list[dict[str, str]]:
    response = request(
        session,
        "POST",
        COURSE_URL,
        data={
            "semesterTerm": SEMESTER_TERM,
            "thnAjaran": TAHUN_AJARAN,
            "act": "mkchange",
            "key": "",
            "scroll": "",
            "page": "1",
            "sort": "1",
            "filter": "",
            "mk_kuesioner": code,
        },
    )
    soup = BeautifulSoup(response.text, "html.parser")
    form = soup.find("form", {"name": "form2", "id": "form2"})
    if form is None:
        raise RuntimeError(f"Lecturer form not found for course {code}.")
    table = form.find("table", {"class": "FilterBox"})
    if table is None:
        raise RuntimeError(f"Lecturer table not found for course {code}.")
    lecturers = []
    for row in table.find_all("tr"):
        link = row.find("a", href=True)
        name = row.get_text(" ", strip=True)
        if link and "Isi Kuesioner" not in name:
            lecturers.append({"path": link["href"], "name": name})
    return lecturers


def change_to_lecturer(session: requests.Session, path: str) -> tuple[bool, str]:
    response = request(session, "GET", urljoin("https://akademik.its.ac.id/", path))
    if "Anda sudah mengisi kuesioner untuk dosen di matakuliah ini" in response.text:
        return False, "already completed"
    soup = BeautifulSoup(response.text, "html.parser")
    form = soup.find("form", {"name": "form2", "id": "form2"})
    heading = form.find("h3") if form else None
    name = heading.get_text(" ", strip=True) if heading else "lecturer (name unavailable)"
    return True, name


def submit_lecturer(session: requests.Session) -> requests.Response:
    return request(
        session,
        "POST",
        LECTURER_URL,
        data={
            "act": "inputKuesioner",
            **{f"DO{i}": DEFAULT_PENILAIAN for i in range(1, 11)},
            "txtKomentar": "",
            "chkPermanent": "1",
            "button": "SIMPAN",
        },
    )


def confirm_submission(enabled: bool, description: str, input_fn=input) -> bool:
    """Require the explicit --submit flag and a separate yes for each item."""
    if not enabled:
        return False
    answer = input_fn(f"Submit questionnaire for {description}? Type YES to confirm: ")
    return answer.strip() == "YES"


def reserve_submission_attempt(item_type: str, item_id: str) -> str:
    """Persist a one-attempt reservation before sending a live submission POST."""
    if item_type not in {"course", "lecturer"} or not item_id.strip():
        raise ValueError("A valid submission item type and ID are required.")
    account_hash = hashlib.sha256(NRP.encode("utf-8")).hexdigest()
    attempt_id = str(uuid.uuid4())
    with sqlite3.connect(ATTEMPT_LEDGER_PATH) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS submission_attempts (
                account_hash TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                semester_term TEXT NOT NULL,
                item_type TEXT NOT NULL,
                item_id TEXT NOT NULL,
                attempt_id TEXT NOT NULL UNIQUE,
                state TEXT NOT NULL,
                created_at TEXT NOT NULL,
                http_status INTEGER,
                PRIMARY KEY (account_hash, academic_year, semester_term, item_type, item_id)
            )
            """
        )
        try:
            db.execute(
                """
                INSERT INTO submission_attempts
                    (account_hash, academic_year, semester_term, item_type, item_id,
                     attempt_id, state, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'reserved', ?)
                """,
                (
                    account_hash, str(TAHUN_AJARAN), str(SEMESTER_TERM),
                    item_type, item_id, attempt_id, datetime.now(timezone.utc).isoformat(),
                ),
            )
        except sqlite3.IntegrityError as exc:
            row = db.execute(
                """
                SELECT attempt_id, state, http_status FROM submission_attempts
                WHERE account_hash=? AND academic_year=? AND semester_term=?
                  AND item_type=? AND item_id=?
                """,
                (account_hash, str(TAHUN_AJARAN), str(SEMESTER_TERM), item_type, item_id),
            ).fetchone()
            state = row[1] if row else "unknown"
            attempt = row[0] if row else "unknown"
            raise RuntimeError(
                f"Submission attempt already recorded (state={state}, attempt_id={attempt}). "
                "Verify the official portal before any manual ledger reset; automatic retry is blocked."
            ) from exc
    return attempt_id


def update_submission_attempt(attempt_id: str, state: str, http_status: int | None = None) -> None:
    if state not in {"response_received", "portal_verified"}:
        raise ValueError("Invalid submission-attempt state.")
    with sqlite3.connect(ATTEMPT_LEDGER_PATH) as db:
        result = db.execute(
            "UPDATE submission_attempts SET state=?, http_status=? WHERE attempt_id=?",
            (state, http_status, attempt_id),
        )
        if result.rowcount != 1:
            raise RuntimeError("Submission attempt reservation was not found.")


def validate_settings() -> None:
    if _settings is None:
        raise RuntimeError("Missing settings.py. Copy settings.example.py locally; never commit settings.py.")
    required = {
        "CLIENT_ID": CLIENT_ID, "NONCE": NONCE, "STATE": STATE, "NRP": NRP, "PASSWORD": PASSWORD,
        "TAHUN_AJARAN": TAHUN_AJARAN, "SEMESTER_TERM": SEMESTER_TERM,
    }
    placeholders = {"", "XXX", "REPLACE_WITH_VALUE", "YOUR_STUDENT_ID", "YOUR_PASSWORD"}
    missing = [name for name, value in required.items() if not value or str(value).strip() in placeholders or "REPLACE_" in str(value)]
    if missing:
        raise RuntimeError("Configure these settings before login: " + ", ".join(missing))
    if not re.fullmatch(r"20\d{2}", str(TAHUN_AJARAN)):
        raise RuntimeError("TAHUN_AJARAN must be the current four-digit academic year.")
    if str(SEMESTER_TERM) not in {"1", "2"}:
        raise RuntimeError("SEMESTER_TERM must be 1 or 2.")
    if not isinstance(DEFAULT_PENILAIAN, int) or not 1 <= DEFAULT_PENILAIAN <= 5:
        raise RuntimeError("DEFAULT_PENILAIAN must be an integer from 1 to 5; verify the portal's current scale.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live-preview",
        action="store_true",
        help="Log in and read current portal status without submitting anything.",
    )
    parser.add_argument(
        "--submit",
        action="store_true",
        help="Enable per-course/per-lecturer interactive submissions. Requires a separate exact YES for each item.",
    )
    parser.add_argument("--limit", type=int, default=None, help="Limit courses processed (testing).")
    parser.add_argument("--debug", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(levelname)s: %(message)s",
    )
    if args.limit is not None and args.limit < 1:
        raise ValueError("--limit must be positive")
    if not args.live_preview and not args.submit:
        LOG.info("Offline preview only: no credentials read, no login, and no network requests. Use --live-preview for an explicit read-only portal check.")
        return 0
    validate_settings()
    if args.submit and not SCORE_SCALE_CONFIRMED:
        raise RuntimeError("Before submitting, verify the live portal score scale and set SCORE_SCALE_CONFIRMED = True in local settings.py.")
    with requests.Session() as session:
        session.trust_env = False
        session.verify = True
        if PROXY_URL:
            session.proxies.update({"http": PROXY_URL, "https": PROXY_URL})
        login(session)
        courses = get_courses(session)
        if args.limit is not None:
            courses = courses[:args.limit]

        for code, detail in courses:
            course_pending = change_to_course(session, code)
            LOG.info("Course: %s (%s); pending=%s", detail, code, course_pending)
            if course_pending and confirm_submission(
                args.submit,
                f"course {detail} [{code}] (10 answers={DEFAULT_PENILAIAN}; comment blank)",
            ):
                attempt_id = reserve_submission_attempt("course", code)
                response = submit_course(session)
                update_submission_attempt(attempt_id, "response_received", response.status_code)
                pending_after = change_to_course(session, code)
                if not pending_after:
                    update_submission_attempt(attempt_id, "portal_verified", response.status_code)
                    LOG.info("Course submission portal state verified (attempt %s).", attempt_id)
                else:
                    LOG.warning("Course response received but portal completion is not verified; automatic retry is blocked (attempt %s).", attempt_id)
            elif course_pending:
                LOG.info("Course submission skipped (dry-run or not confirmed).")

            for lecturer in get_lecturers(session, code):
                pending, name = change_to_lecturer(session, lecturer["path"])
                if not pending:
                    LOG.info("Lecturer already completed: %s", name)
                    continue
                LOG.info("Lecturer: %s; pending=True", name)
                if confirm_submission(
                    args.submit,
                    f"lecturer {name} for {detail} (10 answers={DEFAULT_PENILAIAN}; comment blank)",
                ):
                    lecturer_attempt_id = reserve_submission_attempt("lecturer", lecturer["path"])
                    response = submit_lecturer(session)
                    update_submission_attempt(lecturer_attempt_id, "response_received", response.status_code)
                    pending_after, _ = change_to_lecturer(session, lecturer["path"])
                    if not pending_after:
                        update_submission_attempt(lecturer_attempt_id, "portal_verified", response.status_code)
                        LOG.info("Lecturer submission portal state verified (attempt %s).", lecturer_attempt_id)
                    else:
                        LOG.warning("Lecturer response received but portal completion is not verified; automatic retry is blocked (attempt %s).", lecturer_attempt_id)
                else:
                    LOG.info("Lecturer submission skipped (dry-run or not confirmed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
