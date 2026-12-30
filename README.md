# ITS-IPD-Auto-Submit

A small portal automation utility for reviewing ITS course and lecturer evaluation forms.

## Safety and privacy

- The default mode is **dry-run**. It logs pending course/lecturer evaluations but does not submit them.
- Dry-run still authenticates and navigates the portal; it may change the active course selection in the server-side session.
- Actual submission requires `--submit` and a separate typed confirmation for every course and lecturer form.
- Each submitted form uses `DEFAULT_PENILAIAN` for all ten questions and marks the form permanent. Confirm that this rating represents your own assessment before submitting.
- The script never logs cookie values or passwords. Session cookies are bearer credentials.
- TLS certificate verification remains enabled. Do not disable it or route credentials through an untrusted proxy.
- Use only your own account and only where you are authorized to submit evaluations. Review the portal's current terms and rules before use.

## Setup

Use Python 3.10 or newer in a virtual environment:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Copy `settings.example.py` to `settings.py` and fill it in locally. `settings.py` is ignored by Git and must never be committed or shared. Do not paste credentials into issues, notebooks, logs, or screenshots.

## Run

Dry-run (default):

```bash
python auto-fill.py
```

Enable per-form submissions:

```bash
python auto-fill.py --submit
```

For each pending form, the script displays the configured score and requires the corresponding typed confirmation. Any other response skips that form. The script does not claim a submission succeeded merely because an HTTP response was received; verify the saved state in the official portal.

## Dependencies

`requirements.txt` lists the direct runtime dependencies. For repeatable deployment, resolve these constraints in a trusted environment and commit a platform-appropriate lock file after compatibility testing.

## Limitations

The portal's HTML and endpoints may change. A parser or HTTP 200 response is not proof that the intended evaluation was saved. Stop and investigate unexpected pages, redirects, missing forms, or changed response text. No live portal submission is performed by repository tests.
