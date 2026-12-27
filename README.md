# ITS-IPD-Auto-Submit

Automates the ITS student portal's IPD (Indeks Prestasi Dosen / course and lecturer evaluation) questionnaire workflow.

> **Safety warning:** The current script is not a dry-run tool. Its submission functions send permanent questionnaire responses to the live ITS academic portal. Do not run it against a real account until the credential handling, target confirmation, response review, and explicit per-submission approval safeguards described below have been implemented and tested.

## Current repository contents

- `auto-fill.py` — portal login, course/lecturer page parsing, and questionnaire submission routines.
- `settings.example.py` — placeholder configuration template. It is not a real credential file.
- `.github/workflows/quality-gate.yml` — pre-commit and notebook-structure checks.

The script currently imports `Crypto`, `bs4`, `pwn`, and `requests`. The checked-in project does not currently include a complete dependency manifest, automated unit tests, or a safe dry-run/approval mode.

## Configuration and credentials

1. Create a local `settings.py` from `settings.example.py`.
2. Supply the portal-issued client/state/nonce values, student identifier, and password only in the local file or a supported secret store.
3. Never commit `settings.py`, passwords, session cookies, authentication headers, or portal response data. Confirm that local secret files are ignored before use.
4. Treat the placeholder values in `settings.example.py` as documentation only; they are not valid credentials.

## Current execution status

**Live execution is not recommended.** The current `main()` path logs in, iterates through course and lecturer evaluations, and calls the permanent submission endpoints. It does not provide a review screen or an explicit approval gate before each submission.

Before enabling live use, the project needs:

- A non-mutating discovery/preview mode that never calls submission endpoints.
- Explicit user review of each course, lecturer, rating, and comment.
- A separate affirmative approval for each permanent submission.
- Safe credential/session handling; never log passwords, cookies, tokens, or private keys.
- TLS certificate verification enabled by default; no global suppression of TLS warnings.
- Removal of hard-coded local proxy settings and configurable, opt-in debugging.
- Response/status validation and bounded network timeouts.
- Corrected lecturer iteration and parsing, plus tests for already-completed and missing evaluations.
- A pinned dependency manifest and automated tests using mocked HTTP responses only.

## Validation

The repository's current quality workflow checks pre-commit hooks and notebook structure. It does not establish that the live ITS portal integration works, and it does not test or submit real evaluations.

Run the static checks locally with:

```bash
python -m pip install pre-commit
pre-commit validate-config .pre-commit-config.yaml
pre-commit run --all-files
```

Do not use a real portal account as a test fixture. Integration tests must use mocked HTTP/session responses unless a separately authorized test environment is available.

## Responsible use

Use this automation only for an account you are authorized to access and for evaluations you have personally reviewed. Follow ITS portal rules and applicable institutional policies. Never submit fabricated ratings or comments, and never automate a permanent submission without the account holder's informed approval.
