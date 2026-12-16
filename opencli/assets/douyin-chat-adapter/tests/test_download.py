import hashlib
import json
from pathlib import Path
import subprocess
import unittest

from test_content import HttpCase

ID = "7660000000000000001"


class MediaCase(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.movie = cls.base / "original.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=96x128:rate=30",
                        "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(cls.movie)],
                       check=True, capture_output=True)

    def fixture(self, identity=ID, *, media=None):
        return {f"/aweme/v1/web/aweme/detail/|{identity}|0": {"status_code": 0, "aweme_detail": {
            "aweme_id": identity, "desc": "相同标题", "create_time": 1700000000,
            "author": {"nickname": "作者", "sec_uid": "MS4wLjABAAAA_user", "uid": "123"},
            "video": {"duration": 1000, "width": 96, "height": 128,
                      "play_addr": {"url_list": [f"https://media.example.test/{identity}.mp4"]}}}},
                f"/{identity}.mp4": {"media_file": str(media or self.movie), "headers": {"Content-Type": "video/mp4"}}}

class DownloadTests(MediaCase):
    def test_v2_detail_output_can_feed_download_stdin(self):
        self.respond(self.fixture())
        detail = self.cli("video-detail", ID)
        result = self.rows("download", "--input", "-", "--directory", str(self.home / "from-json"), input=detail.stdout)[0]
        self.assertEqual(result["selected_ids"], [ID])
        self.assertEqual(result["statistics"]["completed"], 1)

    def test_v2_selection_report_can_feed_download_file(self):
        user = "MS4wLjABAAAA_user"
        fixtures = self.fixture()
        item = fixtures[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        fixtures[f"/aweme/v1/web/aweme/post/|{user}|0"] = {"aweme_list": [item], "max_cursor": 1, "has_more": 0}
        self.respond(fixtures)
        listing = self.cli("user-works", user, "--limit", "1")
        source = self.home / "works.json"
        source.write_text(listing.stdout, encoding="utf-8")
        result = self.rows("download", "--input", str(source), "--directory", str(self.home / "from-report"))[0]
        self.assertEqual(result["selected_ids"], [ID])
        self.assertEqual(result["statistics"]["completed"], 1)
        self.assertEqual(source.read_text(encoding="utf-8"), listing.stdout)

    def test_failed_or_incomplete_v2_input_does_not_request_media(self):
        for value in (
            {"ok": False, "data": [{"aweme_id": ID}], "error": {"code": "PAGE_BUDGET"}},
            {"ok": "true", "data": [{"aweme_id": ID}]},
            {"ok": True, "data": [{"items": [{"aweme_id": ID}], "completeness": {"range_complete": False}}]},
        ):
            with self.subTest(value=value):
                self.cli("download", "--input", "-", input=json.dumps(value), expected=2)
                self.assertFalse(self.calls.exists())

    def recover_user_selection(self, *, network_failure=False):
        other = "7660000000000000002"
        user = "MS4wLjABAAAA_user"
        endpoint = "/aweme/v1/web/aweme/post/"
        fixtures = self.fixture() | self.fixture(other)
        first = fixtures[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        second = fixtures[f"/aweme/v1/web/aweme/detail/|{other}|0"]["aweme_detail"]
        fixtures[f"{endpoint}|{user}|0"] = {"aweme_list": [first], "max_cursor": 4, "has_more": 1}
        final_page = {"aweme_list": [second], "max_cursor": 5, "has_more": 0}
        fixtures[f"{endpoint}|{user}|4"] = {"http_status": 500} if network_failure else final_page
        self.respond(fixtures)
        self.rows("config", "--set", '{"retry":0}')
        output = self.home / "范围恢复"
        result = self.cli("download", "--user", user, "--all", "--max-pages", "2" if network_failure else "1",
                          "--directory", str(output), expected=1)
        reports = [json.loads(path.read_text()) for path in (self.config_dir / "data/douyin/tasks").glob("*/receipt.json")]
        parent = next(row for row in reports if row["operation"] == "download")
        self.assertIn(Path(parent["receipt"]).parent.name, self.error_text(result))
        self.assertTrue(Path(parent["selection_receipt"]).is_file())
        self.assertFalse(list(output.glob("*/*.mp4")))
        before = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertTrue(all(row["path"] == endpoint for row in before))
        fixtures[f"{endpoint}|{user}|4"] = final_page
        self.respond(fixtures)
        resumed = self.rows("download", "--resume", parent["receipt"], "--max-pages", "1")[0]
        self.assertEqual(resumed["selected_ids"], [ID, other])
        self.assertEqual(resumed["statistics"]["completed"], 2)
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual([row["cursor"] for row in calls if row["path"] == endpoint], ["0", "4", "4"] if network_failure else ["0", "4"])

    def test_selection_budget_failure_resumes_before_downloading(self):
        self.recover_user_selection()

    def test_selection_network_failure_resumes_server_cursor(self):
        self.recover_user_selection(network_failure=True)

    def test_batch_captcha_stops_before_requesting_another_work(self):
        from cli_case import ROOT
        other = "7660000000000000002"
        fixtures = self.fixture(other)
        fixtures[f"/aweme/v1/web/aweme/detail/|{ID}|0"] = {"http_status": 403, "text": "Signature Not Found"}
        fixtures["browser_challenge"] = "captcha"
        self.respond(fixtures)
        self.env["NODE_OPTIONS"] = '--no-warnings --experimental-loader ' + str(ROOT / "tests/network_hook/page-loader.mjs")
        self.cli("download", "--input", "-", input=json.dumps([ID, other]), expected=77)
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual([row["target"] for row in calls], [ID])
        receipt = json.loads(next((self.config_dir / "data/douyin/tasks").glob("*/receipt.json")).read_text())
        self.assertEqual([item["status"] for item in receipt["items"]], ["failed", "not_started"])

    def test_single_download_is_decoded_and_repeated_job_reuses_file(self):
        self.respond(self.fixture())
        output = self.home / "下载 outputs"
        first = self.rows("download", ID, "--directory", str(output))[0]
        item = first["items"][0]
        self.assertEqual(item["status"], "completed")
        path = Path(item["files"][0]["path"])
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), hashlib.sha256(self.movie.read_bytes()).hexdigest())
        second = self.rows("download", ID, "--directory", str(output))[0]
        self.assertTrue(second["items"][0]["files"][0]["reused"])
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual(sum(row["path"] == f"/{ID}.mp4" for row in calls), 1)

    def test_partial_batch_keeps_success_and_recovery_only_retries_failed(self):
        other = "7660000000000000002"
        fixtures = self.fixture() | {f"/aweme/v1/web/aweme/detail/|{other}|0": {"http_status": 404}}
        self.respond(fixtures)
        output = self.home / "out"
        data = json.dumps([ID, other, ID])
        self.cli("download", "--input", "-", "--directory", str(output), input=data, expected=1)
        receipt = next((self.config_dir / "data/douyin/tasks").glob("*/receipt.json"))
        report = json.loads(receipt.read_text())
        self.assertEqual(report["statistics"]["completed"], 1)
        self.assertEqual(report["statistics"]["failed"], 1)
        saved = Path(report["items"][0]["files"][0]["path"])
        self.assertTrue(saved.is_file())
        self.respond(self.fixture() | self.fixture(other))
        resumed = self.rows("download", "--resume", str(receipt))[0]
        self.assertEqual(resumed["statistics"]["completed"], 2)
        self.assertEqual(resumed["statistics"]["reused_files"], 1)
        self.assertTrue(saved.is_file())

    def test_missing_file_is_restored_and_modified_file_is_preserved(self):
        self.respond(self.fixture())
        output = self.home / "out"
        first = self.rows("download", ID, "--directory", str(output))[0]
        path = Path(first["items"][0]["files"][0]["path"])
        path.unlink()
        restored = self.rows("download", ID, "--directory", str(output))[0]
        self.assertFalse(restored["items"][0]["files"][0]["reused"])
        path = Path(restored["items"][0]["files"][0]["path"])
        path.write_bytes(b"user-edited")
        repaired = self.rows("download", ID, "--directory", str(output))[0]
        self.assertEqual(path.read_bytes(), b"user-edited")
        self.assertNotEqual(repaired["items"][0]["files"][0]["path"], str(path))

    def test_preview_creates_no_media_and_second_library_is_populated(self):
        self.respond(self.fixture())
        output = self.home / "preview"
        result = self.rows("download", ID, "--directory", str(output), "--preview")[0]
        self.assertEqual(result["status"], "preview")
        self.assertFalse(output.exists())
        for name in ("library-one", "library-two"):
            result = self.rows("download", ID, "--directory", str(self.home/name))[0]
            self.assertTrue(Path(result["items"][0]["files"][0]["path"]).is_file())

    def test_truncated_media_and_audio_disguised_as_video_fail(self):
        fixture = self.fixture()
        fixture[f"/{ID}.mp4"]["length_override"] = 999999
        self.respond(fixture)
        self.rows("config", "--set", '{"retry":0}')
        self.cli("download", ID, "--directory", str(self.home/"out"), expected=1)
        self.assertFalse(list((self.home/"out").glob("*/*.mp4")))
        self.respond({**self.fixture(), f"/{ID}.mp4": {"http_status": 200, "text": "<html>blocked</html>"}})
        self.cli("download", ID, "--directory", str(self.home/"html"), expected=1)

    def test_interrupted_transfer_resumes_even_when_server_ignores_range(self):
        import struct
        large = self.home / "large.mp4"
        large.write_bytes(self.movie.read_bytes() + struct.pack('>I', 3 * 1024 * 1024 + 8) + b'free' + b'\0' * (3 * 1024 * 1024))
        fixture = self.fixture(media=large)
        fixture[f"/{ID}.mp4"].update(fail_after=2 * 1024 * 1024)
        fixture[f"/{ID}.mp4"]["headers"]["ETag"] = "version-1"
        self.respond(fixture)
        self.rows("config", "--set", '{"retry":0}')
        output = self.home/"resume"
        self.cli("download", ID, "--directory", str(output), expected=1)
        self.assertEqual(next((output/".douyin-state").glob("*.part")).stat().st_size, 2 * 1024 * 1024)
        fixture[f"/{ID}.mp4"].pop("fail_after")
        fixture[f"/{ID}.mp4"]["ignore_range"] = True
        self.respond(fixture)
        result = self.rows("download", ID, "--directory", str(output))[0]
        actual = Path(result["items"][0]["files"][0]["path"])
        self.assertEqual(actual.read_bytes(), large.read_bytes())
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertIn('bytes=2097152-', [row.get('range') for row in calls])

    def test_higher_quality_is_not_silently_replaced_by_cached_fallback(self):
        fixture = self.fixture()
        detail = fixture[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        detail["video"]["bit_rate"] = [{"FPS": 30, "bit_rate": 1000, "gear_name": "high",
            "play_addr": {"width": 192, "height": 256, "url_list": ["https://media.example.test/high.mp4"]}}]
        fixture["/high.mp4"] = {"http_status": 404}
        self.respond(fixture)
        self.rows("config", "--set", '{"retry":0}')
        output = self.home/"quality"
        first = self.rows("download", ID, "--directory", str(output))[0]
        self.assertEqual(first["items"][0]["files"][0]["quality"], "available")
        fixture["/high.mp4"] = {"media_file": str(self.movie), "headers": {"Content-Type": "video/mp4"}}
        self.respond(fixture)
        second = self.rows("download", ID, "--directory", str(output))[0]
        self.assertEqual(second["items"][0]["files"][0]["quality"], "high")
        self.assertFalse(second["items"][0]["files"][0]["reused"])

    def test_expired_candidate_is_refreshed_despite_later_failure(self):
        fixture = self.fixture()
        raw = fixture[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        raw["video"]["play_addr"]["url_list"].append("https://media.example.test/fails.mp4")
        fixture[f"/{ID}.mp4"] = {"http_status": 403}
        fixture["/fails.mp4"] = {"http_status": 500}
        self.respond(fixture)
        self.rows("config", "--set", '{"retry":0}')
        self.cli("download", ID, "--directory", str(self.home/"expired"), expected=1)
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual(sum(r["path"]=="/aweme/v1/web/aweme/detail/" for r in calls), 2)

    def test_416_and_invalid_content_range_restart_only_owned_partial(self):
        import struct
        large=self.home/"range-source.mp4"
        large.write_bytes(self.movie.read_bytes()+struct.pack('>I',3*1024*1024+8)+b'free'+b'R'*(3*1024*1024))
        for option,value in (("range_status",416),("bad_content_range","bytes 1-2/100")):
            with self.subTest(response=option):
                self.rows("config","--set",'{"retry":0}')
                fixture=self.fixture(media=large)
                fixture[f"/{ID}.mp4"]["headers"]["ETag"]='"range-test"'
                fixture[f"/{ID}.mp4"]["fail_after"]=2*1024*1024
                self.respond(fixture)
                output=self.home/option
                self.cli("download",ID,"--directory",str(output),expected=1)
                fixture[f"/{ID}.mp4"].pop("fail_after")
                fixture[f"/{ID}.mp4"][option]=value
                self.respond(fixture)
                self.rows("config","--set",'{"retry":1}')
                result=self.rows("download",ID,"--directory",str(output))[0]
                self.assertEqual(Path(result["items"][0]["files"][0]["path"]).read_bytes(),large.read_bytes())
                self.assertFalse(list((output/".douyin-state").glob("*.part")))

    def test_audio_bytes_under_video_url_are_not_saved_as_video(self):
        audio=self.home/"not-video.mp3"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=440:sample_rate=48000",
                        "-t","0.5",str(audio)],check=True,capture_output=True)
        fixture=self.fixture(media=audio)
        fixture[f"/{ID}.mp4"]["headers"]["Content-Type"]="audio/mpeg"
        self.respond(fixture)
        self.rows("config","--set",'{"retry":0}')
        output=self.home/"audio-instead-of-video"
        self.cli("download",ID,"--directory",str(output),expected=1)
        self.assertFalse(list(output.glob("*/*.mp4")))
        report=json.loads(next((self.config_dir/"data/douyin/tasks").glob("*/receipt.json")).read_text())
        self.assertEqual(report["items"][0]["error"]["code"],"MEDIA_INVALID")

    def test_interrupt_returns_130_and_persists_recoverable_receipt(self):
        import os
        import signal
        import time
        fixtures=self.fixture()
        fixtures[f"/{ID}.mp4"]["delay"]=30
        self.respond(fixtures)
        output=self.home/"interrupt"
        command=[self.opencli,"douyin","download",ID,"--directory",str(output),"-f","json"]
        child=subprocess.Popen(command,env=self.env,cwd=self.home,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                calls=[json.loads(line) for line in self.calls.read_text().splitlines()] if self.calls.exists() else []
                if any(r["path"]==f"/{ID}.mp4" for r in calls):
                    break
                if child.poll() is not None:
                    self.fail("下载进程在测试中断前已退出")
                time.sleep(0.1)
            else:
                self.fail("下载未开始，不能伪装中断测试通过")
            child.send_signal(signal.SIGINT)
            stdout,stderr=child.communicate(timeout=10)
            self.assertEqual(child.returncode,130,stdout+stderr)
            deadline=time.monotonic()+5
            report={}
            while time.monotonic()<deadline:
                paths=list((self.config_dir/"data/douyin/tasks").glob("*/receipt.json"))
                report=json.loads(paths[0].read_text()) if paths else {}
                if report.get("status")=="interrupted":break
                time.sleep(0.1)
            self.assertEqual(report.get("status"),"interrupted")
            self.assertFalse(list(output.glob("*/*.mp4")))
            fixtures[f"/{ID}.mp4"].pop("delay")
            self.respond(fixtures)
            resumed=self.rows("download","--resume",report["receipt"])[0]
            self.assertEqual(resumed["status"],"completed")
        finally:
            if child.poll() is None:
                child.kill();child.communicate()

    def test_parallel_jobs_share_one_valid_media(self):
        from concurrent.futures import ThreadPoolExecutor
        fixture = self.fixture()
        fixture[f"/{ID}.mp4"]["delay"] = 1
        self.respond(fixture)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.rows("download", ID, "--directory", str(self.home/"parallel"))[0], range(2)))
        files = [r["items"][0]["files"][0] for r in results]
        self.assertEqual(sum(bool(f["reused"]) for f in files), 1)
        self.assertEqual(files[0]["path"], files[1]["path"])
        self.assertEqual(Path(files[0]["path"]).read_bytes(), self.movie.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
