"""Repository-level pytest harness: import path and hard environment isolation.

pytest imports this file before anything under tests/, which makes it the one
place that can prepare the environment for the application under test
(core/api). The application reads and caches its settings at import time, so
all of this must run at module level, before the first ``import app...``.

Isolation guarantees for every test run from the repository root:
- a throwaway SQLite file in a temp directory — never the working
  content/mdhaps.db and never the PostgreSQL of DATABASE_URL machines;
- test-only secret keys;
- Redis replaced by fakeredis in the fixtures, and any accidental real use
  pointed at a port where nothing listens;
- Meilisearch, ClickHouse analytics, the plugin host, tracing and theme
  revalidation are off.
"""

import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CORE_API = REPO_ROOT / "core" / "api"
if str(CORE_API) not in sys.path:
    sys.path.insert(0, str(CORE_API))

_TMP_DIR = tempfile.mkdtemp(prefix="mdhaps-security-tests-")

# Hard overrides rather than setdefault: even a machine with production-like
# variables in its environment must run these tests fully isolated.
os.environ["SECRET_KEY"] = "security-test-secret-key-32-chars"
os.environ["JWT_SECRET_KEY"] = "security-test-jwt-secret-32-chars"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP_DIR}/security-test.db"
os.environ["UPLOADS_DIR"] = f"{_TMP_DIR}/uploads"
os.environ["CONFIG_DIR"] = f"{_TMP_DIR}/config"

# Nothing listens on 127.0.0.1:1, so even a misuse fails fast instead of
# talking to a real service. Redis itself is replaced by fakeredis fixtures.
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/15"
os.environ["MEILISEARCH_URL"] = "http://127.0.0.1:1"
os.environ["SEARCH_ENABLED"] = "true"

# Optional integrations stay off: analytics, plugins, tracing, revalidation
os.environ["CLICKHOUSE_HOST"] = ""
for _key in (
    "PLUGIN_HOST_URL",
    "PLUGIN_HOST_SECRET",
    "OTEL_EXPORTER_OTLP_ENDPOINT",
    "THEME_REVALIDATE_URL",
    "REVALIDATE_SECRET",
):
    os.environ.pop(_key, None)
