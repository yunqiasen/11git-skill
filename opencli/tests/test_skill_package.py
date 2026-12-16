"""检查 Skill 入口、渐进式文档和提交产物边界。"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LEGACY_GUIDES = {
    "assets/douyin-chat-adapter/README.md": ("douyin-maintenance.md", "douyin-content.md", "douyin-chat.md"),
    "assets/douyin-chat-adapter/maintenance.md": ("douyin-maintenance.md",),
    "assets/douyin-chat-adapter/content-workflows.md": ("douyin-content.md",),
    "assets/douyin-chat-adapter/data-workflows.md": ("douyin-chat.md",),
    "assets/qq-adapter/README.md": ("qq.md",),
    "assets/tg-cli/README.md": ("tg-install-auth.md", "tg-data-workflows.md", "tg-troubleshooting.md"),
    "assets/tg-cli/install-auth.md": ("tg-install-auth.md",),
    "assets/tg-cli/data-workflows.md": ("tg-data-workflows.md",),
    "assets/tg-cli/troubleshooting.md": ("tg-troubleshooting.md",),
}


def local_link_targets(file):
    text = file.read_text(encoding="utf-8")
    for match in re.finditer(r"\[[^\]\n]*\]\(([^)\n]+)\)", text):
        link = match.group(1).strip().split(" ", 1)[0].strip("<>")
        parsed = urlsplit(link)
        if not parsed.scheme and not parsed.netloc and parsed.path:
            yield (file.parent / unquote(parsed.path)).resolve()


def shell_examples(text):
    return "\n".join(re.findall(r"```(?:bash|sh|powershell)\n(.*?)```", text, re.DOTALL))


class SkillPackageTests(unittest.TestCase):
    def test_skill_frontmatter_has_name_and_actionable_description(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        frontmatter, body = text[4:].split("\n---\n", 1)
        fields = dict(line.split(":", 1) for line in frontmatter.splitlines() if ":" in line)
        self.assertEqual(fields["name"].strip(), "opencli")
        description = json.loads(fields["description"].strip())
        self.assertLessEqual(len(description), 1024)
        self.assertIn("OpenCLI", description)
        self.assertIn("Use this skill", description)
        self.assertIn("Do not trigger", description)
        self.assertLessEqual(len(body.splitlines()), 200, "将详细说明下沉到对应渐进式文档")

    def test_skill_links_resolve_inside_package(self):
        files = [ROOT / "SKILL.md", *sorted((ROOT / "references").glob("*.md")),
                 *sorted((ROOT / "assets").glob("*/*.md")), ROOT / "tests/douyin-integration/REPORT.md"]
        missing = []
        for file in files:
            for target in local_link_targets(file):
                if not target.is_relative_to(ROOT) or not target.exists():
                    missing.append(f"{file.relative_to(ROOT)}: {target}")
        self.assertEqual(missing, [])

    def test_canonical_guides_are_directly_discoverable(self):
        direct = set(local_link_targets(ROOT / "SKILL.md"))
        required = {name for names in LEGACY_GUIDES.values() for name in names}
        required.update({"weixin.md", "wechat-channels.md"})
        for name in sorted(required):
            with self.subTest(guide=name):
                path = ROOT / "references" / name
                self.assertTrue(path.is_file(), f"缺少权威指南：{name}")
                self.assertIn(path, direct, "从 SKILL.md 直接链接，不增加二级路由")
        for path in (ROOT / "references").glob("*.md"):
            with self.subTest(reference=path.name):
                self.assertIn(path, direct)

    def test_asset_guides_are_compatibility_links_not_duplicate_instructions(self):
        for relative, names in LEGACY_GUIDES.items():
            with self.subTest(legacy=relative):
                path = ROOT / relative
                text = path.read_text(encoding="utf-8")
                self.assertLessEqual(len(text.splitlines()), 30)
                self.assertEqual(shell_examples(text), "", "旧入口不保留第二套可执行教程")
                targets = set(local_link_targets(path))
                for name in names:
                    self.assertIn(ROOT / "references" / name, targets)

    def test_skill_installation_paths_resolve_from_skill_root(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        paths = set(re.findall(r"`((?:assets|bundle|scripts)/[^`\s]+)`", text))
        for relative in paths:
            with self.subTest(path=relative):
                self.assertTrue((ROOT / relative).exists(), "行内安装路径也必须相对 SKILL_ROOT 有效")
        self.assertIn("assets/douyin-chat-adapter/scripts/install.py", paths)
        self.assertIn("assets/douyin-chat-adapter/bundle/douyin-enhanced-manifest.json", paths)
        self.assertIn("assets/qq-adapter/install.py", paths)

    def test_installation_examples_do_not_default_to_force(self):
        for name in ("douyin-maintenance.md", "qq.md", "tg-install-auth.md", "tg-troubleshooting.md"):
            with self.subTest(guide=name):
                path = ROOT / "references" / name
                self.assertTrue(path.is_file())
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("--force", shell_examples(text), "替换选项只在确认差异和授权后说明")
                self.assertIn("明确授权", text)
        for name in ("douyin-maintenance.md", "qq.md"):
            with self.subTest(preflight=name):
                path = ROOT / "references" / name
                self.assertTrue(path.is_file())
                text = path.read_text(encoding="utf-8")
                self.assertIn("--dry-run", shell_examples(text))
                self.assertIn("--help", shell_examples(text))

    def test_update_guidance_does_not_restore_automatic_checks(self):
        text = (ROOT / "references/upgrade.md").read_text(encoding="utf-8")
        self.assertNotIn("自动版本对比", text)
        self.assertNotIn("使用前检查", text)
        self.assertIn("明确授权", text)
        self.assertIn("不自动", text)

    def test_qq_remote_confirmation_matches_command_help(self):
        text = (ROOT / "references/qq.md").read_text(encoding="utf-8")
        commands = shell_examples(text)
        self.assertIn("opencli qq group-remark", commands)
        self.assertIn("--confirm_remote", commands)
        self.assertNotIn("--confirm-remote", commands)

    def test_wechat_sites_have_separate_guides(self):
        path = ROOT / "references/wechat-channels.md"
        self.assertTrue(path.is_file())
        text = path.read_text(encoding="utf-8")
        for command in ("login", "whoami", "publish"):
            self.assertIn(f"opencli wechat-channels {command}", text)
        self.assertIn("明确授权", text)
        self.assertIn("--manual", text)
        self.assertIn("--site-session persistent", text)
        public_account = (ROOT / "references/weixin.md").read_text(encoding="utf-8")
        self.assertIn("opencli weixin download --url", public_account)

    def test_distribution_exports_committed_sources_not_the_worktree(self):
        text = (ROOT / "references/portability.md").read_text(encoding="utf-8")
        commands = shell_examples(text)
        self.assertRegex(commands, r"git[^\n]*\barchive\b")
        self.assertIn("--prefix=opencli/", commands)
        self.assertIn("HEAD", commands)
        self.assertIn("未提交", text)
        self.assertIn("live-validation", text)
        self.assertIn(".gitignore", text)
        self.assertNotIn("复制整个 `opencli/` 目录", text)

    def test_active_guides_use_v2_commands_and_results(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("2.0", skill)
        self.assertIn("nextOffset", skill)
        self.assertIn("data", skill)
        removed = r"\bopencli\s+(?:validate|external|tg|app)\b"
        for path in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
            with self.subTest(guide=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(shell_examples(text), removed)
                self.assertNotRegex(text, r"以\s*\*?\*?OpenCLI 1\.8\.[^\n]*为验证基线")

    def test_browser_examples_use_explicit_sessions(self):
        path = ROOT / "references/browser.md"
        examples = shell_examples(path.read_text(encoding="utf-8")).replace("\\\n", " ")
        for line in examples.splitlines():
            match = re.search(r"\bopencli browser (\S+)", line)
            if not match or "--help" in line or match[1] in {"chrome", "--help"}:
                continue
            with self.subTest(command=line):
                self.assertNotIn(match[1], {"login", "form", "mercury", "hn", "article", "checkout", "work"})
                self.assertIn("--session", line)

    def test_v2_removed_backends_have_explicit_migration_guidance(self):
        tg = (ROOT / "references/tg-install-auth.md").read_text(encoding="utf-8")
        self.assertIn("2.0", tg)
        self.assertIn("uv tool install kabi-tg-cli", shell_examples(tg))
        self.assertIn("tg --help", shell_examples(tg))
        electron = (ROOT / "references/electron.md").read_text(encoding="utf-8")
        self.assertIn("2.0", electron)
        self.assertRegex(electron, r"移除|不再")
        self.assertIn("Chrome", electron)

    def test_comment_error_receipt_uses_public_cli_hint(self):
        text = (ROOT / "references/douyin-content.md").read_text(encoding="utf-8")
        self.assertIn("error.hint", text)
        self.assertIn("任务回执：", text)
        self.assertIn("内部协议", text)
        examples = [json.loads(block) for block in re.findall(r"```json\n(.*?)```", text, re.DOTALL)]
        errors = [value["error"] for value in examples if value.get("ok") is False]
        self.assertTrue(errors)
        self.assertTrue(all("hint" in error and "receipt" not in error for error in errors))
        reports = [value["data"][0] for value in examples if value.get("ok") is True]
        self.assertTrue(reports)
        for report in reports:
            self.assertIsInstance(report["receipt"], str)
            self.assertIsInstance(report["items"], list)
            self.assertIn("source_exhausted", report["completeness"]["comments"])

    def test_guides_do_not_embed_machine_paths(self):
        for path in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
            with self.subTest(guide=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"/(?:Users|Volumes)/[^\s`]+")
                self.assertNotRegex(text, r"[A-Za-z]:[\\/]Users[\\/][^\s`]+")

    def test_skill_installation_and_comment_boundaries_are_documented(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for boundary in ("SKILL_ROOT", "--replies", "--with-meta", "不修改官方", "验证码", "maintenance.md"):
            self.assertIn(boundary, text)
        self.assertNotIn("/Users/", text)
        self.assertNotIn("/Volumes/", text)

    def test_hash_locked_assets_disable_checkout_line_conversion(self):
        paths = ["assets/douyin-chat-adapter/vendor/origin.json",
                 "assets/douyin-chat-adapter/upstream/clis/douyin/comments.js",
                 "assets/douyin-chat-adapter/bundle/douyin-enhanced-manifest.json"]
        output = subprocess.check_output(["git", "-C", str(ROOT), "check-attr", "text", "--", *paths], text=True)
        self.assertEqual(output.splitlines(), [f"{path}: text: unset" for path in paths])
        output = subprocess.check_output(["git", "-C", str(ROOT), "check-attr", "eol", "--", "SKILL.md"], text=True)
        self.assertEqual(output.strip(), "SKILL.md: eol: lf")

    def test_generated_and_private_artifacts_are_not_commit_candidates(self):
        command = ["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard", "-z"]
        paths = subprocess.check_output(command).decode().split("\0")
        forbidden = []
        for path in paths:
            if (path.startswith(("tests/douyin-integration/live-validation/", "tests/douyin-integration/dist/"))
                    or (path.startswith("tests/douyin-integration/checks/") and path.endswith(".json"))
                    or any(part in {"__pycache__", "node_modules", ".venv"} for part in path.split("/"))
                    or path.endswith((".pyc", ".session", ".session-journal"))):
                forbidden.append(path)
        self.assertEqual(forbidden, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
