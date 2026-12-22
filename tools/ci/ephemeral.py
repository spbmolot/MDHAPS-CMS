"""Create job-scoped credentials for the disposable test services."""

import argparse
import os
import secrets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    names = ["SECRET_KEY", "JWT_SECRET_KEY"]
    if args.browser:
        names.extend(["PLUGIN_HOST_SECRET", "REVALIDATE_SECRET", "E2E_ADMIN_PASSWORD"])
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as output:
        for name in names:
            value = secrets.token_urlsafe(36)
            print(f"::add-mask::{value}", flush=True)
            print(f"{name}={value}", file=output)


if __name__ == "__main__":
    main()
