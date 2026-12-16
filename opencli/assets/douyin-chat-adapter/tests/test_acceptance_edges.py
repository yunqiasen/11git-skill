"""票 08 边界验收：真实 CLI、外部 HTTP 夹具和本地生成媒体。"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import unittest

from cli_case import PYTHON, ROOT
from test_content import HttpCase
from test_download import ID, MediaCase

USER = "MS4wLjABAAAA_user"
BASE = 7660000000000000000


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def call_log(case):
    if not case.calls.exists():
        return []
    return [json.loads(line) for line in case.calls.read_text(encoding="utf-8").splitlines()]


def receipt_paths(case):
    return set((case.config_dir / "data/douyin/tasks").glob("*/receipt.json"))


def new_receipt(case, before):
    created = receipt_paths(case) - before
    case.assertEqual(len(created), 1, f"应精确新增一份回执，实际为 {created}")
    path = created.pop()
    value = json.loads(path.read_text(encoding="utf-8"))
    case.assertEqual(value["receipt"], str(path))
    return value


def file_snapshot(root):
    return {path.relative_to(root).as_posix(): sha256(path)
            for path in root.rglob("*") if path.is_file()}


class RangeAcceptanceEdges(HttpCase):
    def test_shanghai_midnight_latest_n_and_missing_id_receipt(self):
        self.env["TZ"] = "UTC"
        self.rows("config", "--set", '{"timezone":"Asia/Shanghai"}')
        midnight = int(datetime(2026, 10, 14, tzinfo=timezone(timedelta(hours=8))).timestamp())
        end = midnight + 24 * 3600
        times = {1: midnight - 1, 2: midnight, 3: midnight + 1,
                 4: midnight + 12 * 3600, 5: end - 1, 6: end, 7: end + 1,
                 8: midnight + 12 * 3600}

        def work(number):
            return {"aweme_id": str(BASE + number), "desc": f"边界作品 {number}",
                    "create_time": times[number],
                    "author": {"sec_uid": USER, "uid": "123", "nickname": "边界作者"},
                    "video": {"duration": 1000, "play_addr": {
                        "url_list": [f"https://media.example.test/{number}.mp4"]}}}

        # 首条是旧置顶，第二页仍有新作品；同秒作品倒序出现，并跨页重复一个 ID。
        self.respond({
            f"/aweme/v1/web/aweme/post/|{USER}|0": {
                "status_code": 0, "aweme_list": [work(n) for n in (1, 8, 7, 2)],
                "max_cursor": 1, "has_more": 1},
            f"/aweme/v1/web/aweme/post/|{USER}|1": {
                "status_code": 0, "aweme_list": [work(n) for n in (4, 6, 3, 5, 7)],
                "max_cursor": 2, "has_more": 0},
        })
        for date in ("2026-10-14", "20261014"):
            with self.subTest(selector="dates", date=date):
                before = len(call_log(self))
                report = self.rows("user-works", USER, "--since", date, "--until", date)[0]
                self.assertEqual([row["aweme_id"] for row in report["items"]],
                                 [str(BASE + n) for n in (5, 4, 8, 3, 2)])
                self.assertEqual(report["request"]["selection"], {
                    "mode": "dates", "since": midnight, "until": end, "timezone": "Asia/Shanghai"})
                self.assertTrue(report["completeness"]["source_exhausted"])
                self.assertTrue(report["completeness"]["range_complete"])
                self.assertEqual(report["statistics"], {
                    "received": 9, "unique": 8, "selected": 5, "pages": 2})
                self.assertEqual([row["cursor"] for row in call_log(self)[before:]], ["0", "1"])
                self.assertEqual(json.loads(Path(report["receipt"]).read_text(encoding="utf-8")), report)

        for option, value, expected in (("--limit", "5", (7, 6, 5, 4, 8)),
                                        ("--range", "2:6", (6, 5, 4, 8, 3))):
            with self.subTest(selector=option):
                report = self.rows("user-works", USER, option, value)[0]
                self.assertEqual([row["aweme_id"] for row in report["items"]],
                                 [str(BASE + n) for n in expected])
                self.assertTrue(report["completeness"]["range_complete"])
                self.assertEqual(report["statistics"]["unique"], 8)
                self.assertEqual(report["statistics"]["pages"], 2)

        before = receipt_paths(self)
        missing = str(BASE + 999)
        result = self.cli("user-works", USER, "--ids", f"{BASE+2},{missing},{BASE+5},{BASE+2}", expected=1)
        self.assertIn("UNAVAILABLE_WORKS", self.error_text(result))
        self.assertNotIn("data", json.loads(result.stdout), "缺失 ID 不得伪装为成功 JSON")
        report = new_receipt(self, before)
        self.assertEqual(report["operation"], "user-works")
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["unavailable_ids"], [missing])
        self.assertEqual(report["error"]["code"], "UNAVAILABLE_WORKS")
        self.assertEqual(report["completeness"], {
            "source_exhausted": True, "range_complete": False, "stop_reason": "UNAVAILABLE_WORKS"})
        self.assertEqual(report["request"]["selection"]["ids"], [str(BASE+2), missing, str(BASE+5)])
        self.assertEqual(report["statistics"]["unique"], 8)
        self.assertEqual(report["statistics"]["pages"], 2)


class MediaAcceptanceEdges(MediaCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.eight_pages = []
        for index, color in enumerate(("red", "lime", "blue", "yellow", "magenta", "cyan", "orange", "white")):
            path = cls.base / f"eight-page-{index+1}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i",
                            f"color=c={color}:s=96x128", "-frames:v", "1", str(path)],
                           check=True, capture_output=True, timeout=30)
            cls.eight_pages.append((path, 96, 128))
        cls.marked_pages = []
        for index, (width, height) in enumerate(((128, 128), (192, 96), (96, 192))):
            path = cls.base / f"marked-page-{index+1}.png"
            filters = (f"color=c=white:s={width}x{height},"
                       "drawbox=x=0:y=0:w=iw:h=16:color=red:t=fill,"
                       "drawbox=x=0:y=ih-16:w=iw:h=16:color=blue:t=fill,"
                       "drawbox=x=0:y=0:w=16:h=ih:color=lime:t=fill,"
                       "drawbox=x=iw-16:y=0:w=16:h=ih:color=yellow:t=fill")
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", filters,
                            "-frames:v", "1", str(path)], check=True, capture_output=True, timeout=30)
            cls.marked_pages.append((path, width, height))

    def gallery_fixture(self, pages):
        entries = self.fixture()
        detail = entries[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        detail.pop("video")
        detail["aweme_type"] = 68
        detail["images"] = []
        for index, (path, width, height) in enumerate(pages, 1):
            resource = f"/edge-page-{index:02d}.png"
            detail["images"].append({"width": width, "height": height,
                                     "url_list": [f"https://media.example.test{resource}"]})
            entries[resource] = {"media_file": str(path), "headers": {"Content-Type": "image/png"}}
        return entries

    def probe(self, path):
        return json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], timeout=30))

    def frame(self, path, second):
        frame = subprocess.check_output(
            ["ffmpeg", "-v", "error", "-nostdin", "-ss", str(second), "-i", str(path),
             "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], timeout=30)
        self.assertEqual(len(frame), 128 * 128 * 3)
        return frame

    def test_complete_skill_relocation_via_symlink_preserves_installed_results(self):
        original = self.home / "完整 Skill 起点"
        shutil.copytree(ROOT.parents[1], original,
                        ignore=shutil.ignore_patterns(".git", ".claude", "tests", "__pycache__", "*.pyc"))
        self.assertTrue((original / "SKILL.md").is_file())
        self.assertTrue((original / "references").is_dir())
        asset = original / "assets/douyin-chat-adapter"
        unrelated = self.home / "无关 cwd"
        unrelated.mkdir()
        built = subprocess.run([PYTHON, "-B", str(asset / "scripts/build.py")],
                               cwd=unrelated, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        installed = subprocess.run(
            [PYTHON, "-B", str(asset / "scripts/install.py"), "--opencli-dir", str(self.config_dir)],
            cwd=unrelated, env=self.env, capture_output=True, text=True, timeout=180)
        self.assertEqual(installed.returncode, 0, installed.stdout + installed.stderr)
        self.rows("config", "--set", '{"timezone":"Asia/Shanghai","retry":0}')
        self.respond(self.fixture())
        output = self.home / "已经交付的素材"
        first = self.rows("download", ID, "--directory", str(output))[0]
        saved = Path(first["items"][0]["files"][0]["path"])
        self.assertEqual(sha256(saved), sha256(self.movie))
        before_config, before_output = file_snapshot(self.config_dir), file_snapshot(output)
        before_skill = file_snapshot(original)

        moved = self.home / "异地 中文 Skill" / "opencli"
        moved.parent.mkdir()
        original.rename(moved)
        self.assertFalse(original.exists(), "必须真实移动完整 Skill，不能只伪造 --asset-root")
        launchers = self.home / "符号链接入口"
        launchers.mkdir()
        skill_link = launchers / "opencli 中文"
        skill_link.symlink_to(os.path.relpath(moved, launchers), target_is_directory=True)
        self.assertTrue(skill_link.is_symlink())
        # 安装约定是宿主 Skill 目录链接：先解析 SKILL.md，再相对定位安装资源。
        resolved_skill = (skill_link / "SKILL.md").resolve(strict=True).parent
        self.assertEqual(resolved_skill, moved)
        moved_asset = resolved_skill / "assets/douyin-chat-adapter"
        self.assertTrue((moved_asset / "vendor/tiktokdownloader").is_dir())
        self.assertTrue((moved_asset / "bundle/clis/douyin/_engine/runner.py").is_file())
        python_entry, shell_entry = moved_asset / "scripts/install.py", moved_asset / "install.sh"
        bash = shutil.which("bash")
        self.assertIsNotNone(bash, "符号链接安装验收需要现有 bash，不得静默跳过")
        for entry, command in ((python_entry, [PYTHON, "-B", str(python_entry)]),
                               (shell_entry, [bash, str(shell_entry)])):
            with self.subTest(entry=entry.name):
                result = subprocess.run([*command, "--opencli-dir", str(self.config_dir)],
                                        cwd=unrelated, env=self.env, capture_output=True, text=True, timeout=180)
                # 即使入口失败，也先核对已安装代码、配置、凭证、回执和素材未损失。
                self.assertEqual(file_snapshot(self.config_dir), before_config)
                self.assertEqual(file_snapshot(output), before_output)
                self.assertEqual(file_snapshot(moved), before_skill)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("ready:", result.stdout)

        replay = self.rows("download", ID, "--directory", str(output))[0]["items"][0]["files"][0]
        self.assertTrue(replay["reused"])
        self.assertEqual(Path(replay["path"]), saved)
        self.assertEqual(sha256(saved), sha256(self.movie))
        self.assertEqual(sum(row["path"] == f"/{ID}.mp4" for row in call_log(self)), 1)

    def test_eight_page_404_resume_fetches_only_missing_page_without_rewriting_sources(self):
        fixtures = self.gallery_fixture(self.eight_pages)
        missing_index = 5
        missing_resource = f"/edge-page-{missing_index:02d}.png"
        fixtures[missing_resource] = {"http_status": 404}
        self.respond(fixtures)
        self.rows("config", "--set", '{"retry":0}')
        output = self.home / "八页图集"
        before = receipt_paths(self)
        result = self.cli("download", ID, "--directory", str(output), expected=1, timeout=120)
        self.assertIn("DOWNLOAD_PARTIAL", self.error_text(result))
        failed = new_receipt(self, before)
        self.assertEqual(failed["status"], "failed")
        self.assertFalse(failed["completeness"]["range_complete"])
        item = failed["items"][0]
        self.assertEqual(item["error"]["code"], "MEDIA_HTTP")
        self.assertIn("404", item["error"]["message"])
        successful_roles = {f"page-{index:03d}" for index in range(1, 9) if index != missing_index}
        self.assertEqual({file["role"] for file in item["files"]}, successful_roles)
        self.assertFalse(list(output.rglob("*composition*.mp4")))
        source_hashes = {f"page-{index:03d}": sha256(page[0]) for index, page in enumerate(self.eight_pages, 1)}
        saved = {}
        for file in item["files"]:
            path = Path(file["path"])
            self.assertFalse(file["reused"])
            self.assertEqual(sha256(path), source_hashes[file["role"]])
            self.assertEqual(file["sha256"], source_hashes[file["role"]])
            saved[file["role"]] = (path, sha256(path), path.stat().st_mtime_ns)
        resources = {f"/edge-page-{index:02d}.png" for index in range(1, 9)}
        counts_before = Counter(row["path"] for row in call_log(self) if row["path"] in resources)
        self.assertEqual(counts_before, Counter({resource: 1 for resource in resources}))
        failed_receipt_hash = sha256(failed["receipt"])

        self.respond(self.gallery_fixture(self.eight_pages))
        recovered = self.rows("download", "--resume", failed["receipt"], timeout=120)[0]
        self.assertEqual(recovered["status"], "completed")
        self.assertTrue(recovered["completeness"]["range_complete"])
        self.assertEqual(recovered["statistics"]["reused_files"], 7)
        item = recovered["items"][0]
        self.assertEqual(item["delivery_mode"], "image_composition")
        self.assertEqual(len(item["pages"]), 8)
        self.assertEqual(len(item["files"]), 9)
        for file in (file for file in item["files"] if file["role"] != "composition"):
            self.assertEqual(sha256(file["path"]), source_hashes[file["role"]])
            self.assertEqual(file["sha256"], source_hashes[file["role"]])
            if file["role"] in saved:
                path, digest, modified = saved[file["role"]]
                self.assertTrue(file["reused"])
                self.assertEqual(Path(file["path"]), path)
                self.assertEqual((sha256(path), path.stat().st_mtime_ns), (digest, modified))
            else:
                self.assertEqual(file["role"], f"page-{missing_index:03d}")
                self.assertFalse(file["reused"])
        counts_after = Counter(row["path"] for row in call_log(self) if row["path"] in resources)
        self.assertEqual(counts_after - counts_before, Counter({missing_resource: 1}))
        self.assertEqual(sum(counts_after.values()), 9, "七张成功素材不得再次访问网络")
        self.assertEqual(sha256(failed["receipt"]), failed_receipt_hash, "恢复不得覆盖旧失败回执")
        self.assertAlmostEqual(float(self.probe(item["video"]["path"])["format"]["duration"]), 24, delta=0.1)

    def test_long_audio_trim_and_static_mixed_aspects_keep_all_edge_markers(self):
        music = self.home / "十七秒原音乐.m4a"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i",
                        "sine=frequency=440:sample_rate=48000", "-t", "17", "-c:a", "aac", str(music)],
                       check=True, capture_output=True, timeout=30)
        fixtures = self.gallery_fixture(self.marked_pages)
        fixtures[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]["music"] = {
            "duration": 17, "play_url": {"url_list": ["https://media.example.test/long-music.m4a"]}}
        fixtures["/long-music.m4a"] = {"media_file": str(music), "headers": {"Content-Type": "audio/mp4"}}
        self.respond(fixtures)
        item = self.rows("download", ID, "--directory", str(self.home / "横竖补边"), timeout=120)[0]["items"][0]
        self.assertEqual(item["delivery_mode"], "image_composition")
        video = item["video"]
        self.assertEqual(video["music_policy"], "trim")
        self.assertEqual(video["page_durations"], [3, 3, 3])
        self.assertTrue(video["has_audio"])
        movie = Path(video["path"])
        probe = self.probe(movie)
        streams = {stream["codec_type"]: stream for stream in probe["streams"]}
        self.assertEqual((streams["video"]["width"], streams["video"]["height"]), (128, 128))
        self.assertEqual(streams["video"]["sample_aspect_ratio"], "1:1")
        self.assertAlmostEqual(float(probe["format"]["duration"]), 9, delta=0.1)
        self.assertAlmostEqual(float(streams["video"]["duration"]), 9, delta=0.1)
        self.assertAlmostEqual(float(streams["audio"]["duration"]), 9, delta=0.1)
        self.assertAlmostEqual(float(self.probe(music)["format"]["duration"]), 17, delta=0.1)
        for file in item["files"]:
            if file["role"] == "music":
                self.assertEqual(sha256(file["path"]), sha256(music), "裁切仅作用于成片，不能破坏原音乐")
            elif file["role"].startswith("page-"):
                index = int(file["role"].split("-")[1]) - 1
                self.assertEqual(sha256(file["path"]), sha256(self.marked_pages[index][0]))

        red, blue, green, yellow = (255, 0, 0), (0, 0, 255), (0, 255, 0), (255, 255, 0)
        black, white = (0, 0, 0), (255, 255, 255)
        # 首张方图固定 128×128 画布；横图上下补黑，竖图左右补黑，四条原边均须保留。
        plans = [
            (0, [(64, 8, red), (64, 120, blue), (8, 64, green), (120, 64, yellow), (64, 64, white)]),
            (3, [(64, 37, red), (64, 90, blue), (5, 64, green), (122, 64, yellow),
                 (64, 8, black), (64, 120, black), (64, 64, white)]),
            (6, [(64, 5, red), (64, 122, blue), (37, 64, green), (90, 64, yellow),
                 (8, 64, black), (120, 64, black), (64, 64, white)]),
        ]
        for start, samples in plans:
            with self.subTest(page=start // 3 + 1):
                early, late = self.frame(movie, start + 0.4), self.frame(movie, start + 2.4)
                self.assertLess(sum(abs(a-b) for a, b in zip(early, late)) / len(early), 2,
                                "静态页不能出现平移、缩放或过渡效果")
                for frame in (early, late):
                    for x, y, expected in samples:
                        offset = (y * 128 + x) * 3
                        actual = tuple(frame[offset:offset+3])
                        self.assertTrue(all(abs(a-b) <= 40 for a, b in zip(actual, expected)),
                                        f"页面 {start//3+1} 像素 {(x, y)} 为 {actual}，期望 {expected}；不可裁边/拉伸")
        audio_tail = subprocess.check_output(
            ["ffmpeg", "-v", "error", "-nostdin", "-ss", "8.5", "-i", str(movie), "-t", "0.25",
             "-vn", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], timeout=30)
        samples = struct.unpack(f"<{len(audio_tail)//2}h", audio_tail)
        self.assertGreater(len(samples), 10000, "成片末尾仍须有实际音轨")
        self.assertGreater(sum(value * value for value in samples) / len(samples), 128 ** 2,
                           "不可用静音伪装已裁切的原音乐")

    def test_a20_206_resume_and_changed_etag_restart_within_one_cli(self):
        size, offset = 3 * 1024 * 1024, 2 * 1024 * 1024
        old, changed = self.home / "version-1.mp4", self.home / "version-2.mp4"
        # 合法 BMFF free box；两版同长度，前缀和尾部不同，混接必然无法通过 SHA-256。
        prefix = self.movie.read_bytes() + struct.pack(">I", size + 8) + b"free"
        old.write_bytes(prefix + b"\0" * size)
        changed.write_bytes(prefix + b"\x5d" * size)
        self.assertEqual(old.stat().st_size, changed.stat().st_size)
        self.assertNotEqual(old.read_bytes()[:offset], changed.read_bytes()[:offset])
        resource = f"/{ID}.mp4"
        for changed_etag in (False, True):
            with self.subTest(changed_etag=changed_etag):
                self.rows("config", "--set", '{"retry":0}')
                fixtures = self.fixture(media=old)
                fixtures[resource]["fail_after"] = offset
                fixtures[resource]["headers"]["ETag"] = '"version-1"'
                self.respond(fixtures)
                output = self.home / ("etag变化" if changed_etag else "正常206")
                before_receipts, before_calls = receipt_paths(self), len(call_log(self))
                self.cli("download", ID, "--directory", str(output), expected=1, timeout=120)
                failed = new_receipt(self, before_receipts)
                self.assertEqual(failed["items"][0]["error"]["code"], "MEDIA_NETWORK")
                parts = list((output / ".douyin-state").glob("*.part"))
                self.assertEqual(len(parts), 1)
                self.assertEqual(parts[0].read_bytes(), old.read_bytes()[:offset])

                source = changed if changed_etag else old
                fixtures = self.fixture(media=source)
                fixtures[resource]["headers"]["ETag"] = '"version-2"' if changed_etag else '"version-1"'
                self.respond(fixtures)
                # 只调用一次恢复 CLI；变化分支允许一次受控 HTTP 重试，不做第二次人工恢复。
                if changed_etag:
                    self.rows("config", "--set", '{"retry":1}')
                recovered = self.rows("download", "--resume", failed["receipt"], timeout=120)[0]
                self.assertEqual(recovered["status"], "completed")
                self.assertTrue(recovered["completeness"]["range_complete"])
                file = recovered["items"][0]["files"][0]
                self.assertFalse(file["reused"])
                self.assertEqual(sha256(file["path"]), sha256(source))
                self.assertEqual(file["sha256"], sha256(source))
                ranges = [row["range"] for row in call_log(self)[before_calls:] if row["path"] == resource]
                self.assertEqual(ranges, ["bytes=0-", f"bytes={offset}-"] + (["bytes=0-"] if changed_etag else []))
                self.assertFalse(list((output / ".douyin-state").glob("*.part")))
                self.assertFalse(list((output / ".douyin-state").glob("*.transfer.json")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
