#!/usr/bin/env python3
"""Refresh the bundled Douyin adapter snapshot from an installed OpenCLI package."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def run_text(*args: str) -> str:
    return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL).strip()


def find_package_root(explicit: str | None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    if os.environ.get("OPENCLI_PACKAGE_ROOT"):
        candidates.append(Path(os.environ["OPENCLI_PACKAGE_ROOT"]).expanduser())
    try:
        candidates.append(Path(run_text("npm", "root", "-g")) / "@jackwener" / "opencli")
    except (OSError, subprocess.CalledProcessError):
        pass
    for candidate in candidates:
        if (candidate / "clis" / "douyin").is_dir():
            return candidate.resolve()
    raise SystemExit("找不到 @jackwener/opencli；请安装 OpenCLI，或传 --package-root")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_js_tree(source: Path, target: Path) -> list[str]:
    copied: list[str] = []
    for path in sorted(source.rglob("*.js")):
        if path.name.endswith(".test.js"):
            continue
        relative = path.relative_to(source)
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        copied.append(relative.as_posix())
    return copied


def path_exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", help="@jackwener/opencli package root")
    parser.add_argument("--asset-root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args()

    package_root = find_package_root(args.package_root)
    asset_root = Path(args.asset_root).resolve()
    asset_root.mkdir(parents=True, exist_ok=True)
    # Build and hash a complete replacement before touching the existing
    # snapshot. A failed download or changed npm layout must not leave a
    # half-populated upstream/ directory that later passes as a valid source.
    staging = Path(tempfile.mkdtemp(prefix=".upstream-sync-", dir=asset_root))
    lock_staging = asset_root / f".upstream.lock.json.tmp-{os.getpid()}"
    current = asset_root / "upstream"
    lock_current = asset_root / "upstream.lock.json"
    old = asset_root / f".upstream-old-{os.getpid()}"
    old_lock = asset_root / f".upstream-lock-old-{os.getpid()}"
    moved_old = False
    moved_old_lock = False
    published = False
    try:
        upstream = staging / "upstream"
        douyin_target = upstream / "clis" / "douyin"
        shared_target = upstream / "clis" / "_shared"
        douyin_source = package_root / "clis" / "douyin"
        site_auth = package_root / "clis" / "_shared" / "site-auth.js"
        if not douyin_source.is_dir():
            raise SystemExit(f"缺少官方 douyin 目录: {douyin_source}")
        if not site_auth.is_file():
            raise SystemExit(f"缺少官方共享模块: {site_auth}")
        douyin_target.mkdir(parents=True)
        shared_target.mkdir(parents=True)

        douyin_files = copy_js_tree(douyin_source, douyin_target)
        if not douyin_files:
            raise SystemExit(f"官方 douyin 目录没有 JavaScript 文件: {douyin_source}")
        copied = [f"douyin/{relative}" for relative in douyin_files]
        shutil.copy2(site_auth, shared_target / "site-auth.js")
        copied.append("_shared/site-auth.js")

        version = "unknown"
        package_json = package_root / "package.json"
        if package_json.is_file():
            try:
                version = json.loads(package_json.read_text(encoding="utf-8")).get("version", version)
            except json.JSONDecodeError:
                pass
        files = {relative: sha256(upstream / "clis" / relative) for relative in sorted(copied)}
        lock = {
            "package": "@jackwener/opencli",
            "version": version,
            "synced_at": datetime.now(timezone.utc).isoformat(),
            "files": files,
        }
        lock_staging.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        if path_exists(old) or path_exists(old_lock):
            raise SystemExit("发现未清理的上游同步临时备份；请先检查 asset 目录")
        try:
            if path_exists(current):
                current.rename(old)
                moved_old = True
            if path_exists(lock_current):
                lock_current.rename(old_lock)
                moved_old_lock = True
            upstream.rename(current)
            published = True
            os.replace(lock_staging, lock_current)
        except Exception:
            if published and path_exists(current):
                remove_path(current)
            if moved_old and path_exists(old) and not path_exists(current):
                old.rename(current)
            if moved_old_lock and path_exists(old_lock) and not path_exists(lock_current):
                old_lock.rename(lock_current)
            raise
        if path_exists(old):
            remove_path(old)
        if path_exists(old_lock):
            remove_path(old_lock)
        print(f"synced {len(copied)} files from OpenCLI {version}")
        return 0
    finally:
        if staging.exists():
            shutil.rmtree(staging)
        if path_exists(lock_staging):
            remove_path(lock_staging)


if __name__ == "__main__":
    raise SystemExit(main())
