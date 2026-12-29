# WordPress transfer drill

Run this developer check from the repository root with Python 3.12, `core/api/requirements-dev.txt` and Docker running Linux containers. The script creates a private WordPress 6.8.3 installation, MariaDB 11.4, Redis and a temporary SQLite installation of MDHAPS. It never asks for an existing site or database. The full run takes several minutes.

```sh
python -m pytest -q tests/load/test_wordpress_scale.py
python tests/load/wordpress_scale.py --smoke
python tests/load/wordpress_scale.py
```

The first command checks the fixture bounds and the pilot export without Docker. The smoke run uses 60 posts and 12 pages. The full run creates 10,000 posts, 500 pages, one forward link per entry (including links across collections), 12 real PNG files with 24 references and one deliberately missing file. WordPress handles the public REST requests. Bulk inserts only shorten fixture preparation.

The drill exercises the following behaviour.

1. Install the bundled verification plugin, publish a temporary ownership marker and fetch the first 50 records.
2. Interrupt the next connection after proof and robots checks, stop the first Python worker and start a new process against the same database.
3. Revoke the marker, verify that no catalogue page was read and obtain a new challenge. Pause and resume, including a stale worker attempt.
4. Review all source URLs, import drafts, check all rewritten links and verify that repeated image references share files.
5. Edit the same entry through both applications. Compare again, check conflict reporting, CSV coverage and the owner's JSON summary. Repeat the first 50 writes, confirm the manual edit survived, then cancel and confirm the edited draft and the other untouched drafts are still present.

The test worker uses the ASGI API and calls the batch processor directly so failures occur at a known checkpoint. The fixture maps only `wp-fixture.test` to a disposable HTTP endpoint on a random loopback port. It shortens the two per-request cooldowns in the child process. The WordPress marker, robots policy, request budget, response limits and collection parsing remain active. On reaching the per-challenge budget the fixture obtains a new challenge. A transient connection failure on the local test host is retried up to three times after checking the checkpoint. The reported times exclude site setup and the initial interruption. They measure a synthetic run, not Internet transfer speed. External DNS, TLS, real request delays, public HTTP responses, domain changes and publication are outside this drill.

## Capture three pilot baselines

Export an owner's `summary.json` after the inventory of each authorised source. Keep the private originals outside version control. To start with three empty rows, run the command without arguments. As reports arrive, pass all available reports again, keeping each pilot in the same position. Save output outside the checkout.

```sh
python tests/load/wordpress_baseline.py
python tests/load/wordpress_baseline.py --pilot-1 first.json --pilot-3 third.json
```

The CSV contains aggregate counts and the phase only. Pilot labels are fixed. Unavailable projects have a `pending` phase and blank numbers. Compare snapshots from the same phase. Image and link totals count references recorded per item. The redirect total includes aliases. No URL, source name, identifier, date, account or free text is copied. A partial job fails validation before any CSV is written.
