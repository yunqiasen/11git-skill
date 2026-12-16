#!/usr/bin/env python3
"""校验并事务安装抖音适配器，按显式授权准备隔离运行时。"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

MARKER = ".douyin-enhanced.json"


class RuntimeUnavailable(Exception):
    """运行时缺失或授权范围内无法准备完成。"""


def run_build(root: Path) -> None:
    subprocess.run(
        [sys.executable, "-B", str(root / "scripts" / "build.py"), "--asset-root", str(root)],
        check=True,
    )


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def path_exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def confined_path(root: Path, path: Path) -> None:
    current = root
    for part in path.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            raise SystemExit(f"路径不允许符号链接越界: {current}")


def verify_tree(source: Path, files: dict[str, str]) -> None:
    actual = set()
    for path in source.rglob("*"):
        if path.is_symlink():
            raise SystemExit(f"构建清单不允许符号链接: {path}")
        if path.is_file():
            actual.add(path.relative_to(source).as_posix())
        elif not path.is_dir():
            raise SystemExit(f"构建清单只允许普通文件: {path}")
    if actual != set(files):
        raise SystemExit("构建清单与源文件集合不一致，存在缺失或未校验文件")
    for relative, expected in files.items():
        if sha256(source / relative) != expected:
            raise SystemExit(f"构建清单哈希不一致: {relative}")


def load_manifest(source: Path, manifest_file: Path) -> tuple[dict, dict[str, str]]:
    manifest = read_json(manifest_file)
    artifact = manifest.get("artifact_sha256")
    entries = manifest.get("files")
    if not isinstance(artifact, str) or not re.fullmatch(r"[0-9a-f]{64}", artifact):
        raise SystemExit("构建清单无效；运行 scripts/build.py 后重试")
    if not isinstance(entries, dict) or not entries:
        raise SystemExit("构建清单缺少文件哈希")
    commands = manifest.get("commands")
    if (not isinstance(commands, list) or not commands
            or any(not isinstance(command, str) or not command for command in commands)
            or len(set(commands)) != len(commands)):
        raise SystemExit("构建清单缺少有效的完整命令列表")
    files = {}
    digest = hashlib.sha256()
    for relative, expected in entries.items():
        parts = relative.split("/")
        if (
            not relative.startswith("clis/douyin/")
            or any(part in {"", ".", ".."} for part in parts)
            or "\\" in relative or ":" in relative
            or any(ord(character) < 32 for character in relative)
            or relative == f"clis/douyin/{MARKER}"
        ):
            raise SystemExit(f"构建清单路径越界或不安全: {relative!r}")
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise SystemExit(f"构建清单文件哈希无效: {relative}")
        files["/".join(parts[2:])] = expected
        digest.update(f"{relative}\0{expected}\n".encode())
    if digest.hexdigest() != artifact:
        raise SystemExit("构建清单整体哈希不一致")
    verify_tree(source, files)
    return manifest, files


def verification_env(opencli_dir: Path, runtime: dict | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env["OPENCLI_CONFIG_DIR"] = str(opencli_dir)
    home = opencli_dir.parent if opencli_dir.name == ".opencli" else opencli_dir
    env.update(HOME=str(home), USERPROFILE=str(home), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
               PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    for key in ("PYTHONHOME", "PYTHONPATH", "PYTHONUSERBASE"):
        env.pop(key, None)
    for name, value in (runtime or {}).items():
        if name in {"python", "ffmpeg", "ffprobe"} and value:
            env[f"OPENCLI_DOUYIN_{name.upper()}"] = str(value)
    return env


def runtime_probe(python: str | None, runner: Path, env: dict[str, str]) -> dict:
    unavailable = {"ok": False, "python_version": None, "missing": [], "tools": {}}
    if not python:
        return {**unavailable, "missing": ["Python 3.12+"]}
    try:
        result = subprocess.run(
            [python, "-B", str(runner), "--check-runtime"], env=env,
            text=True, encoding="utf-8", capture_output=True, timeout=60,
        )
        report = json.loads(result.stdout)
        if (
            not isinstance(report, dict) or not isinstance(report.get("missing"), list)
            or not all(isinstance(item, str) for item in report["missing"])
            or not isinstance(report.get("tools"), dict)
        ):
            raise ValueError("无效探测结果")
        report["ok"] = result.returncode == 0 and report.get("ok") is True and not report["missing"]
        for tool in ("ffmpeg", "ffprobe"):
            if not isinstance(report["tools"].get(tool), str) or not report["tools"][tool]:
                report["ok"] = False
                if tool not in report["missing"]:
                    report["missing"].append(tool)
        if not report["ok"] and not report["missing"]:
            report["missing"] = ["运行时探测失败"]
        return report
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {**unavailable, "missing": ["Python 或运行时探测不可用"]}


def check_locked_requirements(path: Path) -> None:
    names = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.partition("#")[0].strip()
        if not line:
            continue
        pin, separator, marker = line.partition(";")
        if separator and marker.strip() != 'sys_platform == "win32"':
            raise SystemExit("锁定依赖仅允许显式 Windows 平台条件")
        match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)==([A-Za-z0-9][A-Za-z0-9.!+_-]*)", pin.strip())
        if not match:
            raise SystemExit("依赖清单必须全部使用 name==version 锁定版本；禁止 URL、选项和嵌套清单")
        name = re.sub(r"[-_.]+", "-", match[1]).lower()
        if name in names:
            raise SystemExit(f"锁定依赖重复: {name}")
        names.add(name)
    if not names:
        raise SystemExit("锁定依赖清单为空")


def new_backup_dir(opencli_dir: Path) -> Path:
    parent = opencli_dir / "backups" / "douyin-chat-adapter"
    confined_path(opencli_dir, parent)
    parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=parent))


@dataclass
class DirectoryChange:
    path: Path
    backup: Path | None = None
    owned: bool = False

    def rollback(self) -> None:
        if self.owned and path_exists(self.path):
            remove_path(self.path)
        if self.backup is not None and path_exists(self.backup):
            if path_exists(self.path):
                raise RuntimeError(f"回滚目标被其他操作占用；备份保留于 {self.backup}")
            self.backup.rename(self.path)
        self.owned = False


def venv_python(path: Path) -> Path:
    return path / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def install_runtime(
    source: Path, opencli_dir: Path, selected: dict, requirements_sha: str,
) -> tuple[DirectoryChange, dict]:
    change = DirectoryChange(opencli_dir / "runtimes" / "douyin" / requirements_sha)
    confined_path(opencli_dir, change.path)
    change.path.parent.mkdir(parents=True, exist_ok=True)
    creator = Path(selected["python"])
    try:
        if path_exists(change.path):
            backup = new_backup_dir(opencli_dir) / "runtime"
            change.path.rename(backup)
            change.backup = backup
            if creator.is_relative_to(change.path):
                creator = backup / creator.relative_to(change.path)
        # 在最终路径建 venv，避免移动后入口脚本的绝对 shebang 失效。
        change.path.mkdir()
        change.owned = True
        env = verification_env(opencli_dir, selected)
        env = {key: value for key, value in env.items() if not key.startswith("PIP_")}
        env["PIP_CONFIG_FILE"] = os.devnull
        temporary = change.path / ".install-tmp"
        temporary.mkdir()
        env.update(TMPDIR=str(temporary), TMP=str(temporary), TEMP=str(temporary))
        python = str(venv_python(change.path))
        commands = [
            [str(creator), "-m", "venv", str(change.path)],
            [python, "-m", "pip", "--isolated", "--require-virtualenv", "install",
             "--no-deps", "--no-build-isolation", "--no-cache-dir", "--disable-pip-version-check", "--no-input",
             "--requirement", str(source / "_engine" / "requirements.lock")],
        ]
        for command in commands:
            result = subprocess.run(command, env=env, text=True, encoding="utf-8", capture_output=True, timeout=600)
            if result.returncode:
                raise RuntimeUnavailable(f"隔离环境或锁定依赖安装失败，exit={result.returncode}；旧代码和配置未替换")
        report = runtime_probe(python, source / "_engine" / "runner.py", {**env, "OPENCLI_DOUYIN_PYTHON": python})
        if not report["ok"]:
            raise RuntimeUnavailable(f"依赖安装后运行时仍不可用: {json.dumps(report, ensure_ascii=False)}")
        remove_path(temporary)
        return change, report
    except BaseException:
        change.rollback()
        raise


def prepare_runtime(args, source: Path, opencli_dir: Path, metadata: dict) -> tuple[dict | None, DirectoryChange | None]:
    engine = source / "_engine"
    if not engine.exists():
        return None, None
    runner, lock = engine / "runner.py", engine / "requirements.lock"
    if not runner.is_file() or not lock.is_file():
        raise RuntimeUnavailable("运行时构建产物缺少 runner.py 或锁定依赖清单")
    check_locked_requirements(lock)
    requirements_sha = sha256(lock)
    previous = metadata.get("runtime", {})
    if not isinstance(previous, dict):
        previous = {}
    config_path = Path(os.environ.get("OPENCLI_DOUYIN_CONFIG", opencli_dir / "douyin.json")).expanduser()
    configured = {}
    if config_path.exists():
        try:
            configured = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise RuntimeUnavailable("目标抖音配置不是有效 JSON，未部署") from error
        if not isinstance(configured, dict):
            raise RuntimeUnavailable("目标抖音配置必须为对象，未部署")
    selected = {}
    for name in ("python", "ffmpeg", "ffprobe"):
        value = getattr(args, name) or os.environ.get(f"OPENCLI_DOUYIN_{name.upper()}")
        configured_value = configured.get(name)
        if configured_value is not None and not isinstance(configured_value, str):
            raise RuntimeUnavailable(f"目标配置中的 {name} 必须是字符串，未部署")
        if configured_value:
            configured_value = os.path.expanduser(configured_value)
            if value:
                requested = os.path.expanduser(value)
                requested = os.path.normcase(os.path.abspath(shutil.which(requested) or requested))
                effective = os.path.normcase(os.path.abspath(shutil.which(configured_value) or configured_value))
                if requested != effective:
                    raise RuntimeUnavailable(f"目标配置中的 {name} 会覆盖本次运行时选择，请先显式调整该配置；未部署")
            value = value or configured_value
        recorded = previous.get(name)
        if not value and isinstance(recorded, str) and shutil.which(os.path.expanduser(recorded)):
            value = recorded
        selected[name] = os.path.expanduser(value) if value else None
    python = shutil.which(selected["python"] or "python3")
    # 不 resolve：venv 的 Python 通常是符号链接，解析后会丢失隔离环境。
    selected["python"] = str(Path(python).absolute()) if python else None
    report = runtime_probe(selected["python"], runner, verification_env(opencli_dir, selected))
    print(f"runtime: {json.dumps(report, ensure_ascii=False)}")
    change = None
    if not report["ok"] and args.install_deps and not args.dry_run and selected["python"]:
        if configured.get("python"):
            managed = venv_python(opencli_dir / "runtimes" / "douyin" / requirements_sha)
            if Path(os.path.expanduser(configured["python"])).absolute() != managed:
                raise RuntimeUnavailable("配置 python 会覆盖新隔离环境，请先显式清除该覆盖；未安装依赖或部署")
        tools = report.get("tools", {})
        version = re.match(r"^(\d+)\.(\d+)", str(report.get("python_version", "")))
        compatible = version and tuple(map(int, version.groups())) >= (3, 12)
        if compatible and tools.get("ffmpeg") and tools.get("ffprobe"):
            try:
                change, report = install_runtime(source, opencli_dir, selected, requirements_sha)
            except (OSError, subprocess.SubprocessError) as error:
                raise RuntimeUnavailable(f"运行时准备失败: {error}") from error
            selected["python"] = str(venv_python(change.path))
            print(f"runtime: {json.dumps(report, ensure_ascii=False)}")
    if not report["ok"]:
        raise RuntimeUnavailable("运行时缺项；Python 锁定依赖须通过 --install-deps 明确授权安装，Python/系统工具请单独配置")
    return {
        "python": selected["python"], "ffmpeg": report["tools"]["ffmpeg"], "ffprobe": report["tools"]["ffprobe"],
        "requirements_sha": requirements_sha,
    }, change


def installed_state(target: Path, manifest: dict, files: dict[str, str]) -> tuple[dict, bool, list[str]]:
    if not target.is_dir() or target.is_symlink():
        return {}, False, []
    marker = target / MARKER
    metadata = read_json(marker) if marker.is_file() and not marker.is_symlink() else {}
    installed = {
        path.relative_to(target).as_posix() for path in target.rglob("*")
        if (path.is_file() or path.is_symlink() or not path.is_dir()) and path != marker
    }
    different = sorted(installed ^ set(files))
    for relative in sorted(installed & set(files)):
        path = target / relative
        if path.is_symlink() or not path.is_file() or sha256(path) != files[relative]:
            different.append(relative)
    current = metadata.get("artifact_sha256") == manifest["artifact_sha256"] and not different
    return metadata, current, different


def check_cli_version(opencli: str, minimum: str, env: dict) -> None:
    required = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", minimum)
    if not required:
        raise RuntimeUnavailable("构建清单中的 CLI 最低版本无效")
    result = subprocess.run([opencli, "--version"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=10)
    found = re.search(r"\b(\d+)\.(\d+)\.(\d+)\b", result.stdout)
    if result.returncode or not found or tuple(map(int, found.groups())) < tuple(map(int, required.groups())):
        raise RuntimeUnavailable(f"OpenCLI 不满足最低兼容版本 {minimum}；未部署，请单独确认官方 CLI 安装")


def verify_opencli(opencli: str, opencli_dir: Path, runtime: dict | None, commands: list[str]) -> None:
    result = subprocess.run(
        [opencli, "adapter", "check", "douyin"], env=verification_env(opencli_dir, runtime),
        text=True, encoding="utf-8", capture_output=True, timeout=120,
    )
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)
    output = result.stdout.strip()
    if output:
        print(output)
    try:
        envelope = json.loads(output)
    except ValueError as error:
        raise RuntimeError("OpenCLI 结构校验未返回有效的 v2 JSON 信封") from error
    data = envelope.get("data") if isinstance(envelope, dict) else None
    if (result.returncode or not isinstance(envelope, dict)
            or envelope.get("ok") is not True or not isinstance(data, dict)):
        raise RuntimeError(f"安装后校验失败，exit={result.returncode}")
    checked = data.get("commands")
    results = data.get("results")
    if (
        data.get("ok") is not True or type(data.get("errors")) is not int or data["errors"] != 0
        or type(checked) is not int or checked <= 0
        or not isinstance(results, list) or len(results) != checked
        or any(not isinstance(row, dict) or row.get("errors") != []
               or not str(row.get("label", "")).startswith("douyin/") for row in results)
    ):
        raise RuntimeError("安装后结构校验未通过或未检查到抖音命令")
    expected = {f"douyin/{command}" for command in commands}
    labels = {row["label"] for row in results}
    if labels != expected or checked != len(expected):
        raise RuntimeError("安装后注册命令与抖音构建清单不一致")
    print(f"opencli adapter check: PASS ({checked} commands)")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--opencli-dir", default=str(Path.home() / ".opencli"))
    parser.add_argument("--force", action="store_true", help="备份后替换不同版本的用户适配器")
    parser.add_argument("--build", action="store_true", help="安装前重新构建 bundle；dry-run 不构建")
    parser.add_argument("--dry-run", action="store_true", help="只读预检查，不构建、不安装依赖、不校验 CLI")
    parser.add_argument("--no-verify", action="store_true", help="仅跳过 OpenCLI 结构校验，仍检查运行时")
    parser.add_argument("--python", help="复用解释器，默认环境变量、目标配置、已有 marker 或 python3；配置冲突时停止")
    parser.add_argument("--ffmpeg", help="FFmpeg 可执行文件路径")
    parser.add_argument("--ffprobe", help="ffprobe 可执行文件路径")
    parser.add_argument("--install-deps", action="store_true", help="明确授权在目标隔离 venv 安装锁定依赖")
    args = parser.parse_args()

    root = Path(args.asset_root).expanduser().resolve()
    opencli_dir = Path(args.opencli_dir).expanduser().resolve()
    if not args.dry_run and not args.no_verify and opencli_dir.name != ".opencli":
        raise RuntimeUnavailable("当前 OpenCLI 仅从目标 HOME 的 .opencli 加载适配器；请指定以 .opencli 结尾的目标目录，不能对任意目录假报校验通过")
    source = root / "bundle" / "clis" / "douyin"
    manifest_file = root / "bundle" / "douyin-enhanced-manifest.json"
    confined_path(root, source)
    confined_path(root, manifest_file)
    bundle_missing = not source.is_dir() or not manifest_file.is_file()
    if args.dry_run and bundle_missing:
        raise RuntimeUnavailable(f"构建产物不存在: {source}；预检查不会自动构建")
    if not args.dry_run and (args.build or bundle_missing):
        run_build(root)
    if not source.is_dir() or not any(source.rglob("*.js")):
        raise SystemExit(f"构建产物不存在: {source}")
    confined_path(root, source)
    confined_path(root, manifest_file)
    manifest, files = load_manifest(source, manifest_file)
    target = opencli_dir / "clis" / "douyin"
    confined_path(opencli_dir, target.parent)
    metadata, current, different = installed_state(target, manifest, files)
    if args.dry_run:
        print(f"source: {source}\ntarget: {target}\nartifact: {manifest['artifact_sha256']}")
    elif path_exists(target) and not current and not args.force:
        detail = f"；新增、缺失或已修改文件：{', '.join(different[:5])}" if different else ""
        raise SystemExit(f"已有不同的用户抖音适配器: {target}{detail}\n追加 --force 后会先备份再替换")
    opencli = None
    minimum = manifest.get("minimum_opencli_version")
    if minimum or (not args.no_verify and not args.dry_run):
        opencli = shutil.which("opencli")
        if not opencli:
            raise RuntimeUnavailable("未找到 opencli 命令；未修改代码或运行时，请单独安装官方 CLI")
        if minimum:
            check_cli_version(opencli, minimum, verification_env(opencli_dir))
    if args.no_verify or args.dry_run:
        opencli = None

    code_change = DirectoryChange(target)
    runtime_change = None
    staging = None
    try:
        runtime, runtime_change = prepare_runtime(args, source, opencli_dir, metadata)
        if args.dry_run:
            return 0
        replace = not current or (runtime is not None and metadata.get("runtime") != runtime)
        if replace:
            target.parent.mkdir(parents=True, exist_ok=True)
            staging = Path(tempfile.mkdtemp(prefix=".douyin-install-", dir=target.parent))
            shutil.copytree(source, staging, dirs_exist_ok=True)
            verify_tree(staging, files)
            marker = {
                "adapter": manifest.get("adapter"), "upstream_version": manifest.get("upstream_version"),
                "artifact_sha256": manifest["artifact_sha256"], "installed_at": datetime.now().isoformat(),
            }
            if runtime is not None:
                marker["runtime"] = runtime
            (staging / MARKER).write_text(json.dumps(marker, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            for path in staging.rglob("*.js"):
                path.chmod(0o644)
            if path_exists(target):
                backup = new_backup_dir(opencli_dir) / "douyin"
                target.rename(backup)
                code_change.backup = backup
                print(f"backup: {backup}")
            staging.rename(target)
            code_change.owned = True
            staging = None
            print(f"installed: {target}")
        else:
            print(f"already installed: {target}")
        if opencli:
            verify_opencli(opencli, opencli_dir, runtime, manifest["commands"])
        print("ready: opencli douyin --help")
        if runtime is not None:
            print("内容认证与群聊连接未验证；依赖健康不代表账号业务可用")
        return 0
    except BaseException as error:
        errors = []
        for change in (code_change, runtime_change):
            if change is not None:
                try:
                    change.rollback()
                except Exception as restore_error:
                    errors.append(str(restore_error))
        if errors:
            raise RuntimeError(f"安装失败且回滚未完成: {'; '.join(errors)}") from error
        raise
    finally:
        if staging is not None:
            remove_path(staging)


if __name__ == "__main__":
    try:
        exit_code = main()
    except RuntimeUnavailable as error:
        print(str(error), file=sys.stderr)
        exit_code = 78
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        exit_code = 1
    raise SystemExit(exit_code)
