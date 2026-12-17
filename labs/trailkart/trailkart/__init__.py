"""TrailKart: a small, fictional outdoor-gear store used by every lab in this repo.

storefront  ->  checkout  ->  payments
 (public API)   (orders, inventory DB)   (card authorisation via a fake gateway)
"""

import os

# The FastAPI and httpx instrumentations still emit the *old* HTTP attribute
# names (http.status_code, http.method, ...) unless you opt in to the stable
# ones. Dynatrace's Semantic Dictionary uses the stable names
# (http.response.status_code, http.request.method), so opt in before any
# instrumentation runs. Module 07 explains why this matters for your queries.
os.environ.setdefault("OTEL_SEMCONV_STABILITY_OPT_IN", "http")
