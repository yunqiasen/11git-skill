"""验证真实 OpenCLI v2 的发现、输出与结构检查契约，不请求平台。"""
import json
import subprocess

from cli_case import CliCase, ROOT


class CliV2Tests(CliCase):
    def host(self, *args):
        result = subprocess.run([self.opencli, *args], env=self.env, cwd=self.home,
                                capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        envelope = json.loads(result.stdout)
        self.assertIs(envelope.get("ok"), True)
        return envelope["data"]

    def test_v2_snapshot_and_minimum_version_are_pinned(self):
        lock = json.loads((ROOT / "upstream.lock.json").read_text(encoding="utf-8"))
        manifest = json.loads((self.asset / "bundle/douyin-enhanced-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["version"], "2.0.2")
        self.assertEqual(manifest["upstream_version"], lock["version"])
        self.assertEqual(manifest["minimum_opencli_version"], "2.0.0")
        self.assertIn("detail", manifest["commands"])
        self.assertIn("video-detail", manifest["commands"])

    def test_status_is_wrapped_once_by_cli(self):
        envelope = json.loads(self.cli("status").stdout)
        self.assertIs(envelope["ok"], True)
        self.assertIsInstance(envelope["data"], list)
        self.assertEqual(len(envelope["data"]), 1)
        self.assertIn("runtime", envelope["data"][0])
        self.assertNotIn("ok", envelope["data"][0])

    def test_paginated_discovery_includes_official_and_custom_commands(self):
        commands = []
        offset = 0
        offsets = set()
        while True:
            self.assertNotIn(offset, offsets)
            offsets.add(offset)
            data = self.host("list", "--site", "douyin", "--limit", "7", "--offset", str(offset))
            self.assertIsInstance(data["commands"], list)
            commands.extend(row["command"] for row in data["commands"])
            if "nextOffset" not in data:
                break
            self.assertGreater(data["nextOffset"], offset)
            offset = data["nextOffset"]
        manifest = json.loads((self.asset / "bundle/douyin-enhanced-manifest.json").read_text(encoding="utf-8"))
        expected = {f"douyin {command}" for command in manifest["commands"]}
        self.assertEqual(set(commands), expected)
        self.assertEqual(len(commands), data["total"])

    def test_adapter_check_validates_all_registered_definitions(self):
        data = self.host("adapter", "check", "douyin")
        self.assertIs(data["ok"], True)
        self.assertEqual(data["errors"], 0)
        self.assertEqual(data["commands"], 31)
        self.assertEqual(len(data["results"]), data["commands"])
        self.assertTrue(all(row["errors"] == [] for row in data["results"]))

    def test_argument_error_is_structured_on_stdout(self):
        result = self.cli("comments", "not-a-work-id", expected=2)
        error = json.loads(result.stdout)["error"]
        self.assertEqual(error["code"], "ARGUMENT")
        self.assertEqual(error["exitCode"], 2)
        self.assertTrue(error["message"])
