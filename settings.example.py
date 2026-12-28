# Copy this file to settings.py and fill in your own portal credentials locally.
# settings.py is git-ignored. Never commit credentials, cookies, or session tokens.

CLIENT_ID = "REPLACE_WITH_PORTAL_CLIENT_ID"
NONCE = "GENERATE_A_FRESH_NONCE"
STATE = "GENERATE_A_FRESH_STATE"
NRP = "YOUR_STUDENT_ID"
PASSWORD = "YOUR_PASSWORD"

DEFAULT_PENILAIAN = 3
TAHUN_AJARAN = "2024"
SEMESTER_TERM = "1"

# Optional local debugging proxy. TLS verification remains enabled.
PROXY_URL = None
REQUEST_TIMEOUT = (5, 20)
