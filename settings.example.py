# Copy this file to settings.py. Never commit settings.py.
import os
import secrets

CLIENT_ID = "REPLACE_WITH_ITS_PORTAL_CLIENT_ID"
NONCE = secrets.token_urlsafe(24)
STATE = secrets.token_urlsafe(24)

# Supply personal credentials through environment variables, not source control.
NRP = os.environ.get("ITS_PORTAL_NRP", "")
PASSWORD = os.environ.get("ITS_PORTAL_PASSWORD", "")

# Confirm the current academic year/semester from the official portal.
TAHUN_AJARAN = "REPLACE_WITH_CURRENT_ACADEMIC_YEAR"
SEMESTER_TERM = "REPLACE_WITH_CURRENT_SEMESTER"

# Verify the portal's current questionnaire scale before changing this.
DEFAULT_PENILAIAN = 3
SCORE_SCALE_CONFIRMED = False  # Set True only after checking the live portal's current scale.

# Optional local debugging proxy. TLS certificate verification remains enabled.
PROXY_URL = None
REQUEST_TIMEOUT = (5, 20)
