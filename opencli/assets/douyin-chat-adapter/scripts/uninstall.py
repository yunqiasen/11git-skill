#!/usr/bin/env python3
"""备份后移除增强适配器，或事务恢复最近备份。"""
from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from install import DirectoryChange, confined_path, new_backup_dir, path_exists, remove_path, sha256, verify_tree


def latest_backup(opencli_dir: Path) -> Path | None:
    root = opencli_dir / "backups" / "douyin-chat-adapter"
    confined_path(opencli_dir, root)
    candidates = [path / "douyin" for path in root.iterdir()
                  if path.is_dir() and not path.is_symlink() and (path / "douyin").is_dir()] if root.is_dir() else []
    return max(candidates, key=lambda path: (path.parent.stat().st_mtime_ns, path.parent.name), default=None)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opencli-dir", default=str(Path.home() / ".opencli"))
    parser.add_argument("--restore-latest", action="store_true", help="恢复安装前的最近备份")
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    opencli_dir = Path(args.opencli_dir).expanduser().resolve()
    target = opencli_dir / "clis" / "douyin"
    confined_path(opencli_dir, target)
    backup = latest_backup(opencli_dir) if args.restore_latest else None
    if args.restore_latest and backup is None:
        raise SystemExit("没有可恢复的抖音适配器备份")
    if not path_exists(target) and backup is None:
        print(f"not installed: {target}")
        return 0
    if not args.yes:
        action = f"恢复 {backup}" if backup else f"备份后移除 {target}"
        raise SystemExit(f"将{action}；追加 --yes 执行")
    change = DirectoryChange(target)
    staging = None
    try:
        if backup:
            confined_path(opencli_dir, backup)
            files = {}
            for path in backup.rglob("*"):
                if path.is_symlink():
                    raise SystemExit("恢复备份不允许符号链接")
                if path.is_file():
                    files[path.relative_to(backup).as_posix()] = sha256(path)
            verify_tree(backup, files)
            target.parent.mkdir(parents=True, exist_ok=True)
            staging = Path(tempfile.mkdtemp(prefix=".douyin-restore-", dir=target.parent))
            shutil.copytree(backup, staging, dirs_exist_ok=True)
            verify_tree(staging, files)
        if path_exists(target):
            saved = new_backup_dir(opencli_dir) / "douyin"
            target.rename(saved)
            change.backup = saved
            print(f"backup: {saved}")
        if staging is not None:
            staging.rename(target)
            change.owned = True
            staging = None
            print(f"restored: {backup} -> {target}")
        else:
            print(f"removed: {target}")
            print("OpenCLI 将重新使用 npm 包内置的 douyin 适配器")
        return 0
    except BaseException:
        change.rollback()
        raise
    finally:
        if staging is not None:
            remove_path(staging)


if __name__ == "__main__":
    raise SystemExit(main())
