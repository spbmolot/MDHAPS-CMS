"""Exercise a disposable installation. The machine probe never reboots the host.

On the same fresh server, run installed, rebooted, upgraded and restored in
order. The operator runs the real installers and performs the reboot between
the first two steps. Use a separate receipt and --theme studio for Studio.
The receipt contains synthetic record identifiers, never access credentials.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import secrets
import socket
import ssl
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

STEPS = ("installed", "rebooted", "upgraded", "restored")
REQUIRED_SERVICES = {"mdhaps-api", "mdhaps-admin", "mdhaps-theme", "mdhaps-plugins"}
OPTIONAL_SERVICES = {"mdhaps-search", "mdhaps-analytics"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def login(client, credentials, expected, theme, admin):
    health = client.get("/api/health").raise_for_status().json()
    require(health.get("version") == expected, "Unexpected running API version")
    require(
        health["database"] == "healthy" and health["redis"] == "connected",
        "Database or session store unavailable",
    )
    response = client.get(admin)
    require(
        response.status_code == 200 and "text/html" in response.headers.get("content-type", ""),
        "Admin login page unavailable",
    )
    token = client.post("/api/auth/login", json=credentials).raise_for_status().json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    me = client.get("/api/auth/me", headers=headers).raise_for_status().json()
    require(me["email"] == credentials["email"], "Authenticated the wrong account")
    settings = client.get("/api/settings/theme").raise_for_status().json()
    require(settings["theme"] == theme, "Wrong active theme")
    return headers


def publish(client, headers, theme):
    slug = "rehearsal-" + secrets.token_hex(10)
    kind = "post" if theme == "default" else "service"
    fields = {"body": "<p>Synthetic publication</p>"}
    if kind == "service":
        # Start from the example's required relations, including its specialist.
        fields = client.get("/api/content/service/house").raise_for_status().json()["fields"]
    post = (
        client.post(
            f"/api/content/{kind}",
            headers=headers,
            json={
                "slug": slug,
                "status": "published",
                "fields": {**fields, "title": slug},
            },
        )
        .raise_for_status()
        .json()
    )
    form = (
        client.post(
            "/api/forms",
            headers=headers,
            json={
                "slug": slug,
                "title": {"en": "Rehearsal"},
                "submit_label": {"en": "Send"},
                "fields": [
                    {"key": "email", "label": {"en": "Email"}, "type": "email", "required": True}
                ],
                "published": True,
            },
        )
        .raise_for_status()
        .json()
    )
    source = {"version": form["version"], "locale": "en"}
    path = "/api/public/forms/" + slug
    challenge = client.post(path + "/view", json=source).raise_for_status().json()
    payload = {
        **source,
        "token": challenge["token"],
        "consent": True,
        "website": "",
        "values": {"email": slug + "@example.org"},
    }
    response = client.post(path + "/submit", files=[("payload", (None, json.dumps(payload)))])
    require(response.status_code == 201 and response.json().get("ok") is True, "Submission rejected")
    receipt = {"slug": slug, "post": post["id"], "form": form["id"]}
    receipt["lead"] = lead(client, headers, receipt)
    return receipt


def lead(client, headers, receipt):
    result = client.get("/api/leads", headers=headers, params={"form_id": receipt["form"]})
    data = result.raise_for_status().json()
    require(data["total"] == 1 and len(data["items"]) == 1, "Lost or duplicated lead")
    item = data["items"][0]
    require(item["values"].get("email") == receipt["slug"] + "@example.org", "Lead value changed")
    return item["id"]


def verify(client, headers, theme, site, receipt):
    slug = receipt["slug"]
    require(re.fullmatch(r"rehearsal-[0-9a-f]{20}", slug), "Invalid receipt")
    kind, route = ("post", "blog") if theme == "default" else ("service", "services")
    post = client.get(f"/api/content/{kind}/{slug}").raise_for_status().json()
    require(
        post["id"] == receipt["post"]
        and post["fields"]["title"] == slug
        and post["status"] == "published",
        "Publication changed",
    )
    require(lead(client, headers, receipt) == receipt["lead"], "Lead identity changed")
    rendered = client.get(f"{site}/{route}/{slug}").raise_for_status()
    heading = re.search(rf"<h1\b[^>]*>\s*{slug}\s*</h1>", rendered.text)
    require(
        heading and "text/html" in rendered.headers.get("content-type", ""),
        "Published heading unavailable",
    )
    require(client.get(f"{site}/{route}/{slug}-missing").status_code == 404, "Missing page is not 404")


def confirm_rollback(client, headers, theme, added):
    slug = added["slug"]
    require(re.fullmatch(r"rehearsal-[0-9a-f]{20}", slug), "Invalid upgrade receipt")
    kind = "post" if theme == "default" else "service"
    response = client.get(f"/api/content/{kind}/{slug}")
    require(response.status_code == 404, "A candidate-only publication survived rollback")
    leads = client.get("/api/leads", headers=headers, params={"form_id": added["form"]})
    require(leads.raise_for_status().json()["total"] == 0, "A candidate-only lead survived rollback")


def machine_boot():
    system = platform.system()
    if system == "Linux":
        machine = Path("/etc/machine-id").read_text().strip()
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    elif system == "Windows":
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
            machine = winreg.QueryValueEx(key, "MachineGuid")[0]
        boot = subprocess.check_output(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "(Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).LastBootUpTime.ToUniversalTime().Ticks",
            ],
            text=True,
        ).strip()
        require(boot.isdigit(), "Cannot identify the last Windows boot")
    else:
        raise RuntimeError("The machine probe supports Linux and Windows")
    require(machine and boot, "Cannot identify the machine and its boot")

    def digest(value):
        return hashlib.sha256(value.encode()).hexdigest()

    return {"os": system, "host": digest(machine), "boot": digest(boot)}


def running_services(system):
    """Read the actual service manager. Do not start, enable or restart anything."""
    def command(*args):
        return subprocess.check_output(args, text=True, timeout=30)

    running = set()
    known = REQUIRED_SERVICES | OPTIONAL_SERVICES
    if system == "Linux":
        listing = command(
            "systemctl", "list-unit-files", "--no-pager", "--no-legend", "--plain", "mdhaps-*.service"
        )
        for line in listing.splitlines():
            if not line.strip():
                continue
            unit, mode, *_ = line.split()
            name = unit.removesuffix(".service")
            if name not in known:
                continue
            status = command(
                "systemctl", "show", "--property=ActiveState,SubState,MainPID", unit
            )
            values = dict(line.split("=", 1) for line in status.splitlines())
            require(
                mode == "enabled"
                and values.get("ActiveState") == "active"
                and values.get("SubState") == "running"
                and int(values.get("MainPID", 0)) > 0,
                f"{name} must be enabled and running",
            )
            running.add(name)
    elif system == "Windows":
        data = command(
            "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
            "ConvertTo-Json -Compress -InputObject @("
            "Get-CimInstance Win32_Service -Filter \"Name LIKE 'mdhaps-%'\" -ErrorAction Stop "
            "| Select-Object Name,StartMode,State,ProcessId)",
        )
        for service in json.loads(data):
            name = service["Name"].lower()
            if name not in known:
                continue
            require(
                service["StartMode"] == "Auto"
                and service["State"] == "Running"
                and service["ProcessId"] > 0,
                f"{name} must be automatic and running",
            )
            running.add(name)
    else:
        raise RuntimeError("Supported service managers are systemd and Windows SCM")
    missing = REQUIRED_SERVICES - running
    require(not missing, f"Missing services: {', '.join(sorted(missing))}")
    return sorted(running)


def version_number(value):
    """Compare CMS release versions without equating prereleases to stable builds."""
    match = re.fullmatch(
        r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
        r"(?:-([a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*))?",
        value,
    ) if isinstance(value, str) else None
    require(match, "Expected a semantic version")
    suffix = match[4]
    parts = suffix.split(".") if suffix else []
    require(
        all(not (p.isdigit() and len(p) > 1 and p.startswith("0")) for p in parts),
        "Invalid prerelease number",
    )
    # SemVer orders numeric identifiers numerically, before text identifiers.
    keys = tuple((0, int(p)) if p.isdigit() else (1, p) for p in parts)
    return int(match[1]), int(match[2]), int(match[3]), suffix is None, keys


def check_step(state, step, target, identity, version):
    version_number(version)
    require(
        len(state.get("records", [])) == min(STEPS.index(step), 2),
        "Missing publication and lead receipt",
    )
    require(
        [entry["step"] for entry in state.get("history", [])] == list(STEPS[: STEPS.index(step)]),
        "Run installed, rebooted, upgraded and restored in order",
    )
    require(state.get("target") == target, "Run on the same test origin and theme")
    require(("candidate_record" in state) == (step == "restored"), "Unexpected candidate state")
    if step == "installed":
        return
    original = state["history"][0]
    require(
        identity["host"] == original["host"] and identity["os"] == original["os"],
        "Resume on the original machine",
    )
    require(identity["boot"] != original["boot"], "No new OS boot observed")
    if step == "rebooted":
        require(
            identity.get("services") == original.get("services"),
            "The set of active services changed across the reboot",
        )
    if step == "upgraded":
        require(
            version_number(version) > version_number(original["version"]), "Expected a newer release"
        )
    else:
        require(version == original["version"], "Unexpected release transition")


def origin_url(value):
    parsed = urlsplit(value)
    require(
        parsed.scheme == "https"
        and parsed.hostname
        and "@" not in parsed.netloc
        and not parsed.query
        and not parsed.fragment
        and parsed.path in {"", "/"},
        "Provide a single HTTPS origin without credentials or a path",
    )
    return parsed.scheme + "://" + parsed.netloc


def require_local_origin(origin):
    """A reboot of a monitoring machine cannot prove that another server restarted."""
    address = urlsplit(origin)
    endpoints = socket.getaddrinfo(address.hostname, address.port or 443, type=socket.SOCK_STREAM)
    require(endpoints, "Could not resolve the local site name")
    for family, _, _, _, endpoint in endpoints:
        try:
            with socket.socket(family, socket.SOCK_STREAM) as check:
                check.bind((endpoint[0], 0, *endpoint[2:]))
        except OSError as exc:
            raise RuntimeError(
                "The test domain must resolve to this machine. Check the local hosts file."
            ) from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=STEPS)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--origin", required=True, help="HTTPS origin of this disposable server")
    parser.add_argument("--version", required=True, help="Expected running release, e.g. 1.3.1")
    parser.add_argument("--theme", choices=["studio", "default"], default="default")
    parser.add_argument("--ca", type=Path, help="Optional test CA certificate")
    parser.add_argument(
        "--disposable-site",
        required=True,
        action="store_true",
        help="I am on the isolated host and authorize synthetic content and leads",
    )
    args = parser.parse_args()
    origin = origin_url(args.origin)
    require_local_origin(origin)
    target = {"origin": origin, "theme": args.theme}
    path = args.receipt
    require(
        not path.is_symlink() and path.parent.is_dir(), "Use a regular receipt in an existing directory"
    )
    state = (
        json.loads(path.read_text(encoding="utf8"))
        if path.exists()
        else {"target": target, "history": [], "records": []}
    )
    identity = machine_boot()
    identity["services"] = running_services(identity["os"])
    check_step(state, args.step, target, identity, args.version)
    credentials = {
        "email": os.environ["MDHAPS_ADMIN_EMAIL"],
        "password": os.environ["MDHAPS_ADMIN_PASSWORD"],
    }
    tls = ssl.create_default_context(cafile=str(args.ca)) if args.ca else True
    with httpx.Client(base_url=origin, verify=tls, trust_env=False, timeout=45) as client:
        headers = login(client, credentials, args.version, args.theme, origin + "/admin/login")
        for receipt in state["records"]:
            verify(client, headers, args.theme, origin, receipt)
        if args.step == "restored":
            confirm_rollback(client, headers, args.theme, state["candidate_record"])
        else:
            record = publish(client, headers, args.theme)
            verify(client, headers, args.theme, origin, record)
            if args.step == "upgraded":
                state["candidate_record"] = record
            else:
                state["records"].append(record)
    state["history"].append(
        {**identity, "version": args.version, "step": args.step, "time": int(time.time())}
    )
    stage = path.with_name(path.name + ".tmp-" + secrets.token_hex(6))
    with stage.open("x", encoding="utf8") as out:
        json.dump(state, out, indent=2)
    stage.replace(path)
    count = len(state["records"]) + int(args.step == "upgraded")
    print(args.step, args.theme, args.version, "verified", count, "publications and leads")


if __name__ == "__main__":
    main()
