import json
import unittest

from cli_case import CliCase


class RuntimeTests(CliCase):
    def test_pipe_encoding_is_utf8_even_with_non_utf8_environment(self):
        self.env["PYTHONIOENCODING"] = "cp1252"
        self.env["PYTHONUTF8"] = "0"
        value = self.rows("config", "--set", json.dumps({"output_dir": str(self.home / "中文作品")}, ensure_ascii=False))[0]
        self.assertEqual(value["config"]["output_dir"], str(self.home / "中文作品"))
        result = self.cli("config", "--set", '{"cookie":"不要输出"}', expected=2)
        self.assertIn("ARGUMENT", self.error_text(result))
        self.assertNotIn("不要输出", result.stdout + result.stderr)

    def test_runner_json_errors_are_utf8_without_js_wrapper(self):
        import subprocess
        from cli_case import PYTHON
        env = {**self.env, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        runner = self.config_dir / "clis/douyin/_engine/runner.py"
        result = subprocess.run([PYTHON, "-B", str(runner)],
                                input=b'{"protocol_version":1,"operation":"unknown","args":{}}',
                                capture_output=True, env=env, timeout=10)
        self.assertEqual(result.returncode, 2, result.stderr.decode("utf-8", errors="replace"))
        self.assertEqual(json.loads(result.stdout.decode("utf-8"))["error"]["message"], "未知的适配器操作")

    def test_installed_adapter_reports_runtime_without_claiming_login(self):
        result = self.rows("status")[0]
        self.assertEqual(result["protocol_version"], 1)
        self.assertTrue(result["runtime"]["ok"])
        self.assertEqual(result["core"]["version"], "5.8")
        self.assertEqual(result["authentication"], "not_configured")
        self.assertEqual(result["chat"], "not_checked")
        self.assertFalse((self.asset / "Volume").exists())
        self.assertFalse((self.config_dir / "clis/douyin/_engine/vendor/tiktokdownloader/Volume").exists())

    def test_config_update_preserves_values_and_rejects_secrets(self):
        directory = str(self.home / "my media")
        result = self.rows("config", "--set", json.dumps({"output_dir": directory, "image_seconds": 4}))[0]
        self.assertEqual(result["config"]["output_dir"], directory)
        self.assertEqual(self.rows("config")[0]["config"]["image_seconds"], 4)
        rejected = self.cli("config", "--set", '{"cookie":"secret"}', expected=2)
        self.assertNotIn("secret", rejected.stdout + rejected.stderr)
        self.assertEqual(self.rows("config")[0]["config"]["output_dir"], directory)

    def test_proxy_without_scheme_cannot_echo_credentials(self):
        result=self.cli("config","--set",'{"proxy":"alice:private-value@proxy.example:8080"}',expected=2)
        self.assertNotIn("private-value",result.stdout+result.stderr)
        self.assertFalse((self.config_dir/"douyin.json").exists())

    def test_missing_interpreter_does_not_return_success(self):
        self.env["OPENCLI_DOUYIN_PYTHON"] = str(self.home / "missing-python")
        result = self.cli("status", expected=78)
        self.assertNotIn("data", json.loads(result.stdout))

    def test_tool_path_override_is_reported_as_unavailable(self):
        self.rows("config", "--set", json.dumps({"ffmpeg": str(self.home / "missing-ffmpeg")}))
        result = self.rows("status")[0]
        self.assertFalse(result["runtime"]["ok"])
        self.assertIn("ffmpeg", result["runtime"]["missing"])

    def test_malformed_config_is_a_configuration_error_not_usage(self):
        (self.config_dir / "douyin.json").write_text('{"concurrency": "bad"}', encoding="utf-8")
        result = self.cli("status", expected=78)
        self.assertIn("CONFIG", self.error_text(result))

    def test_corrupt_kernel_output_is_not_an_empty_success(self):
        runner = self.config_dir / "clis/douyin/_engine/runner.py"
        runner.write_text('print("unexpected banner")\nprint("[]")\n', encoding="utf-8")
        result = self.cli("status", expected=1)
        self.assertIn("PROTOCOL", self.error_text(result))
        self.assertNotIn("data", json.loads(result.stdout))

    def test_dependency_diagnostics_do_not_leak_into_machine_output(self):
        runner = self.config_dir / "clis/douyin/_engine/runner.py"
        runner.write_text('import sys\nprint("Cookie: private-session", file=sys.stderr)\n'
                          'print(\'{"protocol_version":1,"ok":true,"rows":[{"safe":true}]}\')\n',
                          encoding="utf-8")
        result = self.cli("status")
        self.assertNotIn("private-session", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
