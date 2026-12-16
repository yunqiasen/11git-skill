#!/usr/bin/env python3
"""Build a portable user-layer Douyin adapter from the pinned upstream snapshot."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

OFFICIAL_COMMANDS = [
    "activities", "collections", "delete", "detail", "draft", "drafts", "hashtag",
    "location", "login", "profile", "publish", "search", "stats", "update",
    "user-videos", "videos", "whoami",
]
ENHANCED_COMMANDS = [
    "chat-list", "chat-history", "chat-watch", "chat-search", "chat-export",
    "comments", "video-detail", "status", "config", "user-info", "auth-sync", "user-works", "download", "comments-clean",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_tree(source: Path, target: Path) -> None:
    if not source.exists():
        return
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        if any(part in {"__pycache__", ".venv", "node_modules", "Volume", ".git"} for part in relative.parts) or path.suffix in {".pyc", ".pyo"}:
            continue
        if path.is_symlink():
            raise SystemExit(f"分发资源不能包含符号链接: {relative}")
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)


def validate_snapshot(root: Path, lock: dict) -> None:
    locked = lock.get("files")
    if not isinstance(locked, dict) or not locked:
        raise SystemExit("upstream.lock.json 缺少文件哈希；先运行 scripts/sync_upstream.py")
    for relative, expected in locked.items():
        source = root / "upstream" / "clis" / relative
        if not source.is_file():
            raise SystemExit(f"上游快照缺文件: {relative}")
        if sha256(source) != expected:
            raise SystemExit(f"上游快照哈希不一致: {relative}")


def path_exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def replace_bundle(staged: Path, current: Path) -> None:
    """Publish a complete bundle, restoring the previous one on swap failure."""
    old = current.parent / f".bundle-old-{os.getpid()}"
    if path_exists(old):
        remove_path(old)
    moved_old = False
    published = False
    try:
        if path_exists(current):
            current.rename(old)
            moved_old = True
        staged.rename(current)
        published = True
    except Exception:
        if published and path_exists(current):
            remove_path(current)
        if moved_old and path_exists(old) and not path_exists(current):
            old.rename(current)
        raise
    if path_exists(old):
        remove_path(old)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args()
    root = Path(args.asset_root).resolve()
    upstream = root / "upstream" / "clis"
    additions = root / "additions" / "douyin"
    patches = root / "patches" / "clis"
    bundle_root = root / "bundle"
    lock_file = root / "upstream.lock.json"
    if not (upstream / "douyin").is_dir() or not lock_file.is_file():
        raise SystemExit("缺少上游快照；先运行 scripts/sync_upstream.py")
    lock = json.loads(lock_file.read_text(encoding="utf-8"))
    validate_snapshot(root, lock)

    staging_parent = Path(tempfile.mkdtemp(prefix=".bundle-build-", dir=root))
    staged_bundle_root = staging_parent / "bundle"
    staged_bundle = staged_bundle_root / "clis"
    staged_bundle.mkdir(parents=True)
    try:
        copy_tree(upstream, staged_bundle)

        # Relocate the one shared helper so installation only touches the douyin site.
        root_auth = staged_bundle / "_shared" / "site-auth.js"
        local_auth = staged_bundle / "douyin" / "_shared" / "site-auth.js"
        if root_auth.exists():
            local_auth.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root_auth, local_auth)
            root_auth.unlink()
            root_shared = staged_bundle / "_shared"
            if root_shared.exists() and not any(root_shared.iterdir()):
                root_shared.rmdir()
            auth_file = staged_bundle / "douyin" / "auth.js"
            auth_text = auth_file.read_text(encoding="utf-8")
            expected_import = "from '../_shared/site-auth.js'"
            if expected_import not in auth_text:
                raise SystemExit("官方 douyin/auth.js 导入结构已变化，请更新构建规则")
            auth_file.write_text(
                auth_text.replace(expected_import, "from './_shared/site-auth.js'"),
                encoding="utf-8",
            )

        copy_tree(patches, staged_bundle)
        copy_tree(additions, staged_bundle / "douyin")
        if (root / "runtime").is_dir():
            engine = staged_bundle / "douyin" / "_engine"
            copy_tree(root / "runtime", engine)
            origin = json.loads((root / "vendor" / "origin.json").read_text(encoding="utf-8"))
            for relative, expected in origin["files"].items():
                source = root / "vendor" / "tiktokdownloader" / relative
                if not source.is_file() or sha256(source) != expected:
                    raise SystemExit(f"内核源码与固定清单不符: {relative}")
            copy_tree(root / "vendor", engine / "vendor")
            internal = engine / "vendor" / "tiktokdownloader" / "src" / "custom" / "internal.py"
            original = internal.read_text(encoding="utf-8")
            expected = 'VOLUME = ROOT.joinpath("Volume")\nVOLUME.mkdir(exist_ok=True)'
            if expected not in original:
                raise SystemExit("内核运行目录初始化已变化，需重新验证隔离补丁")
            isolated = ('VOLUME = Path(__import__("os").environ["OPENCLI_DOUYIN_STATE_DIR"])\n'
                        'VOLUME.mkdir(parents=True, exist_ok=True)')
            internal.write_text(original.replace(expected, isolated), encoding="utf-8")
            (engine / "vendor" / "applied-patches.json").write_text(json.dumps({
                "src/custom/internal.py": {
                    "reason": "运行数据隔离到目标用户状态目录，不写入随包源码",
                    "source_sha256": origin["files"]["src/custom/internal.py"],
                    "patched_sha256": sha256(internal),
                }
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        artifact_files = {
            path.relative_to(staged_bundle_root).as_posix(): sha256(path)
            for path in sorted(staged_bundle.rglob("*")) if path.is_file()
        }
        digest = hashlib.sha256()
        for relative, file_hash in artifact_files.items():
            digest.update(f"{relative}\0{file_hash}\n".encode())
        manifest = {
            "adapter": "douyin-chat-enhanced",
            "site": "douyin",
            "upstream_package": lock.get("package", "@jackwener/opencli"),
            "upstream_version": lock.get("version", "unknown"),
            "minimum_opencli_version": "2.0.0",
            "built_at": datetime.now(timezone.utc).isoformat(),
            "artifact_sha256": digest.hexdigest(),
            "file_count": len(artifact_files),
            "files": artifact_files,
            "official_commands": OFFICIAL_COMMANDS,
            "enhanced_commands": ENHANCED_COMMANDS,
            "commands": OFFICIAL_COMMANDS + ENHANCED_COMMANDS,
        }
        (staged_bundle_root / "douyin-enhanced-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        replace_bundle(staged_bundle_root, bundle_root)
        print(
            f"built {manifest['file_count']} files; OpenCLI {manifest['upstream_version']}; "
            f"artifact {manifest['artifact_sha256'][:12]}"
        )
        return 0
    finally:
        if staging_parent.exists():
            shutil.rmtree(staging_parent)


if __name__ == "__main__":
    raise SystemExit(main())
