# Fleet update drill

Run `python tests/load/fleet_rollout.py` from the project root with Python 3.12 and the API dependencies. Put matching PostgreSQL 17 server and client tools on PATH, including initdb, pg_ctl, psql, pg_dump and pg_restore. Use an unprivileged account that can create temporary directories, start five local clusters and bind loopback ports. Allow several minutes, additional disk space for ten application copies and a sixth temporary cluster during restore.

The drill accepts no installation path, server address or credentials. It clears the inherited application environment and creates a private registry. Five sites use SQLite. Five use separate temporary PostgreSQL clusters. Both themes run on both engines. The baseline uses the current source tree with a synthetic 1.4.0 package version. It tests the Fleet switch and failure handling, independent of the historical release upgrade matrix.

1. Record each installation's files, credentials and database state. PostgreSQL comparisons omit only randomized psql restriction markers in plain dumps.
2. Introduce an operator-owned file that conflicts with the new release on the first site. Verify the local file is intact, all ten versions remain unchanged and the other nine installations match their original digests.
3. Corrupt a newly written archive before recovery and check the queue stops again.
4. Start with a PostgreSQL site. After the file switch, confirm the queue stops for a restart. Insert a new submission in the temporary database and request another check. Verify the queue stops for reconciliation and the stored payload is intact.

The final JSON includes aggregate counts and restore timings. It omits credentials, file names, database locations, request contents and digests. No public domain, external observer or live client installation is used. The browser and API tests exercise approvals for successful waves and rejection of stale confirmations.
