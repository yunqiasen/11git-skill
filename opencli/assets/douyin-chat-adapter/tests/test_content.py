import json
from pathlib import Path
import unittest

from cli_case import CliCase, ROOT


class HttpCase(CliCase):
    def setUp(self):
        super().setUp()
        self.responses = self.home / "responses.json"
        self.calls = self.home / "http-calls.jsonl"
        self.env["PYTHONPATH"] = str(ROOT / "tests/network_hook")
        self.env["DOUYIN_TEST_RESPONSES"] = str(self.responses)
        self.env["DOUYIN_TEST_CALLS"] = str(self.calls)
        self.responses.write_text("{}")
        auth = self.config_dir / "credentials/douyin.json"
        auth.parent.mkdir(parents=True, exist_ok=True)
        auth.write_text('{"cookie":"sessionid=fixture-only"}', encoding="utf-8")

    def respond(self, entries):
        self.responses.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")

class ContentTests(HttpCase):
    def test_home_relative_credentials_do_not_switch_browser_backend(self):
        private = self.home / "私有 配置" / "douyin.json"
        private.parent.mkdir()
        private.write_text('{"cookie":"sessionid=fixture-only"}', encoding="utf-8")
        self.rows("config", "--set", '{"credentials_file":"~/私有 配置/douyin.json"}')
        self.respond({"/aweme/v1/web/comment/list/": {"comments": [], "cursor": 0, "has_more": 0}})
        self.env["NODE_OPTIONS"] = '--no-warnings --experimental-loader ' + str(ROOT / "tests/network_hook/page-loader.mjs")
        rows = self.rows("comments", "7665730590709148852")
        self.assertEqual(rows, [])
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual([row["path"] for row in calls], ["/aweme/v1/web/comment/list/"])

    def test_user_info_uses_bundled_core_and_preserves_unknown_fields(self):
        self.respond({"/aweme/v1/web/user/profile/other/": {"status_code": 0, "user": {
            "sec_uid": "MS4wLjABAAAA_user", "uid": "123", "nickname": "测试用户",
            "signature": "说明", "follower_count": 12, "aweme_count": 65,
        }}})
        user = self.rows("user-info", "https://www.douyin.com/user/MS4wLjABAAAA_user")[0]
        self.assertEqual(user["nickname"], "测试用户")
        self.assertEqual(user["follower_count"], 12)
        self.assertEqual(user["aweme_count"], 65)
        self.assertIsNone(user["following_count"])
        self.assertEqual(user["source"], "tiktokdownloader")
        self.assertFalse((self.config_dir / "clis/douyin/_engine/vendor/tiktokdownloader/Volume").exists())
        self.assertFalse((self.config_dir / "data/douyin/downloads").exists())

    def test_detail_preserves_image_motion_music_and_original_columns(self):
        self.respond({"/aweme/v1/web/aweme/detail/": {"status_code": 0, "aweme_detail": {
            "aweme_id": "7654554839217946228", "aweme_type": 68, "desc": "图文",
            "create_time": 1700000000, "author": {"nickname": "作者", "sec_uid": "MS4wLjABAAAA_user", "uid": "123"},
            "images": [{"width": 720, "height": 960, "url_list": ["https://p3.douyinpic.com/image.webp"],
                        "video": {"play_addr": {"url_list": ["https://v.douyinvod.com/live.mp4"]}}}],
            "music": {"duration": 29, "play_url": {"url_list": ["https://sf.douyincdn.com/music.mp3"]}},
            "statistics": {"digg_count": 8},
        }}})
        row = self.rows("video-detail", "https://www.douyin.com/note/7654554839217946228")[0]
        self.assertEqual(row["images"][0]["video_urls"], ["https://v.douyinvod.com/live.mp4"])
        self.assertEqual(row["music_duration"], 29)
        self.assertEqual(row["author"], "作者")
        self.assertEqual(row["digg_count"], 8)
        self.assertEqual(row["media"][0]["kind"], "dynamic")
        self.assertIn("/note/", row["url"])
        self.assertEqual(row["source"], "tiktokdownloader")

    def test_authentication_error_is_not_an_empty_result(self):
        self.respond({"/aweme/v1/web/user/profile/other/": {"http_status": 403, "body": {}}})
        result = self.cli("user-info", "MS4wLjABAAAA_user", expected=77)
        self.assertIn("AUTH_REQUIRED", self.error_text(result))
        self.assertNotIn("data", json.loads(result.stdout))

    def test_official_short_link_resolves_and_rejects_external_redirect(self):
        self.respond({"/share/": {"http_status": 302, "headers": {"Location": "https://www.douyin.com/user/MS4wLjABAAAA_user"}},
                      "/aweme/v1/web/user/profile/other/": {"status_code": 0, "user": {"sec_uid": "MS4wLjABAAAA_user", "nickname": "短链用户"}}})
        self.assertEqual(self.rows("user-info", "https://v.douyin.com/share/")[0]["nickname"], "短链用户")
        self.respond({"/share/": {"http_status": 302, "headers": {"Location": "http://127.0.0.1/private"}}})
        self.cli("user-info", "https://v.douyin.com/share/", expected=2)

    def test_auth_sync_filters_domains_and_never_prints_cookie_values(self):
        import subprocess
        script = r'''
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
let registration;
const site = process.argv[1];
const context = vm.createContext({
  cli: value => registration = value, Strategy: {COOKIE:'cookie'},
  runPython: async (operation,args) => {
    const r = spawnSync(process.env.OPENCLI_DOUYIN_PYTHON,['-B',path.join(site,'_engine/runner.py')],
      {input:JSON.stringify({protocol_version:1,operation,args}),encoding:'utf8',env:process.env});
    if(r.status!==0) throw new Error(r.stdout+r.stderr);
    return JSON.parse(r.stdout).rows;
  }
});
vm.runInContext(fs.readFileSync(path.join(site,'auth-sync.js'),'utf8').replace(/^import .*;\s*$/gm,''),context);
registration.func({contextId:'profile-a',getCookies:async opts=>{
  if(opts.url!=='https://www.douyin.com/') throw new Error('bad scope');
  return [{domain:'.douyin.com',name:'sessionid',value:'do-not-print'},
          {domain:'.other.test',name:'other',value:'unrelated-secret'}];
}}).then(rows=>console.log(JSON.stringify(rows))).catch(e=>{console.error(e);process.exitCode=1;});
'''
        result = subprocess.run(["node", "-e", script, str(self.config_dir / "clis/douyin")],
                                capture_output=True, text=True, env=self.env, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)[0]["cookie_count"], 1)
        self.assertNotIn("do-not-print", result.stdout + result.stderr)
        credential = self.config_dir / "credentials/douyin.json"
        self.assertEqual(json.loads(credential.read_text())["cookie"], "sessionid=do-not-print")
        self.assertEqual(json.loads(credential.read_text())["browser_profile"], "profile-a")
        self.assertEqual(credential.stat().st_mode & 0o777, 0o600)

    def test_signature_unavailable_uses_same_browser_transport_not_empty_success(self):
        raw={"aweme_id":"7654554839217946228","desc":"浏览器兼容","create_time":1700000000,
             "author":{"uid":"123","nickname":"作者"},"video":{"duration":1000,"play_addr":{"url_list":["https://v.douyinvod.com/video.mp4"]}}}
        self.respond({"/aweme/v1/web/aweme/detail/":{"http_status":403,"text":"Blocked by ArgusSecurityPlugin Signature Not Found"},
                      "browser":{"status_code":0,"aweme_detail":raw}})
        self.env["NODE_OPTIONS"]='--no-warnings --experimental-loader '+str(ROOT/"tests/network_hook/page-loader.mjs")
        result=self.rows("video-detail",raw["aweme_id"])[0]
        self.assertEqual(result["desc"],"浏览器兼容")
        self.assertEqual(result["source"],"browser_transport")
        self.assertTrue(result["media"][0]["urls"])

    def test_browser_fallback_cannot_switch_credential_profile(self):
        self.respond({"/aweme/v1/web/aweme/detail/":{"http_status":403,"text":"Blocked by ArgusSecurityPlugin Signature Not Found"},
                      "browser":{"status_code":0,"aweme_detail":{"aweme_id":"7654554839217946228","author":{},"video":{}}}})
        self.env["NODE_OPTIONS"]='--no-warnings --experimental-loader '+str(ROOT/"tests/network_hook/page-loader.mjs")
        (self.config_dir/"credentials/douyin.json").write_text(json.dumps({"cookie":"sessionid=fixture-only","browser_profile":"profile-a"}))
        self.rows("config","--set",'{"browser_profile":"profile-b"}')
        result=self.cli("video-detail","7654554839217946228",expected=77)
        self.assertIn("AUTH_CONTEXT_MISMATCH", self.error_text(result))
        self.assertNotIn('"path": "browser"',self.calls.read_text())

    def test_browser_fallback_rejects_another_account_even_in_same_profile(self):
        self.respond({"/aweme/v1/web/aweme/detail/":{"http_status":403,"text":"Blocked by ArgusSecurityPlugin Signature Not Found"},
                      "browser":{"status_code":0,"aweme_detail":{"aweme_id":"7654554839217946228","author":{},"video":{}}},
                      "browser_cookies":[{"domain":".douyin.com","name":"sessionid","value":"different-account"}]})
        self.env["NODE_OPTIONS"]='--no-warnings --experimental-loader '+str(ROOT/"tests/network_hook/page-loader.mjs")
        result=self.cli("video-detail","7654554839217946228",expected=77)
        self.assertIn("AUTH_CONTEXT_MISMATCH", self.error_text(result))

    def test_legacy_camelcase_dynamic_addresses_are_not_lost(self):
        raw={"aweme_id":"7654554839217946228","desc":"动态图","create_time":1700000000,"author":{},
             "images":[{"url_list":["https://p.douyinpic.com/cover.png"],"video":{"playAddr":[{"src":"https://v.douyinvod.com/first.mp4"}]}},
                       {"url_list":["https://p.douyinpic.com/second.png"],"video":{"play_addr":{"urlList":["https://v.douyinvod.com/second.mp4"]}}}]}
        self.respond({"/aweme/v1/web/aweme/detail/":{"status_code":0,"aweme_detail":raw}})
        result=self.rows("video-detail",raw["aweme_id"])[0]
        self.assertEqual(result["images"][0]["video_urls"],["https://v.douyinvod.com/first.mp4"])
        self.assertEqual([row["kind"] for row in result["media"]],["dynamic","dynamic"])

    def test_nonofficial_input_is_rejected_without_request(self):
        result = self.cli("user-info", "http://127.0.0.1/user/MS4wLjABAAAA_user", expected=2)
        self.assertFalse(self.calls.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
