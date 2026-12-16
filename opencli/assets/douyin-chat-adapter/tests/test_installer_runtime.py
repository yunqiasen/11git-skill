#!/usr/bin/env python3
"""统一安装器的隔离 CLI 回归；不访问账号、网络或真实用户目录。"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "scripts" / "install.py"
PROBE_SCRIPT = '''import json
import os
from pathlib import Path
import sys

state = json.loads(Path(os.environ["INSTALLER_TEST_PROBE"]).read_text(encoding="utf-8"))
python = Path(os.environ.get("INSTALLER_TEST_PYTHON", sys.executable))
missing = state.get("missing", [])
if (python.parent.parent / "deps-ready").is_file():
    missing = state.get("after_install_missing", [])
tools = {name: os.environ.get("OPENCLI_DOUYIN_" + name.upper(), "/isolated/" + name)
         for name in ("ffmpeg", "ffprobe")}
for name, expected in state.get("expected_env", {}).items():
    if os.environ.get(name) != expected:
        missing = [*missing, "env:" + name]
report = {"ok": not missing, "python_version": "3.12.8", "missing": missing, "tools": tools}
print(json.dumps(report))
sys.exit(0 if report["ok"] else 78)
'''
FAKE_PYTHON_SCRIPT = '''import json
import os
from pathlib import Path
import subprocess
import sys

current = Path(__file__).absolute()
state = json.loads(Path(os.environ["INSTALLER_TEST_PROBE"]).read_text(encoding="utf-8"))
args = sys.argv[1:]
while args and args[0] in ("-B", "-I"):
    args.pop(0)
if args[:2] in (["-m", "venv"], ["-m", "pip"]):
    event = {"action": args[1], "python": str(current), "args": args}
    with Path(os.environ["INSTALLER_TEST_EVENTS"]).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event) + "\\n")
    if args[1] == "venv":
        target = Path(args[-1])
        binary = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        binary.parent.mkdir(parents=True, exist_ok=True)
        binary.write_bytes(current.read_bytes())
        binary.chmod(0o755)
        (target / "pyvenv.cfg").write_text("include-system-site-packages = false\\n", encoding="utf-8")
        sys.exit(state.get("venv_exit", 0))
    (current.parent.parent / "pip-partial").write_text("仅测试环境", encoding="utf-8")
    if state.get("pip_exit", 0):
        sys.exit(state["pip_exit"])
    (current.parent.parent / "deps-ready").write_text("锁定依赖已就绪", encoding="utf-8")
    sys.exit(0)
env = {**os.environ, "INSTALLER_TEST_PYTHON": str(current)}
sys.exit(subprocess.call([REAL_PYTHON, *args], env=env))
'''


class InstallerRuntimeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix=".installer-runtime-", dir=ROOT / "tests")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.asset = self.work / "移动 宿主" / "适配器"
        self.asset.mkdir(parents=True)
        self.home = self.work / "用户 home"
        self.home.mkdir()
        self.config = self.home / ".opencli"
        self.target = self.config / "clis" / "douyin"
        self.cwd = self.work / "无关 cwd"
        self.cwd.mkdir()
        self.env = {
            key: value for key, value in os.environ.items()
            if not key.startswith("OPENCLI_DOUYIN_") and key not in {"PYTHONPATH", "PYTHONHOME"}
        }
        self.env.update(
            HOME=str(self.home), USERPROFILE=str(self.home),
            OPENCLI_CONFIG_DIR=str(self.config), PYTHONDONTWRITEBYTECODE="1",
        )
        self.probe = self.work / "probe-control.json"
        self.env["INSTALLER_TEST_PROBE"] = str(self.probe)
        self.probe.write_text("{}", encoding="utf-8")

    def bundle(self, runtime=True):
        source = self.asset / "bundle" / "clis" / "douyin"
        source.mkdir(parents=True, exist_ok=True)
        (source / "test.js").write_text("export const fixture = true;\n", encoding="utf-8")
        if runtime:
            engine = source / "_engine"
            engine.mkdir()
            (engine / "runner.py").write_text(PROBE_SCRIPT, encoding="utf-8")
            (engine / "requirements.lock").write_text("fixture-dependency==1.2.3\n", encoding="utf-8")
        self.write_manifest()
        return source

    def write_manifest(self, files=None):
        bundle = self.asset / "bundle"
        if files is None:
            files = {
                path.relative_to(bundle).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in sorted((bundle / "clis").rglob("*")) if path.is_file()
            }
        digest = hashlib.sha256()
        for relative, file_hash in files.items():
            digest.update(f"{relative}\0{file_hash}\n".encode())
        manifest = {
            "adapter": "douyin-chat-enhanced", "upstream_version": "test",
            "artifact_sha256": digest.hexdigest(), "files": files, "file_count": len(files),
            "commands": ["test"],
        }
        (bundle / "douyin-enhanced-manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8",
        )
        return manifest

    def set_probe(self, **state):
        self.probe.write_text(json.dumps(state), encoding="utf-8")

    def install(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(INSTALLER), "--asset-root", str(self.asset),
             "--opencli-dir", str(self.config), *args],
            cwd=self.cwd, env=self.env, capture_output=True, text=True, timeout=30,
        )

    def snapshot(self, root):
        return {
            path.relative_to(root).as_posix(): (
                "link", os.readlink(path)
            ) if path.is_symlink() else (
                "file", path.read_bytes()
            ) if path.is_file() else ("dir",)
            for path in root.rglob("*")
        }

    def test_stale_config_interpreter_is_rejected_before_deployment(self):
        self.bundle()
        self.config.mkdir(parents=True)
        config_file = self.config / "douyin.json"
        config_file.write_text(json.dumps({"python": str(self.work / "old python")}), encoding="utf-8")
        before = self.snapshot(self.work)
        result = self.install("--python", sys.executable, "--no-verify")
        self.assertEqual(result.returncode, 78, result.stdout + result.stderr)
        self.assertIn("python", result.stderr)
        self.assertNotIn("ready:", result.stdout)
        self.assertEqual(self.snapshot(self.work), before)

    def test_runtime_probe_honors_configured_interpreter(self):
        self.bundle()
        python = self.fake_python()
        self.config.mkdir(parents=True)
        (self.config / "douyin.json").write_text(json.dumps({"python": str(python)}), encoding="utf-8")
        self.set_probe(expected_env={"OPENCLI_DOUYIN_PYTHON": str(python)})
        result = self.install("--no-verify")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        marker = json.loads((self.target / ".douyin-enhanced.json").read_text(encoding="utf-8"))
        self.assertEqual(marker["runtime"]["python"], str(python))

    def test_pinned_windows_dependency_is_accepted(self):
        source = self.bundle()
        lock = source / "_engine/requirements.lock"
        lock.write_text('fixture-dependency==1.2.3\ntzdata==2026.5; sys_platform == "win32"\n', encoding="utf-8")
        self.write_manifest()
        result = self.install("--no-verify")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.target / "_engine/requirements.lock").read_bytes(), lock.read_bytes())

    def test_config_interpreter_cannot_mask_new_isolated_runtime(self):
        self.bundle()
        python = self.fake_python()
        self.config.mkdir(parents=True)
        (self.config / "douyin.json").write_text(json.dumps({"python": str(python)}), encoding="utf-8")
        self.set_probe(missing=["fixture-dependency==1.2.3"])
        before = self.snapshot(self.work)
        result = self.install("--install-deps", "--no-verify")
        self.assertEqual(result.returncode, 78, result.stdout + result.stderr)
        self.assertEqual(self.snapshot(self.work), before)
        self.assertFalse(self.events.exists())

    def test_missing_runtime_without_authorization_does_not_deploy(self):
        self.bundle()
        self.set_probe(missing=["fixture-dependency==1.2.3", "ffmpeg"])
        before = self.snapshot(self.work)
        result = self.install("--no-verify")
        self.assertEqual(result.returncode, 78, result.stdout + result.stderr)
        self.assertIn("fixture-dependency==1.2.3", result.stdout + result.stderr)
        self.assertIn("ffmpeg", result.stdout + result.stderr)
        self.assertIn("--install-deps", result.stdout + result.stderr)
        self.assertNotIn("ready:", result.stdout)
        self.assertEqual(self.snapshot(self.work), before)

    def test_runtime_options_persist_and_identical_code_is_rechecked(self):
        source = self.bundle()
        venv = self.work / "现成 venv"
        created = subprocess.run(
            [sys.executable, "-B", "-m", "venv", "--without-pip", str(venv)],
            env=self.env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(created.returncode, 0, created.stdout + created.stderr)
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        ffmpeg = self.work / "ffmpeg ; 安全路径"
        ffprobe = self.work / "ffprobe 中文"
        for tool in (ffmpeg, ffprobe):
            tool.write_text("测试工具", encoding="utf-8")
            tool.chmod(0o755)
        self.set_probe(expected_env={
            "OPENCLI_DOUYIN_PYTHON": str(python),
            "OPENCLI_DOUYIN_FFMPEG": str(ffmpeg),
            "OPENCLI_DOUYIN_FFPROBE": str(ffprobe),
            "OPENCLI_CONFIG_DIR": str(self.config),
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        result = self.install(
            "--python", str(python), "--ffmpeg", str(ffmpeg),
            "--ffprobe", str(ffprobe), "--no-verify",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        marker_path = self.target / ".douyin-enhanced.json"
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
        self.assertEqual(marker["runtime"], {
            "python": str(python), "ffmpeg": str(ffmpeg), "ffprobe": str(ffprobe),
            "requirements_sha": hashlib.sha256((source / "_engine/requirements.lock").read_bytes()).hexdigest(),
        })
        self.assertFalse((self.target / "runtime.json").exists())
        before = self.snapshot(self.work)
        repeated = self.install("--no-verify")
        self.assertEqual(repeated.returncode, 0, repeated.stdout + repeated.stderr)
        self.assertIn("already installed", repeated.stdout)
        self.assertEqual(self.snapshot(self.work), before)
        self.set_probe(missing=["fixture-dependency==1.2.3"])
        before = self.snapshot(self.work)
        broken = self.install("--no-verify")
        self.assertEqual(broken.returncode, 78, broken.stdout + broken.stderr)
        self.assertNotIn("ready:", broken.stdout)
        self.assertEqual(self.snapshot(self.work), before)

    def test_manifest_paths_cannot_escape_douyin_or_override_marker(self):
        self.bundle(runtime=False)
        valid = self.write_manifest()["files"]
        invalid_paths = [
            "../outside.js", "/absolute.js", "clis/qq/keep.txt", "test.js",
            "clis/douyin/../qq/keep.txt", "clis/douyin/../../outside.js",
            "clis/douyin/./test.js", "clis/douyin//test.js", "clis/douyin/.douyin-enhanced.json",
            "clis\\douyin\\test.js", "C:/clis/douyin/test.js", "clis/douyin/test.js:stream",
        ]
        for relative in invalid_paths:
            with self.subTest(relative=relative):
                self.write_manifest({**valid, relative: "0" * 64})
                before = self.snapshot(self.work)
                result = self.install("--no-verify")
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("清单", result.stdout + result.stderr)
                self.assertEqual(self.snapshot(self.work), before)

    def test_source_hash_is_verified_before_executing_runner(self):
        source = self.bundle()
        sentinel = self.work / "unverified-runner-executed"
        (source / "_engine/runner.py").write_text(
            f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('禁止执行')\n" + PROBE_SCRIPT,
            encoding="utf-8",
        )
        before = self.snapshot(self.work)
        result = self.install("--no-verify")
        self.assertFalse(sentinel.exists(), result.stdout + result.stderr)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("哈希", result.stdout + result.stderr)
        self.assertEqual(self.snapshot(self.work), before)

    def test_unlisted_source_file_is_not_installed(self):
        source = self.bundle(runtime=False)
        (source / "unlisted.js").write_text("未经校验", encoding="utf-8")
        before = self.snapshot(self.work)
        result = self.install("--no-verify")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.snapshot(self.work), before)

    def test_source_symlink_is_rejected_even_with_matching_hash(self):
        source = self.bundle(runtime=False)
        external = self.work / "outside.js"
        external.write_text("不可通过符号链接分发", encoding="utf-8")
        (source / "test.js").unlink()
        (source / "test.js").symlink_to(external)
        self.write_manifest()
        before = self.snapshot(self.work)
        result = self.install("--no-verify")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("符号链接", result.stdout + result.stderr)
        self.assertEqual(self.snapshot(self.work), before)

    def fake_python(self):
        if os.name == "nt":
            self.skipTest("模拟可执行解释器使用 POSIX shebang；真实 venv 用例仍跨平台运行")
        python = self.work / "fake python;中文"
        python.write_text(
            f"#!{sys.executable}\n" + FAKE_PYTHON_SCRIPT.replace("REAL_PYTHON", repr(sys.executable)),
            encoding="utf-8",
        )
        python.chmod(0o755)
        self.events = self.work / "python-events.jsonl"
        self.env["INSTALLER_TEST_EVENTS"] = str(self.events)
        return python

    def test_authorized_install_uses_hash_scoped_venv_and_locked_pip(self):
        source = self.bundle()
        python = self.fake_python()
        self.set_probe(missing=["fixture-dependency==1.2.3"])
        result = self.install("--python", str(python), "--install-deps", "--no-verify")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lock = source / "_engine/requirements.lock"
        requirements_sha = hashlib.sha256(lock.read_bytes()).hexdigest()
        managed = self.config / "runtimes" / "douyin" / requirements_sha
        marker = json.loads((self.target / ".douyin-enhanced.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(marker["runtime"]["python"]), managed / "bin/python")
        self.assertEqual(marker["runtime"]["requirements_sha"], requirements_sha)
        self.assertTrue((managed / "deps-ready").exists())
        events = [json.loads(line) for line in self.events.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([event["action"] for event in events], ["venv", "pip"])
        pip_args = events[1]["args"]
        self.assertIn("--no-deps", pip_args)
        self.assertIn("--no-build-isolation", pip_args)
        self.assertIn("--isolated", pip_args)
        self.assertIn(str(lock), pip_args)
        self.assertNotIn("--user", pip_args)
        before = self.snapshot(self.work)
        repeated = self.install("--install-deps", "--no-verify")
        self.assertEqual(repeated.returncode, 0, repeated.stdout + repeated.stderr)
        self.assertIn("already installed", repeated.stdout)
        self.assertEqual(self.snapshot(self.work), before)

    def test_failed_pip_preserves_old_code_marker_data_and_other_site(self):
        self.bundle(runtime=False)
        initial = self.install("--no-verify")
        self.assertEqual(initial.returncode, 0, initial.stdout + initial.stderr)
        old = self.snapshot(self.target)
        data = self.config / "data/douyin/history.json"
        other = self.config / "clis/qq/keep.txt"
        for path in (data, other):
            path.parent.mkdir(parents=True)
            path.write_text("保持原样", encoding="utf-8")
        source = self.bundle()
        python = self.fake_python()
        self.set_probe(missing=["fixture-dependency==1.2.3"], pip_exit=1)
        result = self.install("--python", str(python), "--install-deps", "--force", "--no-verify")
        self.assertEqual(result.returncode, 78, result.stdout + result.stderr)
        self.assertNotIn("ready:", result.stdout)
        self.assertEqual(self.snapshot(self.target), old)
        self.assertEqual(data.read_text(encoding="utf-8"), "保持原样")
        self.assertEqual(other.read_text(encoding="utf-8"), "保持原样")
        requirements_sha = hashlib.sha256((source / "_engine/requirements.lock").read_bytes()).hexdigest()
        self.assertFalse((self.config / "runtimes/douyin" / requirements_sha).exists())

    def test_dry_run_with_install_deps_checks_but_never_installs_or_builds(self):
        self.bundle()
        python = self.fake_python()
        self.set_probe(missing=["fixture-dependency==1.2.3"])
        before = self.snapshot(self.work)
        result = self.install("--python", str(python), "--dry-run", "--build", "--install-deps")
        self.assertEqual(result.returncode, 78, result.stdout + result.stderr)
        self.assertEqual(self.snapshot(self.work), before)
        self.assertFalse(self.events.exists())

    def test_unpinned_lock_is_rejected_before_creating_environment(self):
        source = self.bundle()
        python = self.fake_python()
        self.set_probe(missing=["fixture-dependency==1.2.3"])
        (source / "_engine/requirements.lock").write_text(
            "fixture-dependency>=1\n--extra-index-url https://untrusted.invalid\n", encoding="utf-8",
        )
        self.write_manifest()
        before = self.snapshot(self.work)
        result = self.install("--python", str(python), "--install-deps", "--no-verify")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("锁定", result.stdout + result.stderr)
        self.assertEqual(self.snapshot(self.work), before)
        self.assertFalse(self.events.exists())

    def fake_opencli(self):
        if os.name == "nt":
            self.skipTest("模拟 OpenCLI 使用 POSIX shebang")
        binary = self.work / "cli bin" / "opencli"
        binary.parent.mkdir(exist_ok=True)
        binary.write_text(f"#!{sys.executable}\n" + '''import json
import os
from pathlib import Path
import sys

state = json.loads(Path(os.environ["INSTALLER_TEST_PROBE"]).read_text(encoding="utf-8"))
if sys.argv[1:] == ["--version"]:
    print(state.get("cli_version", "2.0.2"))
    sys.exit(0)
if sys.argv[1:] != ["adapter", "check", "douyin"]:
    sys.exit(2)
if state.get("write_validation_data"):
    data = Path(os.environ["OPENCLI_CONFIG_DIR"]) / "data/douyin/during-validation.txt"
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_text("校验期间新增的数据也须保留", encoding="utf-8")
report = {"ok": True, "data": {"ok": True, "commands": 1, "errors": 0, "warnings": 0,
          "results": [{"label": "douyin/test", "errors": [], "warnings": []}]}}
print(state.get("check_output", json.dumps(report)))
sys.exit(state.get("check_exit", 0))
''', encoding="utf-8")
        binary.chmod(0o755)
        self.env["PATH"] = str(binary.parent) + os.pathsep + self.env.get("PATH", "")
        return binary

    def test_v2_check_success_is_required_for_ready(self):
        self.bundle(runtime=False)
        self.fake_opencli()
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("opencli adapter check: PASS", result.stdout)
        self.assertIn("ready:", result.stdout)

    def test_v2_invalid_or_empty_check_result_cannot_claim_success(self):
        self.bundle(runtime=False)
        self.fake_opencli()
        invalid = [
            "PASS douyin fixture", "[]", "{}",
            json.dumps({"ok": False, "error": {"code": "CHECK_FAILED"}}),
            json.dumps({"ok": True, "data": {"ok": False, "commands": 1, "errors": 1}}),
            json.dumps({"ok": True, "data": {"ok": True, "commands": 1, "errors": 1}}),
            json.dumps({"ok": True, "data": {"ok": True, "commands": 0, "errors": 0, "results": []}}),
            json.dumps({"ok": True, "data": {"ok": True, "commands": 1, "errors": 0,
                        "results": [{"label": "douyin/profile", "errors": [], "warnings": []}]}}),
        ]
        for output in invalid:
            with self.subTest(output=output):
                self.set_probe(check_output=output)
                result = self.install()
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertNotIn("ready:", result.stdout)
                self.assertFalse(self.target.exists())

    def test_v2_check_failure_with_exit_zero_rolls_back_code_and_new_environment(self):
        source = self.bundle(runtime=False)
        initial = self.install("--no-verify")
        self.assertEqual(initial.returncode, 0, initial.stdout + initial.stderr)
        old = self.snapshot(self.target)
        source = self.bundle()
        python = self.fake_python()
        self.fake_opencli()
        self.set_probe(
            missing=["fixture-dependency==1.2.3"],
            check_output=json.dumps({"ok": True, "data": {"ok": False, "commands": 1, "errors": 1,
                         "results": [{"label": "douyin/test", "errors": ["broken definition"], "warnings": []}]}}),
            write_validation_data=True,
        )
        result = self.install("--python", str(python), "--install-deps", "--force")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("ready:", result.stdout)
        self.assertEqual(self.snapshot(self.target), old)
        data = self.config / "data/douyin/during-validation.txt"
        self.assertEqual(data.read_text(encoding="utf-8"), "校验期间新增的数据也须保留")
        requirements_sha = hashlib.sha256((source / "_engine/requirements.lock").read_bytes()).hexdigest()
        self.assertFalse((self.config / "runtimes/douyin" / requirements_sha).exists())

    def test_validation_failure_restores_preexisting_managed_environment(self):
        self.bundle()
        python = self.fake_python()
        self.set_probe(missing=["fixture-dependency==1.2.3"])
        initial = self.install("--python", str(python), "--install-deps", "--no-verify")
        self.assertEqual(initial.returncode, 0, initial.stdout + initial.stderr)
        marker = json.loads((self.target / ".douyin-enhanced.json").read_text(encoding="utf-8"))
        managed = Path(marker["runtime"]["python"]).parent.parent
        (managed / "deps-ready").unlink()
        (managed / "keep-old-env").write_text("原环境", encoding="utf-8")
        old_env = self.snapshot(managed)
        old_code = self.snapshot(self.target)
        self.fake_opencli()
        self.set_probe(missing=["fixture-dependency==1.2.3"], check_exit=1)
        result = self.install("--install-deps")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.snapshot(self.target), old_code)
        self.assertEqual(self.snapshot(managed), old_env)

    def test_nonstandard_runtime_directory_cannot_claim_cli_validation(self):
        self.bundle(runtime=False)
        self.fake_opencli()
        self.config = self.home / "custom-runtime"
        result = self.install()
        self.assertEqual(result.returncode, 78, result.stdout + result.stderr)
        self.assertFalse((self.config/"clis/douyin").exists())
        self.assertIn(".opencli", result.stderr)

    def test_unsupported_opencli_version_is_rejected_before_deployment(self):
        self.bundle()
        self.fake_opencli()
        self.set_probe(cli_version="1.8.7")
        path = self.asset / "bundle/douyin-enhanced-manifest.json"
        manifest = json.loads(path.read_text())
        manifest["minimum_opencli_version"] = "2.0.0"
        path.write_text(json.dumps(manifest))
        result = self.install("--no-verify")
        self.assertEqual(result.returncode, 78, result.stdout + result.stderr)
        self.assertFalse(self.target.exists())

    def test_missing_opencli_does_not_leave_fresh_install(self):
        self.bundle(runtime=False)
        self.env["PATH"] = ""
        result = self.install()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.target.exists(), result.stdout + result.stderr)

    def test_unknown_pid_staging_is_never_deleted(self):
        self.bundle(runtime=False)
        launcher = '''import os
from pathlib import Path
import runpy
import sys

staging = Path(os.environ["OPENCLI_CONFIG_DIR"]) / "clis" / (".douyin-install-" + str(os.getpid()))
staging.mkdir(parents=True)
(staging / "keep-unknown.txt").write_text("不是本次安装拥有的文件", encoding="utf-8")
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''
        result = subprocess.run(
            [sys.executable, "-B", "-c", launcher, str(INSTALLER), "--asset-root", str(self.asset),
             "--opencli-dir", str(self.config), "--no-verify"],
            env=self.env, cwd=self.cwd, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        kept = list((self.config / "clis").glob(".douyin-install-*/keep-unknown.txt"))
        self.assertEqual(len(kept), 1, result.stdout + result.stderr)
        self.assertEqual(kept[0].read_text(encoding="utf-8"), "不是本次安装拥有的文件")

    def test_environment_override_updates_marker_for_identical_code(self):
        self.bundle()
        initial = self.install("--no-verify")
        self.assertEqual(initial.returncode, 0, initial.stdout + initial.stderr)
        old = (self.target / ".douyin-enhanced.json").read_bytes()
        python = self.fake_python()
        self.env["OPENCLI_DOUYIN_PYTHON"] = str(python)
        self.env["OPENCLI_DOUYIN_FFMPEG"] = "/new/ffmpeg"
        self.env["OPENCLI_DOUYIN_FFPROBE"] = "/new/ffprobe"
        result = self.install("--no-verify")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        marker = json.loads((self.target / ".douyin-enhanced.json").read_text(encoding="utf-8"))
        self.assertEqual(marker["runtime"]["python"], str(python))
        self.assertEqual(marker["runtime"]["ffmpeg"], "/new/ffmpeg")
        self.assertEqual(marker["runtime"]["ffprobe"], "/new/ffprobe")
        self.assertIn(old, [path.read_bytes() for path in (self.config / "backups").rglob(".douyin-enhanced.json")])

    def test_existing_code_conflict_does_not_start_dependency_install(self):
        self.bundle(runtime=False)
        initial = self.install("--no-verify")
        self.assertEqual(initial.returncode, 0, initial.stdout + initial.stderr)
        old = self.snapshot(self.target)
        self.bundle()
        python = self.fake_python()
        self.set_probe(missing=["fixture-dependency==1.2.3"])
        result = self.install("--python", str(python), "--install-deps", "--no-verify")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("--force", result.stdout + result.stderr)
        self.assertFalse(self.events.exists())
        self.assertEqual(self.snapshot(self.target), old)

    def test_symlinked_target_parent_cannot_write_outside_opencli_dir(self):
        self.bundle(runtime=False)
        outside = self.work / "其他目录"
        outside.mkdir()
        (outside / "keep.txt").write_text("原目录", encoding="utf-8")
        self.config.mkdir()
        (self.config / "clis").symlink_to(outside, target_is_directory=True)
        before = self.snapshot(outside)
        result = self.install("--no-verify", "--force")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.snapshot(outside), before)

    def test_dry_run_with_build_and_missing_bundle_is_read_only(self):
        sentinel = self.work / "build-was-run"
        builder = self.asset / "scripts" / "build.py"
        builder.parent.mkdir()
        builder.write_text(
            f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('不应构建')\n",
            encoding="utf-8",
        )
        before = self.snapshot(self.work)
        result = self.install("--dry-run", "--build")
        self.assertFalse(sentinel.exists(), result.stdout + result.stderr)
        self.assertEqual(result.returncode, 78, result.stdout + result.stderr)
        self.assertIn("构建产物", result.stdout + result.stderr)
        self.assertEqual(self.snapshot(self.work), before)
        self.assertFalse(self.config.exists())


if __name__ == "__main__":
    unittest.main()
