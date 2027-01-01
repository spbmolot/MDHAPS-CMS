"""Test installer commands and readiness in temporary directories without touching services."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

INSTALLERS = Path(__file__).resolve().parents[2] / "deploy/installers"
SCRIPTS = ["install.sh", "update.sh", "install.ps1", "update.ps1"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_only_api_has_a_longer_retry_budget(script):
    source = (INSTALLERS / script).read_text(encoding="utf-8-sig")
    overrides = re.findall(
        r'(?:check|Test-Url) "([^"]+)" .*?" (\d+)(?=[);]|$)', source, re.M
    )
    assert overrides == [("API", "90")]


def bash_shell():
    if os.name == "nt":
        # Avoid starting WSL through the Windows bash.exe launcher.
        git = shutil.which("git")
        bash = Path(git).parents[1] / "bin/bash.exe" if git else None
        if not bash or not bash.is_file():
            pytest.skip("Git Bash is required on Windows")
    else:
        bash = shutil.which("bash")
        if not bash:
            pytest.skip("Bash is required")
    return [bash, "--noprofile", "--norc", "-c"]


@pytest.mark.parametrize("theme", ["studio", "default"])
def test_update_build_runs_local_turbo_from_install_dir(tmp_path, theme):
    """Exercise pnpm's real --dir and exec parsing without building any packages."""
    if not shutil.which("pnpm"):
        pytest.skip("pnpm 8.15.0 is required")
    site = tmp_path / "installed site"
    binaries = site / "node_modules/.bin"
    binaries.mkdir(parents=True)
    # A version-managing pnpm shim selects the release from the calling directory.
    manifest = '{"name":"site","private":true,"packageManager":"pnpm@8.15.0"}'
    for folder in (tmp_path, site):
        (folder / "package.json").write_text(manifest, encoding="utf8")
    turbo = binaries / "turbo"
    turbo.write_text(
        "#!/usr/bin/env node\n"
        "console.log(JSON.stringify([process.cwd(), ...process.argv.slice(2)]));\n",
        encoding="utf8",
        newline="\n",
    )
    turbo.chmod(0o755)
    if os.name == "nt":
        (binaries / "turbo.cmd").write_text('@node "%~dp0turbo" %*\n', encoding="utf8")

    def run(command):
        return subprocess.run(
            [*bash_shell(), command],
            cwd=tmp_path,
            env=dict(
                os.environ,
                INSTALL_DIR=str(site),
                THEME=theme,
                COREPACK_ENABLE_NETWORK="0",
                npm_config_offline="true",
            ),
            capture_output=True,
            text=True,
            timeout=30,
        )

    version = run("pnpm -v")
    if version.stdout.strip() != "8.15.0":
        pytest.skip("pnpm 8.15.0 is required")
    source = (INSTALLERS / "update.sh").read_text(encoding="utf8")
    (command,) = re.findall(r"^[ \t]*(pnpm .*turbo run build .*)$", source, re.M)
    result = run(command)
    assert result.returncode == 0, result.stdout + result.stderr
    cwd, *args = json.loads(result.stdout)
    assert Path(cwd).samefile(site)
    assert args == [
        "run",
        "build",
        "--filter=@mdhaps/admin",
        f"--filter=@mdhaps/theme-{theme}",
        "--filter=@mdhaps/plugin-host",
    ]


def bash_command(source, call, success_at, latency):
    (function,) = re.findall(r"^    check\(\) \{.*?^    \}$", source, re.M | re.S)
    program = r"""
set -eu
SCHEME=https DOMAIN=fixture.invalid PORT_API=8020 ok=true waits=0
unset SECONDS
SECONDS=0
print_success() { :; }
print_error() { :; }
# curl runs in a command substitution. Keep the trace separate from the HTTP code.
exec 3>&1
curl() {
    echo "GET ${!#}" >&3
    if (( waits + 1 == success_at )); then echo 200; else echo 503; fi
}
sleep() {
    echo "wait $1"
    waits=$((waits + 1))
    SECONDS=$((SECONDS + latency + $1))
}
"""
    program += (
        f'success_at={success_at} latency={latency}\n{function}\n{call}\necho "$ok"'
    )
    return [*bash_shell(), program]


def powershell_command(source, call, success_at, latency):
    shell = shutil.which("powershell.exe") or shutil.which("pwsh")
    if not shell:
        pytest.skip("PowerShell is required")
    (function,) = re.findall(r"^function Test-Url\(.*?^\}$", source, re.M | re.S)
    function = function.replace("[System.Diagnostics.Stopwatch]::StartNew()", "$clock")
    program = r"""
$ErrorActionPreference = "Stop"
$portApi = 8020
$ok = $true
$clock = @{Elapsed = @{TotalSeconds = 0}}
$script:requests = 0
function Write-Success {}
function Write-Fail {}
function Invoke-WebRequest([string]$Uri, [switch]$UseBasicParsing, [int]$TimeoutSec) {
    [Console]::WriteLine("GET $Uri")
    $script:requests++
    $clock.Elapsed.TotalSeconds += $latency
    if ($script:requests -ne $successAt) { throw "HTTP 503" }
    return @{StatusCode = 200}
}
function Start-Sleep([int]$Seconds) {
    [Console]::WriteLine("wait $Seconds")
    $clock.Elapsed.TotalSeconds += $Seconds
}
"""
    program += f"$successAt={success_at}; $latency={latency}\n{function}\n{call}\n$ok"
    return [shell, "-NoProfile", "-NonInteractive", "-Command", program]


@pytest.mark.parametrize("script", SCRIPTS)
@pytest.mark.parametrize(
    "endpoint, success_at, latency, attempts, waits, success",
    [
        ("ready", 1, 0, 1, 0, True),
        ("ready", 31, 0, 31, 30, True),
        ("ready", 90, 0, 90, 89, True),
        ("ready", 0, 0, 90, 89, False),
        # Thirty slow failures consume the 180-second deadline before attempt 31.
        ("ready", 31, 4, 30, 30, False),
        ("editorial", 31, 0, 30, 29, False),
    ],
)
def test_readiness(script, endpoint, success_at, latency, attempts, waits, success):
    source = (INSTALLERS / script).read_text(encoding="utf-8-sig")
    path = "/api/health/" + endpoint
    prefix = 'check "' if script.endswith(".sh") else '$ok = (Test-Url "'
    (call,) = [
        line.strip()
        for line in source.splitlines()
        if path in line and line.strip().startswith(prefix)
    ]
    if script.endswith(".sh"):
        command = bash_command(source, call, success_at, latency)
    else:
        command = powershell_command(source, call, success_at, latency)
    result = subprocess.run(command, text=True, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
    origin = (
        "https://fixture.invalid" if script == "install.sh" else "http://127.0.0.1:8020"
    )
    trace = [f"GET {origin}{path}", "wait 2"] * attempts
    verdict = str(success).lower() if script.endswith(".sh") else str(success)
    assert result.stdout.splitlines() == [*trace[: attempts + waits], verdict]


def test_next_exit_status_drop_in_only_for_standard_next_services(tmp_path):
    helper = "next-service-status.sh"
    command = f'bash "$INSTALL_DIR/deploy/installers/{helper}" /etc/systemd/system'
    for script in ("install.sh", "update.sh"):
        source = (INSTALLERS / script).read_text(encoding="utf8")
        assert command in source and source.index(command) < source.index(
            "systemctl daemon-reload"
        )

    shutil.copyfile(INSTALLERS / helper, tmp_path / helper)
    unit = (
        "[Service]\n"
        "ExecStart=/usr/bin/node node_modules/next/dist/bin/next start -H 127.0.0.1 -p 3010\n"
        "Restart=always\n"
    )
    for name in ("admin", "theme", "api", "plugins"):
        (tmp_path / f"mdhaps-{name}.service").write_text(
            unit, encoding="utf8", newline="\n"
        )

    def apply():
        subprocess.run(
            [*bash_shell(), f"bash ./{helper} ."], cwd=tmp_path, check=True, timeout=15
        )

    apply()
    for name in ("admin", "theme"):
        drop_in = tmp_path / f"mdhaps-{name}.service.d/50-mdhaps-next-exit.conf"
        assert (
            drop_in.read_text(encoding="utf8") == "[Service]\nSuccessExitStatus=143\n"
        )
        assert (tmp_path / f"mdhaps-{name}.service").read_text(encoding="utf8") == unit
    assert not (tmp_path / "mdhaps-api.service.d").exists()
    assert not (tmp_path / "mdhaps-plugins.service.d").exists()

    # Site-specific settings and non-standard start commands must survive updates.
    custom = tmp_path / "mdhaps-theme.service.d/50-mdhaps-next-exit.conf"
    custom.write_text("[Service]\nSuccessExitStatus=42\n", encoding="utf8")
    admin = tmp_path / "mdhaps-admin.service.d/50-mdhaps-next-exit.conf"
    admin.unlink()
    (tmp_path / "mdhaps-admin.service").write_text(
        unit.replace("node_modules/next/dist/bin/next", "local-server.js"),
        encoding="utf8",
        newline="\n",
    )
    apply()
    assert custom.read_text(encoding="utf8") == "[Service]\nSuccessExitStatus=42\n"
    assert not admin.exists()
