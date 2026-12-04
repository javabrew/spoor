# Copy to secrets_local.py (OUTSIDE the repo) and fill in. Never commit it.
# tastytrade / dxFeed (DXLink) OAuth: https://developer.tastytrade.com
CLIENT_SECRET = "..."
REFRESH_TOKEN = "..."
# SEC EDGAR needs a contact User-Agent: set it in the shell, not here.
#   export SEC_USER_AGENT="Your Name you@example.com"
# IB: no credentials - scripts connect to a local TWS/Gateway on 127.0.0.1:7497.
