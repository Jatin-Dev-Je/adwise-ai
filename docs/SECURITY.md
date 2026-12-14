# Security and privacy

Local mode binds to loopback. Browser tokens are random, stored as hashes, and
sent in HttpOnly, SameSite cookies. Every data endpoint checks workspace
ownership. The API rejects cross-origin mutations. SQLAlchemy parameterizes
database queries. CSV exports neutralize formula prefixes in customer text.

Uploads have a byte, sheet size and reporting-row limit. XLSX external links
are disabled. Media inspection accepts supported formats and limits FFmpeg
protocols, time windows and process time. Media and originals are served via
workspace-scoped routes. Local SQLite and raw imported bytes are stored on
disk, so access to the local machine is in the deployment trust boundary.

Imported text is user data. Offline mode doesn't send it externally. OpenAI
requires explicit workspace consent, opt-in server configuration and available
reserved budget. Only selected analysis evidence goes to the provider. The
application has no advertising write operations. Publish only after account
auth, tested
RLS, quotas, request-size enforcement at the reverse proxy, stricter upload
sandboxing, managed secrets, encrypted storage, and retention controls.
