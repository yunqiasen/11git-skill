#!/usr/bin/env python3
"""Install the portable OpenCLI QQ/NapCat adapter."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path


ADAPTER_FILES = {
    "_messages.js",
    "_napcat.js",
    "config.js",
    "friends.js",
    "group-members.js",
    "group-remark.js",
    "groups.js",
    "history.js",
    "images.js",
    "me.js",
    "recall.js",
    "search.js",
    "send-group.js",
    "send-msg.js",
    "status.js",
    "watch.js",
}


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def verification_env(opencli_dir: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["OPENCLI_CONFIG_DIR"] = str(opencli_dir)
    # CLI 按 HOME 下的 .opencli 发现适配器，隔离校验必须保持相同布局。
    if opencli_dir.name == ".opencli":
        env["HOME"] = str(opencli_dir.parent)
        env["USERPROFILE"] = str(opencli_dir.parent)
    return env


def path_exists(path: Path) -> bool:
    """Treat broken symlinks as existing paths so --force can replace them."""
    return path.exists() or path.is_symlink()


def remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def restore_install(target: Path, backup: Path | None) -> None:
    """Remove the new target and put the previous target back when possible."""
    if path_exists(target):
        remove_path(target)
    if backup is not None and path_exists(backup):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(backup), str(target))


def verify_opencli(opencli: str, opencli_dir: Path) -> None:
    result = subprocess.run(
        [opencli, "adapter", "check", "qq"], env=verification_env(opencli_dir),
        text=True, encoding="utf-8", capture_output=True, timeout=120,
    )
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)
    try:
        envelope = json.loads(result.stdout)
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
               or not str(row.get("label", "")).startswith("qq/") for row in results)
    ):
        raise RuntimeError("安装后结构校验未通过或未检查到 QQ 命令")
    expected = {f"qq/{Path(name).stem}" for name in ADAPTER_FILES if not name.startswith("_")}
    labels = {row["label"] for row in results}
    if labels != expected or checked != len(expected):
        raise RuntimeError("安装后注册命令与完整 QQ 适配器不一致")
    print(f"opencli adapter check: PASS ({checked} commands)")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-root", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--opencli-dir", default=str(Path.home() / ".opencli"))
    parser.add_argument("--force", action="store_true", help="备份后替换已有 QQ 适配器")
    parser.add_argument("--dry-run", action="store_true", help="只显示目标，不写入")
    parser.add_argument("--no-verify", action="store_true", help="跳过安装后的 OpenCLI 校验")
    args = parser.parse_args()

    root = Path(args.asset_root).expanduser().resolve()
    opencli_dir = Path(args.opencli_dir).expanduser().resolve()
    source_files = sorted(root / name for name in ADAPTER_FILES)
    missing = [str(path.name) for path in source_files if not path.is_file()]
    if missing:
        raise SystemExit(f"QQ 适配器文件缺失: {', '.join(missing)}")

    target_root = opencli_dir / "clis"
    target = target_root / "qq"
    backup_root = opencli_dir / "backups" / "qq-napcat-adapter"
    target_exists = path_exists(target)

    if args.dry_run:
        print(f"source: {root}")
        print(f"target: {target}")
        print(f"files: {len(source_files)}")
        print(f"existing_target: {'yes' if target_exists else 'no'}")
        return 0

    if target_exists and not args.force:
        raise SystemExit(f"已有 QQ 适配器: {target}\n追加 --force 后会先备份再替换")

    opencli = None
    if not args.no_verify:
        if opencli_dir.name != ".opencli":
            raise SystemExit("真实校验需要使用目标 HOME 下的 .opencli，不能对任意目录假报已集成")
        opencli = shutil.which("opencli")
        if not opencli:
            raise SystemExit("未找到 opencli，未安装 QQ 适配器")
        version = subprocess.run([opencli, "--version"], env=verification_env(opencli_dir),
                                 text=True, encoding="utf-8", capture_output=True, timeout=10)
        match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:\+[A-Za-z0-9.-]+)?", version.stdout.strip())
        if version.returncode or not match or tuple(map(int, match.groups())) < (2, 0, 0):
            raise SystemExit("QQ 安装校验要求 OpenCLI 2.0.0+，未替换已有适配器")

    target_root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".qq-install-", dir=target_root))
    staging_owned = True
    backup: Path | None = None
    try:
        for source in source_files:
            shutil.copy2(source, staging / source.name)
        for path in staging.glob("*.js"):
            path.chmod(0o644)

        if target_exists:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            candidate = backup_root / stamp / "qq"
            candidate.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(target), str(candidate))
            backup = candidate
            print(f"backup: {backup}")
        staging.rename(target)
        staging_owned = False
        if opencli:
            verify_opencli(opencli, opencli_dir)

        example = opencli_dir / "qq-napcat.json.example"
        if not (opencli_dir / "qq-napcat.json").exists() and not example.exists():
            opencli_dir.mkdir(parents=True, exist_ok=True)
            example.write_text(
                json.dumps(
                    {
                        "base": "http://127.0.0.1:5700",
                        "token": "",
                        "timezone": "auto",
                        "timeoutMs": 15000,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
    except Exception:
        if staging_owned and path_exists(staging):
            remove_path(staging)
        try:
            if not staging_owned or backup is not None:
                restore_install(target, backup)
        except Exception as restore_error:
            raise RuntimeError(f"安装失败且回滚失败: {restore_error}") from restore_error
        raise

    print(f"installed: {target} ({len(source_files)} files)")
    if args.no_verify:
        print("skip-verify: 已按要求跳过 OpenCLI 结构校验")
    print("ready: opencli qq --help")
    return 0


if __name__ == "__main__":
    try:
        exit_code = main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        exit_code = 1
    raise SystemExit(exit_code)
