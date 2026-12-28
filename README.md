# ITS-IPD-Auto-Submit

A local helper for reviewing ITS course and lecturer questionnaire pages.

## Safety defaults

- Running `python auto_fill.py` is an **offline preview**: it does not
  read credentials, log in, or make network requests.
- Use `--live-preview` only when you explicitly want to log in and read
  current portal status without submitting.
- Use `--submit` only after verifying the live score scale. It performs a
  live login and requires a separate exact `YES` confirmation for every
  course and lecturer submission.
- There is no unattended `--yes` or bulk-submit option.
- Session-cookie values, passwords, and RSA ciphertext are never logged.
- TLS verification stays enabled. A local proxy is optional and must be
  configured explicitly.

## Setup

1. Create a virtual environment.
1. Install `requirements.txt`.
1. Copy `settings.example.py` to `settings.py` and fill in your own values.
1. Keep `settings.py` local; it is ignored by Git.
1. Run `python auto_fill.py` for an offline preview. Use
   `python auto_fill.py --live-preview --limit 1` only if you authorize a
   read-only portal login.
1. Only if the displayed course/lecturer and proposed default score are
   correct, verify the live portal's score range, set
   `SCORE_SCALE_CONFIRMED = True` in local `settings.py`, then run
   `python auto_fill.py --submit --limit 1` and confirm each individual
   entry. Without that explicit scale confirmation, `--submit` fails closed.

Before each live POST, the script reserves a unique local attempt in
`submission_attempts.sqlite3`. A second attempt for the same account, term,
course/lecturer item is blocked even if the first response was ambiguous. The
ledger stores a hashed account identifier and attempt metadata, not passwords
or session cookies. It is local to this machine and does not prevent duplicate
submissions from another device.

The script does not claim a questionnaire was accepted merely because the
server returned HTTP 200. It re-reads the portal state and marks an attempt
`portal_verified` only when the portal reports completion. If a request times
out or its state is uncertain, inspect the official portal before manually
resetting that one ledger entry; do not delete the whole ledger to force a retry.

## Limitations

The ITS portal is an external system. Its HTML, authentication flow, and
submission responses can change. If parsing or authentication is ambiguous,
the script stops rather than guessing. This repository does not include
official ITS documentation or authorization to submit on anyone else's behalf.
