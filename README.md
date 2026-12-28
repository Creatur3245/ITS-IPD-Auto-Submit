# ITS-IPD-Auto-Submit

Automates parts of the ITS student portal's IPD (Indeks Prestasi Dosen / course and lecturer evaluation) questionnaire workflow.

> **Safety status: BLOCKED for live use.** The legacy automation contains permanent course and lecturer submission functions. The command-line entry point now exits with a safety block before calling the legacy `main()` routine. This is a fail-closed guard, not a completed read-only preview or approval workflow.

## Current repository contents

- `auto-fill.py` — legacy portal login, course/lecturer parsing, and permanent submission routines.
- `settings.example.py` — placeholder configuration template; it is not a real credential file.
- `.github/workflows/quality-gate.yml` — cross-platform pre-commit/notebook checks and a non-network safety-guard regression test.
- `tests/test_safety_guard.py` — standard-library AST test for the fail-closed command-line entry point.

## Execution status and restrictions

Running `python auto-fill.py` is intended to terminate with a `SAFETY BLOCK` message. Do not bypass or remove that guard.

The legacy functions remain in the module and include live login, discovery, and permanent submission requests. Importing the module and manually invoking those functions is unsafe. No read-only portal discovery, review screen, per-record approval, or safe live integration has been implemented. Do not import and invoke the legacy functions against a real account.

Use the official ITS portal manually for any required evaluation until a separately reviewed design provides all of the following:

- Read-only discovery/preview that never calls submission endpoints.
- Explicit review of each course, lecturer, rating, and comment.
- Separate affirmative approval for every irreversible submission.
- Safe credential/session handling; never log passwords, cookies, tokens, or private keys.
- TLS certificate verification enabled by default; no global warning suppression.
- No hard-coded proxy; bounded network timeouts and response/status validation.
- Correct lecturer iteration and parsing, with mocked tests for completed, missing, and malformed evaluations.
- Pinned dependencies and reproducible tests using mocked HTTP/session responses only.

## Configuration and credentials

1. Treat `settings.example.py` as documentation only; its placeholder values are not valid credentials.
2. Never commit `settings.py`, passwords, session cookies, authentication headers, portal response data, or private keys.
3. Do not use real credentials or a real student account in CI.
4. A secret file being absent from the latest tree does not prove that its value was never exposed in repository history.

## Validation

Run the fail-closed guard regression test without importing the legacy portal module:

```bash
python -m unittest discover -s tests -v
```

Run the static checks:

```bash
python -m pip install pre-commit
pre-commit validate-config .pre-commit-config.yaml
pre-commit run --all-files
```

The tests are deliberately offline. They do not log in, access the ITS portal, or submit evaluations. A passing test confirms only that the command-line safety guard is present; it does not certify the legacy functions or authorize live use.

## Responsible use

Use automation only for an account you are authorized to access and evaluations you have personally reviewed. Follow ITS portal rules and applicable institutional policies. Never submit fabricated ratings or comments, and never automate a permanent submission without informed, item-specific approval.
