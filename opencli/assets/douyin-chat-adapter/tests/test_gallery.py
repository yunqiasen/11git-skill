import json
from pathlib import Path
import subprocess
import unittest

from test_download import MediaCase, ID


class GalleryTests(MediaCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pictures = []
        for index, color in enumerate(("red", "green", "blue")):
            path = cls.base / f"image{index}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s=96x128",
                            "-frames:v", "1", str(path)], check=True, capture_output=True)
            cls.pictures.append(path)

    def gallery(self):
        result = self.fixture()
        raw = result[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        raw["aweme_type"] = 68
        raw["images"] = [{"width": 96, "height": 128, "url_list": [f"https://media.example.test/p{index}.png"]} for index in range(3)]
        raw.pop("video")
        for index, path in enumerate(self.pictures):
            result[f"/p{index}.png"] = {"media_file": str(path), "headers": {"Content-Type": "image/png"}}
        return result

    def probe(self, path):
        return json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]))

    def frame(self, path, time):
        return subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(time), "-i", str(path),
                                        "-frames:v", "1", "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])

    def test_three_images_form_nine_second_ordered_video_without_effects(self):
        self.respond(self.gallery())
        report = self.rows("download", ID, "--directory", str(self.home/"gallery"))[0]
        item = report["items"][0]
        self.assertEqual(item["delivery_mode"], "image_composition")
        movie = Path(item["video"]["path"])
        probe = self.probe(movie)
        self.assertAlmostEqual(float(probe["format"]["duration"]), 9, delta=0.1)
        red, green, blue = (self.frame(movie, second) for second in (1, 4, 7))
        self.assertGreater(red[0], red[1] + 70)
        self.assertGreater(green[1], green[0] + 50)
        self.assertGreater(blue[2], blue[0] + 70)
        self.assertEqual(self.frame(movie, 0.5), self.frame(movie, 2.5))
        self.assertEqual(len(item["files"]), 4)

    def test_music_loops_and_changing_duration_reuses_source_images(self):
        audio = self.home/"music.m4a"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                        "-t", "1", "-c:a", "aac", str(audio)], check=True, capture_output=True)
        fixtures = self.gallery()
        fixtures[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]["music"] = {"duration":1,"play_url":{"url_list":["https://media.example.test/music.m4a"]}}
        fixtures["/music.m4a"] = {"media_file":str(audio),"headers":{"Content-Type":"audio/mp4"}}
        self.respond(fixtures)
        output = self.home/"music-gallery"
        first = self.rows("download", ID, "--directory", str(output))[0]["items"][0]
        self.assertEqual(first["video"]["music_policy"], "loop")
        self.assertTrue(first["video"]["has_audio"])
        second = self.rows("download", ID, "--directory", str(output), "--image-seconds", "1")[0]["items"][0]
        self.assertAlmostEqual(second["video"]["duration"], 3, delta=0.1)
        self.assertTrue(all(f["reused"] for f in second["files"] if f["role"]!="composition"))
        self.assertNotEqual(first["video"]["path"], second["video"]["path"])
        third = self.rows("download", ID, "--directory", str(output), "--image-seconds", "1")[0]["items"][0]
        self.assertTrue(third["video"]["reused"])

    def test_dynamic_page_retains_motion_and_static_page_follows(self):
        fixtures = self.gallery()
        raw = fixtures[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        raw["images"] = [raw["images"][0], raw["images"][2]]
        raw["images"][0]["video"] = {"duration":1000,"play_addr":{"url_list":["https://media.example.test/dynamic.mp4"]}}
        fixtures["/dynamic.mp4"] = {"media_file":str(self.movie),"headers":{"Content-Type":"video/mp4"}}
        self.respond(fixtures)
        item = self.rows("download", ID, "--directory", str(self.home/"dynamic"))[0]["items"][0]
        self.assertEqual([p["kind"] for p in item["pages"]], ["dynamic", "image"])
        self.assertAlmostEqual(item["video"]["duration"], 4, delta=0.1)
        path = item["video"]["path"]
        def full_frame(second):
            return subprocess.check_output(["ffmpeg","-v","error","-ss",str(second),"-i",path,"-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"])
        self.assertNotEqual(full_frame(0.1), full_frame(0.8))
        self.assertGreater(self.frame(path,2)[2], 150)

    def test_missing_page_or_declared_music_never_reports_complete(self):
        fixtures = self.gallery()
        fixtures["/p1.png"] = {"http_status":404}
        self.respond(fixtures)
        self.rows("config","--set",'{"retry":0}')
        self.cli("download",ID,"--directory",str(self.home/"missing"),expected=1)
        receipts = list((self.config_dir/"data/douyin/tasks").glob("*/receipt.json"))
        report = json.loads(receipts[0].read_text())
        self.assertEqual(len(report["items"][0]["files"]), 2)
        self.assertFalse(list((self.home/"missing").glob("*/*composition*.mp4")))
        fixtures = self.gallery()
        fixtures[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]["music"] = {"play_url":{"url_list":["https://media.example.test/bad.mp3"]}}
        fixtures["/bad.mp3"] = {"http_status":404}
        self.respond(fixtures)
        self.cli("download",ID,"--directory",str(self.home/"music-failed"),expected=1)

    def test_composition_tool_failure_preserves_sources_and_can_recover(self):
        import shutil
        from cli_case import PYTHON
        wrapper=self.home/"ffmpeg-fails-on-concat"
        real=shutil.which("ffmpeg")
        wrapper.write_text(f'#!{PYTHON}\nimport os,sys\nif "concat" in sys.argv: sys.exit(1)\nos.execv({real!r},[{real!r},*sys.argv[1:]])\n',encoding="utf-8")
        wrapper.chmod(0o755)
        self.respond(self.gallery())
        self.rows("config","--set",json.dumps({"ffmpeg":str(wrapper),"retry":0}))
        output=self.home/"compose-failure"
        self.cli("download",ID,"--directory",str(output),expected=1)
        report=json.loads(next((self.config_dir/"data/douyin/tasks").glob("*/receipt.json")).read_text())
        self.assertEqual(report["items"][0]["error"]["code"],"COMPOSE_FAILED")
        self.assertEqual(len(report["items"][0]["files"]),3)
        before=[(f["path"],Path(f["path"]).read_bytes()) for f in report["items"][0]["files"]]
        self.rows("config","--set",json.dumps({"ffmpeg":real}))
        result=self.rows("download","--resume",report["receipt"])[0]
        self.assertEqual(result["status"],"completed")
        self.assertEqual(result["statistics"]["reused_files"],3)
        for path,content in before:self.assertEqual(Path(path).read_bytes(),content)

    def test_animated_image_keeps_its_own_motion_in_composition(self):
        animated=self.home/"animated.gif"
        subprocess.run(["ffmpeg","-v","error","-i",str(self.movie),"-vf","fps=10",str(animated)],check=True,capture_output=True)
        fixture=self.gallery()
        raw=fixture[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        raw["images"]=raw["images"][:2]
        raw["images"][0]["url_list"]=["https://media.example.test/animated.gif"]
        fixture["/animated.gif"]={"media_file":str(animated),"headers":{"Content-Type":"image/gif"}}
        self.respond(fixture)
        result=self.rows("download",ID,"--directory",str(self.home/"gif-gallery"))[0]["items"][0]
        self.assertEqual(result["pages"][0]["kind"],"dynamic")
        self.assertAlmostEqual(result["video"]["duration"],4,delta=0.1)
        def frame(at):
            return subprocess.check_output(["ffmpeg","-v","error","-ss",str(at),"-i",result["video"]["path"],"-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"])
        self.assertNotEqual(frame(0.1),frame(0.8))

    def test_without_music_retains_original_clip_audio_and_silence_for_image(self):
        from array import array
        audible=self.home/"original-audio.mp4"
        subprocess.run(["ffmpeg","-v","error","-i",str(self.movie),"-f","lavfi","-i","sine=frequency=660:sample_rate=48000",
                        "-t","1","-c:v","copy","-c:a","aac",str(audible)],check=True,capture_output=True)
        fixture=self.gallery()
        raw=fixture[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        raw["images"]=raw["images"][:2]
        raw["images"][0]["video"]={"play_addr":{"url_list":["https://media.example.test/audible.mp4"]}}
        raw["music"]={"play_url":{"url_list":["https://media.example.test/disabled.mp3"]}}
        fixture["/audible.mp4"]={"media_file":str(audible),"headers":{"Content-Type":"video/mp4"}}
        self.respond(fixture)
        result=self.rows("download",ID,"--directory",str(self.home/"sound"),"--music","false")[0]
        movie=result["items"][0]["video"]["path"]
        def energy(at):
            buffer=subprocess.check_output(["ffmpeg","-v","error","-ss",str(at),"-i",movie,"-t","0.2","-vn","-ac","1","-ar","48000","-f","s16le","-"])
            values=array('h');values.frombytes(buffer)
            return sum(v*v for v in values)/len(values)
        self.assertGreater(energy(0.3),10000)
        self.assertLess(energy(2),10)
        calls=[json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertFalse(any(c["path"]=="/disabled.mp3" for c in calls))
        resumed=self.rows("download","--resume",result["receipt"])[0]
        self.assertTrue(resumed["items"][0]["video"]["reused"])

    def test_non_square_pixels_preserve_display_aspect_ratio(self):
        anamorphic = self.home/"wide-pixels.mp4"
        subprocess.run(["ffmpeg","-v","error","-i",str(self.movie),"-vf","setsar=2","-c:v","libx264",str(anamorphic)],check=True,capture_output=True)
        fixtures = self.gallery()
        raw = fixtures[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        raw["images"] = [raw["images"][0]]
        raw["images"][0]["video"] = {"play_addr":{"url_list":["https://media.example.test/anamorphic.mp4"]}}
        fixtures["/anamorphic.mp4"] = {"media_file":str(anamorphic),"headers":{"Content-Type":"video/mp4"}}
        self.respond(fixtures)
        item = self.rows("download",ID,"--directory",str(self.home/"sar"))[0]["items"][0]
        stream = self.probe(item["video"]["path"])["streams"][0]
        self.assertEqual((stream["width"],stream["height"]),(192,128))
        self.assertEqual(stream["sample_aspect_ratio"],"1:1")

    def test_confirmed_whole_video_is_saved_without_reencoding(self):
        fixtures = self.gallery()
        raw = fixtures[f"/aweme/v1/web/aweme/detail/|{ID}|0"]["aweme_detail"]
        raw["image_video"] = {"play_addr":{"url_list":[f"https://media.example.test/{ID}.mp4"]}}
        self.respond(fixtures)
        item = self.rows("download",ID,"--directory",str(self.home/"whole"))[0]["items"][0]
        self.assertEqual(item["delivery_mode"],"source_video")
        self.assertEqual(Path(item["files"][0]["path"]).read_bytes(),self.movie.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
