"""Run only the real readiness functions and their call sites, with fake HTTP and time."""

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


def bash_command(source, call, success_at, latency):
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
    return [bash, "--noprofile", "--norc", "-c", program]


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
