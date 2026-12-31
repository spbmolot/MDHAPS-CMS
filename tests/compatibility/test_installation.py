"""Tests for the installation evidence accepted by the rehearsal."""

import json
import os
import signal
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

import reboot_report
from installation import local_env, ports, run
from installation_probe import (
    check_step,
    confirm_rollback,
    lead,
    login,
    machine_boot,
    origin_url,
    publish,
    require_local_origin,
    running_services,
    REQUIRED_SERVICES,
    verify,
    version_number,
)


with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "deploy/installers"), *sys.path]):
    import verify_theme


class BuildProcessTests(unittest.TestCase):
    def test_failed_build_keeps_its_status(self):
        with self.assertRaises(subprocess.CalledProcessError) as error:
            run(sys.executable, "-c", "raise SystemExit(7)", cwd=Path.cwd(), env=local_env())
        self.assertEqual(error.exception.returncode, 7)

    def test_timeout_stops_the_build_tree_and_preserves_the_error(self):
        with patch("installation.subprocess.Popen") as launch, patch("installation.stop") as stop, patch(
            "installation.os.killpg", create=True
        ) as kill_group:
            process = launch.return_value.__enter__.return_value
            timeout = subprocess.TimeoutExpired(["pnpm"], 1200)
            process.wait.side_effect = timeout
            with self.assertRaises(subprocess.TimeoutExpired) as error:
                run("pnpm", cwd=Path.cwd(), env=local_env())
            self.assertIs(error.exception, timeout)
            self.assertEqual(launch.call_args.kwargs["start_new_session"], os.name != "nt")
            process.wait.assert_called_once_with(timeout=1200)
            if os.name == "nt":
                stop.assert_called_once_with(process)
                kill_group.assert_not_called()
            else:
                kill_group.assert_called_once_with(process.pid, signal.SIGKILL)
                stop.assert_not_called()


class InstallationTests(unittest.TestCase):
    def setUp(self):
        self.target = {"origin": "https://site.test", "theme": "default"}
        self.vm = {"os": "Linux", "host": "host-a", "boot": "first"}
        self.new = dict(self.vm, boot="second")
        self.state = {"target": self.target, "history": [], "records": []}

    def record(self, step, version, identity):
        check_step(self.state, step, self.target, identity, version)
        self.state["history"].append(dict(identity, step=step, version=version))
        if step in ("installed", "rebooted"):
            self.state["records"].append({"post": "example"})
        if step == "upgraded":
            self.state["candidate_record"] = {"post": "example"}

    def test_running_build_must_match_all_manifest_fields_and_api(self):
        for theme in ("studio", "default"):
            manifest = json.loads(
                (verify_theme.ROOT / "themes" / theme / "theme.json").read_text(encoding="utf8")
            )
            runtime = dict(manifest, theme=theme)
            api = {"theme": theme}
            with patch.object(verify_theme, "get_json", side_effect=[runtime, api]):
                verify_theme.verify(theme, 3012, 8020)
            for key in ("theme", "version", "pageBlocks", "locales", "reservedSlugs"):
                with self.subTest(theme=theme, key=key), patch.object(
                    verify_theme, "get_json", side_effect=[{**runtime, key: "wrong"}, api]
                ), self.assertRaises(ValueError):
                    verify_theme.verify(theme, 3012, 8020)
            with patch.object(verify_theme, "get_json", side_effect=[runtime, {}]), self.assertRaises(ValueError):
                verify_theme.verify(theme, 3012, 8020)

    def test_probe_rejects_missing_inactive_or_manual_services(self):
        names = sorted(REQUIRED_SERVICES)
        for name, mode, state, pid in (
            (None, "Auto", "Running", 23),
            (names[-1], "Manual", "Running", 23),
            (names[-1], "Auto", "Stopped", 13),
            (names[-1], "Auto", "Running", 0),
            (names[-1], "Auto", "Running", 23),
        ):
            services = [dict(Name=s, StartMode="Auto", State="Running", ProcessId=11) for s in names[:-1]]
            if name:
                services.append(dict(Name=name, StartMode=mode, State=state, ProcessId=pid))
            with patch("installation_probe.subprocess.check_output", return_value=json.dumps(services)):
                if name and mode == "Auto" and state == "Running" and pid:
                    self.assertEqual(running_services("Windows"), names)
                else:
                    with self.assertRaises(RuntimeError):
                        running_services("Windows")
        listing = "".join(f"{name}.service enabled enabled\n" for name in names)
        status = "ActiveState=active\nSubState=running\nMainPID=32\n"
        with patch("installation_probe.subprocess.check_output", side_effect=[listing] + [status] * 4):
            self.assertEqual(running_services("Linux"), names)
        for invalid in (listing.replace(" enabled ", " disabled ", 1), listing.splitlines()[0]):
            with patch("installation_probe.subprocess.check_output", side_effect=[invalid, status]):
                with self.assertRaises(RuntimeError):
                    running_services("Linux")

    def test_service_set_must_be_unchanged_after_boot(self):
        first = dict(self.vm, services=sorted(REQUIRED_SERVICES | {"mdhaps-search"}))
        self.record("installed", "2.0.0-rc.1", first)
        with self.assertRaisesRegex(RuntimeError, "set of active services"):
            self.record("rebooted", "2.0.0-rc.1", dict(self.new, services=sorted(REQUIRED_SERVICES)))
        self.record("rebooted", "2.0.0-rc.1", dict(self.new, services=first["services"]))

    def test_boot_summary_checks_identity_and_redacts_private_details(self):
        version = "2.0.0-rc.1"
        identity = dict(
            os="Linux", version=version, host="f"*64, services=sorted(REQUIRED_SERVICES)
        )
        steps = [
            dict(identity, step="installed", boot="a"*64),
            dict(identity, step="rebooted", boot="b"*64),
        ]
        state = {
            "target": self.target,
            "history": steps,
            "records": [
                {k: f"private-{i}-{k}" for k in ("slug", "post", "form", "lead")}
                for i in (1, 2)
            ],
        }
        summary = reboot_report.report(state, version)
        self.assertTrue(summary["os_reboot_verified"])
        text = json.dumps(summary)
        for private in ("site.test", "private-", identity["host"], steps[0]["boot"]):
            self.assertNotIn(private, text)
        for invalid in (
            {"host": "0" * 64}, {"boot": "a" * 64}, {"services": []},
            {"version": "1.9.1"}, {"step": "installed"}, {"os": "Windows"},
        ):
            with self.assertRaises(RuntimeError):
                reboot_report.report(dict(state, history=[steps[0], {**steps[1], **invalid}]), version)
        with self.assertRaisesRegex(RuntimeError, "distinct"):
            reboot_report.report(dict(state, records=state["records"][:1]*2), version)

    def test_requires_real_reboot_on_same_host(self):
        self.record("installed", "1.3.1", self.vm)
        for invalid in (self.vm, dict(self.new, host="host-b"), dict(self.new, os="Windows")):
            with self.assertRaises(RuntimeError):
                self.record("rebooted", "1.3.1", invalid)
        self.record("rebooted", "1.3.1", self.new)
        with self.assertRaises(RuntimeError):
            self.record("upgraded", "1.3.1", self.new)
        with self.assertRaises(RuntimeError):
            self.record("upgraded", "1.2.0", self.new)
        self.record("upgraded", "1.9.0", self.new)
        with self.assertRaises(RuntimeError):
            self.record("restored", "1.9.0", self.new)
        self.record("restored", "1.3.1", self.new)

    def test_prereleases_are_distinct_from_the_stable_release(self):
        sequence = [
            "1.9.0",
            "2.0.0-beta.1",
            "2.0.0-beta.2",
            "2.0.0-beta.3",
            "2.0.0-beta.10",
            "2.0.0-rc.1",
            "2.0.0",
        ]
        for previous, target in zip(sequence, sequence[1:], strict=False):
            self.assertLess(version_number(previous), version_number(target))
        for bad in ("2.0.0-", "2.0.0-beta.01", "2.0.0-beta..1", "2.0.0-rc.", "02.0.0", None):
            with self.assertRaises(RuntimeError):
                version_number(bad)
        self.record("installed", "2.0.0-beta.1", self.vm)
        self.record("rebooted", "2.0.0-beta.1", self.new)
        self.record("upgraded", "2.0.0", self.new)
        self.record("restored", "2.0.0-beta.1", self.new)

    def test_machine_evidence_stable_without_reboot(self):
        first = machine_boot()
        self.assertEqual(first, machine_boot())
        for field in ("host", "boot"):
            self.assertRegex(first[field], r"^[a-f0-9]{64}$")

    def test_disallow_cross_site_or_skipped_stages(self):
        self.record("installed", "1.3.1", self.vm)
        with self.assertRaises(RuntimeError):
            check_step(self.state, "rebooted", dict(self.target, theme="studio"), self.new, "1.3.1")
        with self.assertRaises(RuntimeError):
            self.record("restored", "1.3.1", self.new)
        self.state["records"].clear()
        with self.assertRaises(RuntimeError):
            self.record("rebooted", "1.3.1", self.new)

    def test_no_credentials_in_url_and_no_external_environment(self):
        for invalid in (
            "http://host",
            "https://name:password@host",
            "https://host/path",
            "https://host?key=secret",
            "https://host/#details",
        ):
            with self.assertRaises(RuntimeError):
                origin_url(invalid)
        self.assertEqual(origin_url("https://site.test/"), "https://site.test")
        with patch.dict(
            os.environ,
            {
                "DATABASE_URL": "production",
                "REDIS_URL": "production",
                "MDHAPS_ADMIN_PASSWORD": "secret",
                "THEME_RUNTIME_URL": "live",
            },
        ):
            self.assertTrue(
                {"DATABASE_URL", "REDIS_URL", "MDHAPS_ADMIN_PASSWORD", "THEME_RUNTIME_URL"}.isdisjoint(
                    local_env()
                )
            )
        self.assertEqual(len(set(ports())), 3)

    def test_reboot_on_another_server_cannot_count(self):
        require_local_origin("https://127.0.0.1")
        with patch("installation_probe.socket.socket") as sock:
            sock.return_value.__enter__.return_value.bind.side_effect = OSError("not our IP")
            with self.assertRaisesRegex(RuntimeError, "this machine"):
                require_local_origin("https://192.0.2.1")

    def test_lost_or_duplicated_lead_is_a_failure(self):
        receipt = {"slug": "probe", "form": "1"}
        for data in (
            {"total": 0, "items": []},
            {"total": 2, "items": [{}, {}]},
            {"total": 1, "items": [{"values": {"email": "another@example.org"}}]},
        ):
            transport = httpx.MockTransport(lambda req: httpx.Response(200, json=data))
            with httpx.Client(base_url="https://site.test", transport=transport) as client:
                with self.assertRaises(RuntimeError):
                    lead(client, {}, receipt)

    def test_reject_partial_rollback(self):
        receipt = {"slug": "rehearsal-" + "e" * 20, "form": "candidate-only"}
        for status, total in ((200, 0), (404, 1), (404, 0)):

            def handle(request):
                if request.url.path == "/api/leads":
                    self.assertEqual(request.url.params["form_id"], receipt["form"])
                    return httpx.Response(200, json={"total": total})
                return httpx.Response(status)

            with httpx.Client(
                base_url="https://site.test", transport=httpx.MockTransport(handle)
            ) as client:
                if status == 404 and total == 0:
                    confirm_rollback(client, {}, "default", receipt)
                else:
                    with self.assertRaises(RuntimeError):
                        confirm_rollback(client, {}, "default", receipt)

    def test_login_checks_infrastructure_before_sending_credentials(self):
        for result in (
            {"database": "degraded", "redis": "connected"},
            {"database": "healthy", "redis": "disconnected"},
        ):

            def handle(request):
                self.assertEqual(request.url.path, "/api/health")
                return httpx.Response(200, json={"version": "1.9.0", **result})

            with httpx.Client(
                base_url="https://site.test", transport=httpx.MockTransport(handle)
            ) as client:
                with self.assertRaises(RuntimeError):
                    login(client, {}, "1.9.0", "default", "/admin/login")

    def test_service_and_post_must_render_the_new_content_without_a_soft_404(self):
        for theme in ("default", "studio"):
            record = {}
            missing = 404

            def handle(request):
                path = request.url.path
                if "/public/forms/" in path:
                    self.assertNotIn("Authorization", request.headers)
                if path == "/api/content/service/house":
                    return httpx.Response(200, json={"fields": {"specialist": "vera"}})
                if request.method == "POST" and path.startswith("/api/content/"):
                    record.update(json.loads(request.content))
                    if theme == "studio":
                        self.assertEqual(record["fields"]["specialist"], "vera")
                    return httpx.Response(201, json={"id": "post"})
                if path.startswith("/api/content/"):
                    return httpx.Response(200, json={"id": "post", **record})
                if path == "/api/forms":
                    return httpx.Response(201, json={"id": "form", "version": 1})
                if path.endswith("/view"):
                    return httpx.Response(200, json={"token": "challenge"})
                if path.endswith("/submit"):
                    self.assertIn(b"challenge", request.content)
                    return httpx.Response(201, json={"ok": True})
                if path == "/api/leads":
                    return httpx.Response(
                        200,
                        json={
                            "total": 1,
                            "items": [
                                {"values": {"email": record["slug"] + "@example.org"}, "id": "lead"}
                            ],
                        },
                    )
                self.assertTrue(path.startswith("/services/" if theme == "studio" else "/blog/"))
                return httpx.Response(
                    missing if path.endswith("-missing") else 200,
                    headers={"content-type": "text/html"},
                    text="<h1>" + record["slug"] + "</h1>",
                )

            with httpx.Client(
                base_url="https://site.test", transport=httpx.MockTransport(handle)
            ) as client:
                headers = {"Authorization": "Bearer fake"}
                receipt = publish(client, headers, theme)
                verify(client, headers, theme, "https://site.test", receipt)
                self.assertNotIn("challenge", json.dumps(receipt))
                missing = 200
                with self.assertRaisesRegex(RuntimeError, "404"):
                    verify(client, headers, theme, "https://site.test", receipt)


if __name__ == "__main__":
    unittest.main()
