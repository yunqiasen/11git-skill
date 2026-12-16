#!/usr/bin/env python3
"""Run dependency-free portability and OpenCLI integration checks."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_COMMANDS = {
    "activities", "collections", "delete", "detail", "draft", "drafts", "hashtag",
    "location", "login", "profile", "publish", "search", "stats", "update",
    "user-videos", "videos", "whoami", "chat-list", "chat-history", "chat-watch",
    "chat-search", "chat-export", "comments", "video-detail", "config", "status", "user-info", "auth-sync", "user-works", "download", "comments-clean",
}
FORBIDDEN_DIRS = {"node_modules", ".venv", "__pycache__"}


def run(args: list[str], *, cwd: Path, env: dict[str, str] | None = None, expect: int = 0) -> str:
    result = subprocess.run(
        args,
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode != expect:
        command = " ".join(args)
        raise RuntimeError(f"command failed ({result.returncode}, expected {expect}): {command}\n{result.stdout}\n{result.stderr}")
    return result.stdout


def cli_data(output: str):
    envelope = json.loads(output)
    if not isinstance(envelope, dict) or envelope.get("ok") is not True or "data" not in envelope:
        raise RuntimeError("OpenCLI 未返回成功的 v2 JSON 信封")
    return envelope["data"]


def check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)
    print(f"[PASS] {message}")


def assert_clean_tree(root: Path) -> None:
    bad_dirs = sorted(path for path in root.rglob("*") if path.is_dir() and path.name in FORBIDDEN_DIRS)
    bad_files = sorted(path for path in root.rglob("*") if path.is_file() and path.suffix in {".pyc", ".pyo"})
    check(not bad_dirs and not bad_files, "asset 内无 node_modules、venv、__pycache__、pyc")


def main() -> int:
    parser = __import__('argparse').ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='在当前已登录 Browser Bridge 上跑 chat-list/chat-history 真机冒烟')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    opencli = shutil.which("opencli")
    node = shutil.which("node")
    check(opencli is not None, "找到 opencli")
    check(node is not None, "找到 node")

    for script in sorted((root / "scripts").glob("*.py")):
        compile(script.read_text(encoding="utf-8"), str(script), "exec")
    check(True, "Python 脚本语法")

    for script in sorted((root / "additions" / "douyin").rglob("*.js")):
        run([node, "--check", str(script)], cwd=root)
    check(True, "新增 JavaScript 语法")

    run([sys.executable, str(root / "scripts" / "build.py"), "--asset-root", str(root)], cwd=root)
    manifest = json.loads((root / "bundle" / "douyin-enhanced-manifest.json").read_text(encoding="utf-8"))
    lock = json.loads((root / "upstream.lock.json").read_text(encoding="utf-8"))
    check(set(manifest["commands"]) == EXPECTED_COMMANDS, "官方与增强命令清单完整")
    check(manifest["file_count"] == len(manifest["files"]) >= 30, "构建清单和文件哈希完整")
    check(len(lock.get("files", {})) >= 20 and "source_root" not in lock, "上游锁文件可移动且哈希完整")
    for script in sorted((root / "bundle" / "clis" / "douyin").rglob("*.js")):
        run([node, "--check", str(script)], cwd=root)
    check(True, "bundle JavaScript 语法")
    test_env = os.environ.copy()
    test_env["PYTHONDONTWRITEBYTECODE"] = "1"
    test_env.setdefault("OPENCLI_TEST_PYTHON", test_env.get("OPENCLI_DOUYIN_PYTHON", sys.executable))
    run([sys.executable, "-B", "-m", "unittest", "discover", "-s", str(root / "tests"), "-p", "test_*.py"], cwd=root, env=test_env)
    check(True, "内容、范围、下载、图集、评论、群聊与安装独立回归全部通过")
    assert_clean_tree(root)
    forbidden_paths = []
    for path in root.rglob('*'):
        if not path.is_file() or path.name == 'verify.py' or path.suffix not in {'.js', '.py', '.md', '.json', '.sh'}:
            continue
        text = path.read_text(encoding='utf-8', errors='ignore')
        if '/Users/' in text or '/Volumes/' in text:
            forbidden_paths.append(str(path.relative_to(root)))
    check(not forbidden_paths, '适配器源码和文档不含机器绝对路径')
    required_docs = ('README.md', 'data-workflows.md', 'content-workflows.md', 'maintenance.md')
    check(all((root / name).is_file() for name in required_docs), '渐进式使用文档齐全')

    with tempfile.TemporaryDirectory(prefix="douyin-portable-") as temp_value:
        temp = Path(temp_value)
        moved = temp / "可移动 目录" / "douyin-chat-adapter"
        moved.parent.mkdir(parents=True)
        shutil.copytree(root, moved)
        home = temp / "isolated-home"
        home.mkdir()
        env = os.environ.copy()
        env["HOME"] = str(home)
        env["USERPROFILE"] = str(home)

        install = run(
            [
                sys.executable,
                str(moved / "scripts" / "install.py"),
                "--asset-root", str(moved),
                "--opencli-dir", str(home / ".opencli"),
                "--force",
            ],
            cwd=moved,
            env=env,
        )
        check("opencli adapter check: PASS" in install, "移动目录隔离安装并自动校验")

        help_text = run([opencli, "douyin", "--help"], cwd=moved, env=env)
        missing = sorted(command for command in EXPECTED_COMMANDS if command not in help_text)
        check(not missing, "外部 opencli 发现全部注册命令")
        history_help = run([opencli, "douyin", "chat-history", "--help"], cwd=moved, env=env)
        watch_help = run([opencli, "douyin", "chat-watch", "--help"], cwd=moved, env=env)
        check("--file-format" in history_help and "--max-steps" in history_help and "--latest-only" in history_help, "增强参数使用标准短横线命名")
        check("--settle-ms" in watch_help and "--find-scrolls" in watch_help and "--step" not in watch_help, "监听参数全部生效且无废弃参数")
        installed_files = {path.name for path in (home / ".opencli" / "clis" / "douyin").iterdir()}
        check(not any(name.startswith("chat-debug") or name.startswith("chat-click") or name.startswith("chat-inspect") or name.startswith("chat-react") or name.startswith("chat-scroll") for name in installed_files), "安装产物不含调试命令")
        installed_dom = (home / ".opencli" / "clis" / "douyin" / "_shared" / "chat-dom.js").read_text(encoding="utf-8")
        installed_watch = (home / ".opencli" / "clis" / "douyin" / "chat-watch.js").read_text(encoding="utf-8")
        check("conversationConversationItemrowArea2" in installed_dom and "message_type" in installed_dom, "安装产物包含稳定点击和消息类型采集逻辑")
        check("buildMessageScrollScript(0)" in installed_dom and "'latest-only': true" in installed_watch and "appendMessages(store, batch)" in installed_watch, "监听固定读取最新窗口并逐轮落盘")

        store = home / ".opencli" / "data" / "douyin-chat" / "messages.jsonl"
        store.parent.mkdir(parents=True, exist_ok=True)
        fixtures = [
            {
                "chat_name": "测试群", "message_id": "1", "virtual_index": "10",
                "sender": "甲", "timestamp": "2026-07-24T10:00:00+08:00",
                "content": "今天讨论适配器设计", "collected_at": "2026-07-24T10:00:01+08:00",
                "source": "douyin-chat",
            },
            {
                "chat_name": "测试群", "message_id": "2", "virtual_index": "11",
                "sender": "乙", "timestamp": "2026-07-24T11:00:00+08:00",
                "content": "评论数据也要导出", "collected_at": "2026-07-24T11:00:01+08:00",
                "source": "douyin-chat",
            },
        ]
        store.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in fixtures), encoding="utf-8")
        search = cli_data(run(
            [opencli, "douyin", "chat-search", "评论", "--format", "json"],
            cwd=moved,
            env=env,
        ))
        check(len(search) == 1 and search[0]["message_id"] == "2", "本地 JSONL 搜索")

        export_path = temp / "result.md"
        export_result = cli_data(run(
            [
                opencli, "douyin", "chat-export", str(export_path),
                "--group", "测试群", "--file-format", "md", "--format", "json",
            ],
            cwd=moved,
            env=env,
        ))
        check(export_result[0]["count"] == 2 and "评论数据也要导出" in export_path.read_text(encoding="utf-8"), "Markdown 导出")
        run(
            [opencli, "douyin", "chat-export", str(temp / "bad"), "--file-format", "xml"],
            cwd=moved,
            env=env,
            expect=2,
        )
        check(True, "无效导出格式返回参数错误")

        module_path = home / ".opencli" / "clis" / "douyin" / "_shared" / "chat-dom.js"
        node_code = r"""
import { pathToFileURL } from 'node:url';
const mod = await import(pathToFileURL(process.env.CHAT_DOM));
for (const script of [
  mod.buildChatListScript({'max-scrolls': 2}),
  mod.buildChatHistoryScript({group: '测试群', 'max-steps': 2}),
]) new Function(`return ${script}`);
console.log('PAGE_SCRIPTS_OK');
"""
        script_result = run(
            [node, "--input-type=module", "-e", node_code],
            cwd=moved,
            env={**env, "CHAT_DOM": str(module_path)},
        )
        check("PAGE_SCRIPTS_OK" in script_result, "群聊页面脚本可解析")

        stray = home / ".opencli" / "clis" / "douyin" / "chat-debug-stray.js"
        stray.write_text("export {};\n", encoding="utf-8")
        repaired_install = run(
            [
                sys.executable, str(moved / "scripts" / "install.py"),
                "--asset-root", str(moved), "--opencli-dir", str(home / ".opencli"), "--force",
            ],
            cwd=moved,
            env=env,
        )
        check("installed:" in repaired_install and not stray.exists(), "--force 清理同版本安装中的额外文件")

        second_install = run(
            [
                sys.executable, str(moved / "scripts" / "install.py"),
                "--asset-root", str(moved), "--opencli-dir", str(home / ".opencli"),
            ],
            cwd=moved,
            env=env,
        )
        check("already installed" in second_install, "重复安装幂等")
        assert_clean_tree(moved)

    if args.live:
        with tempfile.TemporaryDirectory(prefix="douyin-live-") as live_value:
            live = Path(live_value)
            live_env = os.environ.copy()
            live_env["DOUYIN_CHAT_DATA_DIR"] = str(live / "data")
            chats = cli_data(run(
                [opencli, "douyin", "chat-list", "--limit", "5", "--max-scrolls", "8", "--format", "json", "--window", "foreground", "--site-session", "persistent"],
                cwd=root,
                env=live_env,
            ))
            check(isinstance(chats, list) and chats and chats[0].get("name"), "真机 chat-list 返回会话")
            group = chats[0]["name"]
            watch_env = {**live_env, "DOUYIN_CHAT_DATA_DIR": str(live / "watch-data")}
            watched = cli_data(run(
                [opencli, "douyin", "chat-watch", group, "--duration", "1", "--interval", "1", "--format", "json", "--window", "foreground", "--site-session", "persistent"],
                cwd=root,
                env=watch_env,
            ))
            watch_store = live / "watch-data" / "messages.jsonl"
            check(isinstance(watched, list) and watched and all("message_type" in row for row in watched), "真机 chat-watch 返回最新窗口消息")
            check(watch_store.is_file() and watch_store.read_text(encoding="utf-8").strip(), "真机监听增量写入 JSONL")

            history_env = {**live_env, "DOUYIN_CHAT_DATA_DIR": str(live / "history-data")}
            output = live / "history.jsonl"
            rows = cli_data(run(
                [opencli, "douyin", "chat-history", group, "--max-steps", "3", "--find-scrolls", "20", "--settle-ms", "300", "--output", str(output), "--file-format", "jsonl", "--format", "json", "--window", "foreground", "--site-session", "persistent"],
                cwd=root,
                env=history_env,
            ))
            check(isinstance(rows, list) and rows and all("message_type" in row for row in rows), "真机 chat-history 返回带类型消息")
            check(output.is_file() and output.read_text(encoding="utf-8").strip(), "真机历史同步写入 JSONL")
            watched_indexes = [int(row["virtual_index"]) for row in watched if str(row.get("virtual_index", "")).isdigit()]
            history_indexes = [int(row["virtual_index"]) for row in rows if str(row.get("virtual_index", "")).isdigit()]
            if watched_indexes and history_indexes:
                check(min(watched_indexes) <= min(history_indexes), "chat-watch 索引位于 chat-history 最新端")

    print("\nVERIFY PASS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"\nVERIFY FAIL: {error}", file=sys.stderr)
        raise SystemExit(1)
