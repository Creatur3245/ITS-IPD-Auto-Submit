#!/usr/bin/env python3
"""Review and, only with explicit opt-in, submit ITS course/lecturer evaluations.

Default behavior is dry-run. Use --submit to request submissions; the program
then requires the operator to type SUBMIT before sending evaluation forms.
Credentials belong in the ignored settings.py file, never in source control.
"""
from __future__ import annotations

import argparse
import logging
from typing import List, Tuple
from urllib.parse import urlencode

import requests
from bs4 import BeautifulSoup
from Crypto.Cipher import PKCS1_v1_5
from Crypto.PublicKey import RSA

import settings

LOGGER = logging.getLogger("its_ipd")
REQUEST_TIMEOUT_SECONDS = 30
LOGIN_URL = "https://my.its.ac.id/signin"
PORTAL_URL = "https://portal.its.ac.id/api/auth"
ACADEMIC_URL = "https://akademik.its.ac.id"


def encrypt(username: str, password: str, public_key_pem: str) -> str:
    """Encrypt the portal's expected credential payload with its supplied key."""
    public_key = RSA.import_key(public_key_pem)
    cipher = PKCS1_v1_5.new(public_key)
    payload = {
        "u": username,
        "p": password,
        "dm": "",
        "ps": "",
    }
    encrypted = cipher.encrypt(__import__("json").dumps(payload).encode("utf-8"))
    import base64

    return base64.b64encode(encrypted).decode("ascii")


def validate_settings() -> None:
    required = (
        "CLIENT_ID",
        "NONCE",
        "STATE",
        "NRP",
        "PASSWORD",
        "DEFAULT_PENILAIAN",
        "TAHUN_AJARAN",
        "SEMESTER_TERM",
    )
    missing = [name for name in required if not getattr(settings, name, None)]
    if missing:
        raise RuntimeError(
            "Missing required settings in ignored settings.py: " + ", ".join(missing)
        )
    score = settings.DEFAULT_PENILAIAN
    if not isinstance(score, int) or not 1 <= score <= 5:
        raise ValueError("DEFAULT_PENILAIAN must be an integer from 1 through 5.")


def login(client: requests.Session) -> None:
    query = urlencode(
        {
            "response_type": "code",
            "redirect_uri": PORTAL_URL,
            "client_id": settings.CLIENT_ID,
            "nonce": settings.NONCE,
            "state": settings.STATE,
            "scope": "group resource role openid",
        }
    )
    response = client.get(
        f"{LOGIN_URL}?{query}", timeout=REQUEST_TIMEOUT_SECONDS
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    key_input = soup.find("input", {"id": "pubkey"})
    if not key_input or not key_input.get("value"):
        raise RuntimeError("Login page did not provide the expected public key.")
    public_key = key_input["value"].replace("\t", "")

    encrypted_content = encrypt(settings.NRP, settings.PASSWORD, public_key)
    response = client.post(
        LOGIN_URL,
        data={
            "client_id": settings.CLIENT_ID,
            "response_type": "code",
            "scope": "group resource role openid",
            "state": settings.STATE,
            "prompt": "",
            "redirect_uri": PORTAL_URL,
            "nonce": settings.NONCE,
            "content": encrypted_content,
            "password_state": True,
            "device_method": "",
        },
        allow_redirects=True,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    # Never log cookie values: they are bearer credentials.
    cookie_names = [cookie.name for cookie in client.cookies]
    LOGGER.info("Login request completed; session cookie names: %s", cookie_names)


def get_courses(client: requests.Session) -> Tuple[List[str], List[str]]:
    response = client.get(
        f"{ACADEMIC_URL}/home.php",
        allow_redirects=True,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    response = client.get(
        f"{ACADEMIC_URL}/ipd_kuesionermk.php",
        allow_redirects=True,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    select = soup.find("select", {"name": "mk_kuesioner", "id": "mk_kuesioner"})
    if select is None:
        raise RuntimeError("Course selector was not found; portal markup may have changed.")

    options = [
        option
        for option in select.find_all("option")
        if option.get("value") and option.get_text(strip=True)
    ]
    codes = [option["value"] for option in options]
    details = [option.get_text(" ", strip=True) for option in options]
    if len(codes) != len(details):
        raise RuntimeError("Course code/detail counts do not match.")
    for code, detail in zip(codes, details):
        LOGGER.info("Found course %s: %s", code, detail)
    return codes, details


def change_to_course_ipd(client: requests.Session, code: str) -> bool:
    response = client.post(
        f"{ACADEMIC_URL}/ipd_kuesionermk.php",
        data={
            "semesterTerm": settings.SEMESTER_TERM,
            "thnAjaran": settings.TAHUN_AJARAN,
            "act": "mkchange",
            "key": "",
            "scroll": "",
            "page": "1",
            "sort": "1",
            "filter": "",
            "mk_kuesioner": code,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return "Anda sudah mengisi kuesioner untuk matakuliah ini" not in response.text


def submit_course_ipd(client: requests.Session) -> None:
    response = client.post(
        f"{ACADEMIC_URL}/ipd_kuesionermk.php",
        data={
            "act": "inputKuesioner",
            **{f"MK{i}": settings.DEFAULT_PENILAIAN for i in range(1, 11)},
            "txtKomentar": "",
            "chkPermanent": "1",
            "button": "SIMPAN",
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    LOGGER.info("Course evaluation submission request returned HTTP %s.", response.status_code)


def get_lecturer_list(client: requests.Session, code: str) -> List[str]:
    response = client.post(
        f"{ACADEMIC_URL}/ipd_kuesionermk.php",
        data={
            "semesterTerm": settings.SEMESTER_TERM,
            "thnAjaran": settings.TAHUN_AJARAN,
            "act": "mkchange",
            "key": "",
            "scroll": "",
            "page": "1",
            "sort": "1",
            "filter": "",
            "mk_kuesioner": code,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    form = soup.find("form", {"name": "form2", "id": "form2"})
    if form is None:
        raise RuntimeError(f"Lecturer form not found for course {code}.")

    table = form.find("table", {"class": "FilterBox"})
    if table is None:
        raise RuntimeError(f"Lecturer table not found for course {code}.")

    paths: List[str] = []
    for row in table.find_all("tr"):
        if "Isi Kuesioner" in row.get_text(" ", strip=True):
            continue
        anchor = row.find("a", href=True)
        if anchor:
            paths.append(anchor["href"])
            LOGGER.info("Found lecturer entry for course %s.", code)
    return paths


def change_to_lecturer_ipd(client: requests.Session, path: str) -> bool:
    response = client.get(
        f"{ACADEMIC_URL}/{path.lstrip('/')}",
        allow_redirects=True,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    if "Anda sudah mengisi kuesioner untuk dosen di matakuliah ini" in response.text:
        LOGGER.info("Lecturer evaluation already completed.")
        return False

    soup = BeautifulSoup(response.text, "html.parser")
    form = soup.find("form", {"name": "form2", "id": "form2"})
    if form is None:
        raise RuntimeError("Lecturer evaluation form not found; portal markup may have changed.")
    return True


def submit_lecturer_ipd(client: requests.Session) -> None:
    response = client.post(
        f"{ACADEMIC_URL}/ipd_kuesionerdosen.php",
        data={
            "act": "inputKuesioner",
            **{f"DO{i}": settings.DEFAULT_PENILAIAN for i in range(1, 11)},
            "txtKomentar": "",
            "chkPermanent": "1",
            "button": "SIMPAN",
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    LOGGER.info("Lecturer evaluation submission request returned HTTP %s.", response.status_code)


def confirm_submission() -> bool:
    print(
        "\nWARNING: this sends permanent evaluation submissions to the ITS portal. "
        "Review your ratings and confirm they reflect your own assessment."
    )
    return input('Type "SUBMIT" to continue: ').strip() == "SUBMIT"


def main(submit: bool = False) -> None:
    validate_settings()
    if submit and not confirm_submission():
        LOGGER.warning("Submission cancelled; no evaluation forms were sent.")
        return

    with requests.Session() as client:
        # requests verifies TLS certificates by default. Do not disable verification.
        login(client)
        codes, details = get_courses(client)

        for code, detail in zip(codes, details):
            course_pending = change_to_course_ipd(client, code)
            if course_pending:
                LOGGER.info("Course evaluation pending: %s (%s).", detail, code)
                if submit:
                    submit_course_ipd(client)
                else:
                    LOGGER.info("Dry run: course evaluation was not submitted.")

            lecturer_paths = get_lecturer_list(client, code)
            for path in lecturer_paths:
                if change_to_lecturer_ipd(client, path):
                    LOGGER.info("Lecturer evaluation pending for course %s.", code)
                    if submit:
                        submit_lecturer_ipd(client)
                    else:
                        LOGGER.info("Dry run: lecturer evaluation was not submitted.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--submit",
        action="store_true",
        help="Submit evaluations after an explicit interactive confirmation.",
    )
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main(submit=parser.parse_args().submit)
