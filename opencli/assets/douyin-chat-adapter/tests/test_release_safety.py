"""安装回滚和私有文件权限的纯本地边界测试。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import subprocess
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "scripts"))

from opencli_douyin import config
import install
import uninstall


class ReleaseSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix=".release-safety-", dir=ROOT / "tests")
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)

    def test_probe_decodes_utf8_tool_paths_in_ansi_parent(self):
        runner = self.home / "probe.py"
        tools = {"ffmpeg": "C:\\工具\\ffmpeg.exe", "ffprobe": "C:\\工具\\ffprobe.exe"}
        expected = {"ok": True, "python_version": "3.12.12", "missing": [], "tools": tools}
        runner.write_text("import json\nprint(json.dumps(" + repr(expected) + ", ensure_ascii=False))\n", encoding="utf-8")
        with patch.object(subprocess, "_text_encoding", return_value="cp1252"):
            result = install.runtime_probe(sys.executable, runner, install.verification_env(self.home / ".opencli"))
        self.assertTrue(result["ok"])
        self.assertEqual(result["tools"], tools)

    def test_restore_copy_failure_preserves_current_adapter(self):
        target = self.home / ".opencli/clis/douyin"
        target.mkdir(parents=True)
        (target / "keep.js").write_text("current version", encoding="utf-8")
        backup = self.home / ".opencli/backups/douyin-chat-adapter/20260101/douyin"
        backup.mkdir(parents=True)
        (backup / "old.js").write_text("backup version", encoding="utf-8")
        argv = ["uninstall.py", "--opencli-dir", str(self.home / ".opencli"), "--restore-latest", "--yes"]
        with patch.object(sys, "argv", argv), patch.object(uninstall.shutil, "copytree", side_effect=OSError("copy failed")):
            with self.assertRaises(OSError):
                uninstall.main()
        self.assertTrue((target / "keep.js").is_file())
        self.assertEqual((target / "keep.js").read_text(encoding="utf-8"), "current version")
        self.assertEqual((backup / "old.js").read_text(encoding="utf-8"), "backup version")

    def test_private_write_failure_preserves_previous_file(self):
        target = self.home / "config.json"
        target.write_text('{"before":true}', encoding="utf-8")
        with patch.object(config, "restrict_private_file", side_effect=OSError("permission failed"), create=True):
            with self.assertRaises(OSError):
                config.atomic_json(target, {"after": True}, private=True)
        self.assertEqual(target.read_text(encoding="utf-8"), '{"before":true}')
        self.assertEqual(list(self.home.glob(".douyin-*.tmp")), [])

    def test_windows_private_acl_does_not_use_posix_fchmod(self):
        target = self.home / "private.json"
        security = SimpleNamespace(ConvertStringSecurityDescriptorToSecurityDescriptorW=Mock(return_value=True),
                                   SetFileSecurityW=Mock(return_value=True))
        kernel = SimpleNamespace(LocalFree=Mock())
        libraries = {"advapi32": security, "kernel32": kernel}
        with patch.object(ctypes, "WinDLL", side_effect=lambda name, **kwargs: libraries[name], create=True), patch.object(config.os, "name", "nt"):
            config.restrict_private_file(target, -1)
        self.assertEqual(security.ConvertStringSecurityDescriptorToSecurityDescriptorW.call_args.args[0], "D:P(A;;FA;;;OW)(A;;FA;;;SY)")
        self.assertEqual(security.SetFileSecurityW.call_args.args[:2], (str(target), 0x80000004))
        self.assertEqual(security.SetFileSecurityW.restype, wintypes.BOOL)
        kernel.LocalFree.assert_called_once()

    def test_restore_success_keeps_both_versions_and_user_data(self):
        target = self.home / ".opencli/clis/douyin"
        target.mkdir(parents=True)
        (target / "current.js").write_text("current", encoding="utf-8")
        backup = self.home / ".opencli/backups/douyin-chat-adapter/20260101/douyin"
        backup.mkdir(parents=True)
        (backup / "old.js").write_text("old", encoding="utf-8")
        data = self.home / ".opencli/data/keep.json"
        data.parent.mkdir()
        data.write_text("[]", encoding="utf-8")
        argv = ["uninstall.py", "--opencli-dir", str(self.home / ".opencli"), "--restore-latest", "--yes"]
        with patch.object(sys, "argv", argv):
            self.assertEqual(uninstall.main(), 0)
        self.assertEqual((target / "old.js").read_text(encoding="utf-8"), "old")
        self.assertTrue(list((self.home / ".opencli/backups").glob("**/current.js")))
        self.assertEqual(data.read_text(encoding="utf-8"), "[]")

    def test_runtime_reports_unavailable_timezone_database(self):
        from opencli_douyin import runtime
        from zoneinfo import ZoneInfoNotFoundError
        with patch.object(runtime, "ZoneInfo", side_effect=ZoneInfoNotFoundError("missing"), create=True):
            report = runtime.check_runtime(config.defaults())
        self.assertFalse(report["ok"])
        self.assertIn("IANA timezone data (tzdata)", report["missing"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
