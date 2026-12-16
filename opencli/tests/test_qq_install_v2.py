"""QQ 安装器的 v2 校验和回滚测试，不连接 NapCat 或使用真实 HOME。"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "assets/qq-adapter/install.py"
spec = importlib.util.spec_from_file_location("qq_v2_installer", INSTALLER)
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class QQInstallerV2Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="qq-v2-", dir=ROOT / "tests")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.home = self.work / "用户 home"
        self.config = self.home / ".opencli"
        self.target = self.config / "clis/qq"
        self.version = "2.0.2"
        labels = sorted(Path(name).stem for name in installer.ADAPTER_FILES if not name.startswith("_"))
        self.report = {"ok": True, "data": {"ok": True, "errors": 0, "warnings": 0,
                      "commands": len(labels), "results": [{"label": f"qq/{name}", "errors": [], "warnings": []}
                                                           for name in labels]}}
        self.output = json.dumps(self.report)
        self.exit_code = 0
        self.calls = []

    def dispatch(self, args, **kwargs):
        self.calls.append(args[1:])
        if args[1:] == ["--version"]:
            return subprocess.CompletedProcess(args, 0, self.version + "\n", "")
        self.assertEqual(args[1:], ["adapter", "check", "qq"])
        self.assertEqual(kwargs["env"]["HOME"], str(self.home))
        self.assertEqual(kwargs.get("encoding"), "utf-8")
        return subprocess.CompletedProcess(args, self.exit_code, self.output, "")

    def run_installer(self, *args, available=True):
        argv = [str(INSTALLER), "--asset-root", str(INSTALLER.parent), "--opencli-dir", str(self.config), *args]
        with patch.object(sys, "argv", argv), patch.object(installer.shutil, "which", return_value="opencli" if available else None), \
                patch.object(installer.subprocess, "run", side_effect=self.dispatch):
            return installer.main()

    def old_install(self):
        self.target.mkdir(parents=True)
        (self.target / "old.js").write_text("保留已有修改", encoding="utf-8")
        return (self.target / "old.js").read_bytes()

    def test_v2_checks_use_structured_output_without_format_flag(self):
        self.assertEqual(self.run_installer(), 0)
        self.assertEqual(self.calls, [["--version"], ["adapter", "check", "qq"]])
        self.assertEqual({path.name for path in self.target.iterdir()}, installer.ADAPTER_FILES)

    def test_invalid_check_cannot_replace_existing_adapter(self):
        before = self.old_install()
        invalid = ["[]", "{}", "not JSON", json.dumps(self.report) + "\nextra stdout"]
        for report in (
            {"ok": False, "error": {"code": "INVALID"}},
            {"ok": "true", "data": self.report["data"]},
            {"ok": True, "data": {**self.report["data"], "ok": False}},
            {"ok": True, "data": {**self.report["data"], "errors": 1}},
            {"ok": True, "data": {**self.report["data"], "commands": "14"}},
            {"ok": True, "data": {**self.report["data"], "commands": 0, "results": []}},
            {"ok": True, "data": {**self.report["data"], "results": []}},
            {"ok": True, "data": {**self.report["data"], "commands": 1,
                                  "results": [{"label": "qq/status", "errors": [], "warnings": []}]}},
        ):
            invalid.append(json.dumps(report))
        for output in invalid:
            with self.subTest(output=output):
                self.output = output
                with self.assertRaises((RuntimeError, SystemExit)):
                    self.run_installer("--force")
                self.assertEqual((self.target / "old.js").read_bytes(), before)
                self.assertEqual({path.name for path in self.target.iterdir()}, {"old.js"})

    def test_nonzero_exit_cannot_be_masked_by_success_payload(self):
        before = self.old_install()
        self.exit_code = 1
        with self.assertRaises((RuntimeError, SystemExit)):
            self.run_installer("--force")
        self.assertEqual((self.target / "old.js").read_bytes(), before)

    def test_missing_or_old_cli_stops_before_replacing_files(self):
        before = self.old_install()
        with self.assertRaises(SystemExit):
            self.run_installer("--force", available=False)
        for version in ("1.8.7", "", "2.0.0-beta.1"):
            with self.subTest(version=version):
                self.version = version
                with self.assertRaises(SystemExit):
                    self.run_installer("--force")
                self.assertEqual((self.target / "old.js").read_bytes(), before)
                self.assertFalse((self.config / "backups").exists())

    def test_copy_failure_before_switch_preserves_original(self):
        before = self.old_install()
        with patch.object(installer.shutil, "copy2", side_effect=OSError("copy failed")):
            with self.assertRaises(OSError):
                self.run_installer("--force")
        self.assertEqual((self.target / "old.js").read_bytes(), before)

    def test_backup_directory_failure_keeps_unmoved_original(self):
        before = self.old_install()
        mkdir = Path.mkdir
        def deny_backup(path, *args, **kwargs):
            if "backups" in path.parts:
                raise PermissionError("backup directory denied")
            return mkdir(path, *args, **kwargs)
        with patch.object(Path, "mkdir", new=deny_backup):
            with self.assertRaises(PermissionError):
                self.run_installer("--force")
        self.assertEqual((self.target / "old.js").read_bytes(), before)

    def test_backup_move_failure_keeps_unmoved_original(self):
        before = self.old_install()
        with patch.object(installer.shutil, "move", side_effect=PermissionError("move denied")):
            with self.assertRaises(PermissionError):
                self.run_installer("--force")
        self.assertEqual((self.target / "old.js").read_bytes(), before)

    def test_dry_run_does_not_create_state_or_run_cli(self):
        self.assertEqual(self.run_installer("--dry-run"), 0)
        self.assertEqual(self.calls, [])
        self.assertFalse(self.config.exists())

    def test_process_error_rolls_back_replacement(self):
        before = self.old_install()
        dispatch = self.dispatch
        def fail_check(args, **kwargs):
            if args[1:] == ["adapter", "check", "qq"]:
                raise subprocess.TimeoutExpired(args, 120)
            return dispatch(args, **kwargs)
        self.dispatch = fail_check
        with self.assertRaises(subprocess.TimeoutExpired):
            self.run_installer("--force")
        self.assertEqual((self.target / "old.js").read_bytes(), before)

    def test_real_v2_structure_check_in_isolated_home(self):
        cli = shutil.which("opencli")
        self.assertIsNotNone(cli, "需要 PATH 中已有 OpenCLI v2，不静默跳过")
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                   OPENCLI_CONFIG_DIR=str(self.config), PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run([sys.executable, "-B", str(INSTALLER), "--opencli-dir", str(self.config)],
                                env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("opencli adapter check: PASS", result.stdout)
        self.assertEqual({path.name for path in self.target.iterdir()}, installer.ADAPTER_FILES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
