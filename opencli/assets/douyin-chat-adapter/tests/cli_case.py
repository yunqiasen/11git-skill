"""通过隔离安装后的真实 OpenCLI 命令验证适配器"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PYTHON = os.environ.get("OPENCLI_TEST_PYTHON", sys.executable)


class CliCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sandbox = tempfile.TemporaryDirectory(prefix="抖音集成 tests-", dir=ROOT / "tests")
        cls.base = Path(cls.sandbox.name)
        cls.asset = cls.base / "moved skill" / "douyin-chat-adapter"
        shutil.copytree(ROOT, cls.asset, ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc"))
        subprocess.run([sys.executable, "-B", str(cls.asset / "scripts/build.py")],
                       check=True, capture_output=True, text=True)
        cls.opencli = shutil.which("opencli")
        if not cls.opencli:
            raise RuntimeError("集成测试需要现有 opencli，不能静默跳过")

    @classmethod
    def tearDownClass(cls):
        cls.sandbox.cleanup()

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="user-", dir=self.base))
        self.config_dir = self.home / ".opencli"
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        OPENCLI_CONFIG_DIR=str(self.config_dir),
                        OPENCLI_DOUYIN_PYTHON=PYTHON, PYTHONDONTWRITEBYTECODE="1")
        self.env.pop("OPENCLI_DOUYIN_CONFIG", None)
        self.env.pop("OPENCLI_DOUYIN_FIXTURE", None)
        result = subprocess.run(
            [sys.executable, "-B", str(self.asset / "scripts/install.py"),
             "--opencli-dir", str(self.config_dir), "--no-verify"],
            capture_output=True, text=True, env=self.env, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def cli(self, *args, input=None, expected=0, timeout=60):
        result = subprocess.run([self.opencli, "douyin", *args, "-f", "json"],
                                input=input, capture_output=True, text=True,
                                cwd=self.home, env=self.env, timeout=timeout)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        if "--help" not in args:
            envelope = json.loads(result.stdout)
            self.assertIsInstance(envelope, dict)
            self.assertIs(envelope.get("ok"), expected == 0)
            if expected == 0:
                self.assertIn("data", envelope)
            else:
                self.assertIsInstance(envelope.get("error"), dict)
                self.assertTrue(envelope["error"].get("code"))
        return result

    def rows(self, *args, **kwargs):
        return json.loads(self.cli(*args, **kwargs).stdout)["data"]

    def error_text(self, result):
        envelope = json.loads(result.stdout)
        self.assertIs(envelope.get("ok"), False)
        return json.dumps(envelope["error"], ensure_ascii=False)
