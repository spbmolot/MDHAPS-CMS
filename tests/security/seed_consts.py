"""Shared constants of the seeded test data (imported by both the fixtures
and the tests; kept out of conftest.py so no module-level code runs twice).

These are test-only credentials for the isolated SQLite/fakeredis harness,
never usable against a real installation.
"""

# Fixed ids: every test reseeds the same users, so fixtures can mint tokens
# without a database round trip
ROLE_SUPER_ADMIN = "sec-test-role-super-admin"
ROLE_ADMIN = "sec-test-role-admin"
ROLE_EDITOR = "sec-test-role-editor"
ROLE_CONTRIBUTOR = "sec-test-role-contributor"

USER_ROOT = "sec-test-user-root"
USER_EDITOR = "sec-test-user-editor"
USER_CONTRIBUTOR = "sec-test-user-contributor"

ROOT_EMAIL = "root@example.com"
EDITOR_EMAIL = "editor@example.com"
CONTRIBUTOR_EMAIL = "contributor@example.com"

ROOT_PASSWORD = "RootPassword123!"
EDITOR_PASSWORD = "EditorPassword123!"
CONTRIBUTOR_PASSWORD = "ContribPassword123!"
