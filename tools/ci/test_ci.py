import io
import json
import os
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import check_tree
import e2e


class TreeTests(unittest.TestCase):
    def test_reject_local_paths_at_any_depth(self):
        for path in (
            "AGENTS.md", ".devin/workflows/notes.md", "core/Agents.MD", "tools/.codex/settings.json",
            ".env", "core/api/.env.production", "themes/default/.env.example.local",
            "deploy/TLS.PEM", "id_ed25519", "keys/server.key", ".npmrc", "config/site-settings.json",
            "content/uploads/image.png", "data/users.json", "core/api/content/form-files/x.pdf",
            "core/content/uploads/user.png", "db.sqlite3-wal", "plugins/custom/settings.json",
            "playwright/.auth/admin.json", "e2e-data/db", "test-results/details.md", "trace.zip",
        ):
            with self.subTest(path=path):
                self.assertTrue(check_tree.blocked(path))

    def test_allow_templates_and_repository_placeholders(self):
        for path in (
            "config/.gitkeep", "data/.gitkeep", "content/cache/.gitkeep", "content/uploads/.gitkeep",
            "plugins/README.md", "core/api/.env.example", "themes/default/.env.development.example",
            "core/api/app/db/models/api_key.py", "examples/studio/content-types.json",
        ):
            with self.subTest(path=path):
                self.assertFalse(check_tree.blocked(path))

    def test_committed_tree_and_unusual_names(self):
        with patch.object(check_tree.subprocess, "check_output", return_value=b"a\nb\0x y\0") as git:
            self.assertEqual(check_tree.tracked(), ["a\nb", "x y"])
        self.assertEqual(git.call_args.args[0], ["git", "ls-tree", "-rz", "--name-only", "HEAD"])


class BrowserTests(unittest.TestCase):
    def test_only_counts_and_checked_locations_reach_the_log(self):
        result = {
            "errorLocation": {"file": (e2e.SPECS / "editorial.spec.ts").as_posix(), "line": 62},
            "error": {"message": "private credentials"},
            "stdout": [{"text": "private headers"}],
            "attachments": [{"path": "private screenshot"}],
        }
        spec = {"file": "editorial.spec.ts", "line": 6, "title": "private title", "ok": False,
                "tests": [{"results": [result]}]}
        report = {
            "stats": {"expected": 3, "unexpected": 2, "skipped": 1, "flaky": 0},
            "errors": ["private error"],
            "suites": [{"specs": [], "suites": [{"specs": [spec, {**spec, "file": "private\npath"}]}]}],
        }
        output = io.StringIO()
        with (
            patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""}),
            patch.object(e2e.subprocess, "run") as run,
            patch.object(Path, "read_bytes", return_value=json.dumps(report).encode()),
            redirect_stdout(output),
        ):
            run.return_value.returncode = 1
            self.assertEqual(e2e.main(), 1)
        self.assertIn("--trace=off", run.call_args.args[0])
        self.assertIn("--reporter=json", run.call_args.args[0])
        self.assertEqual(run.call_args.kwargs["stderr"], e2e.subprocess.DEVNULL)
        self.assertEqual(run.call_args.kwargs["stdout"], e2e.subprocess.DEVNULL)
        self.assertEqual(
            output.getvalue(),
            "Playwright expected=3 unexpected=2 skipped=1 flaky=0 errors=1\n"
            "Failed at tests/e2e/editorial.spec.ts:62\n",
        )

    def test_required_browser_and_files_must_run_and_pass_once(self):
        name = "browser-session.spec.ts"
        test = {"projectName": "webkit", "status": "expected", "results": [{"status": "passed"}]}
        spec = {"file": name, "ok": True, "tests": [test]}
        report = {
            "stats": {"expected": 1, "unexpected": 0, "skipped": 0, "flaky": 0},
            "errors": [],
            "suites": [{"specs": [], "suites": [{"specs": [spec]}]}],
        }

        def run(*specs):
            with (
                patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": "", "E2E_BROWSER": "webkit"}),
                patch.object(e2e.subprocess, "run") as runner,
                patch.object(Path, "read_bytes", return_value=json.dumps(report).encode()),
                redirect_stdout(io.StringIO()),
            ):
                runner.return_value.returncode = 0
                code = e2e.main(specs=specs)
                self.assertEqual(runner.call_args.args[0][-len(specs):], list(specs))
                return code

        self.assertEqual(run(name), 0)
        self.assertEqual(run(name, "publish.spec.ts"), 1)
        for key in ("skipped", "unexpected", "flaky"):
            report["stats"][key] = 1
            self.assertEqual(run(name), 1)
            report["stats"][key] = 0
        test["projectName"] = "chromium"
        self.assertEqual(run(name), 1)
        test["projectName"] = "webkit"
        test["results"].insert(0, {"status": "failed"})
        self.assertEqual(run(name), 1)

    def test_missing_report_cannot_pass(self):
        with patch.object(e2e.subprocess, "run"), self.assertRaisesRegex(SystemExit, "valid report"):
            e2e.main()
