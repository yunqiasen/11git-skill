"""一级评论的真实 CLI 请求调度回归，全部外部响应由本地替身提供。"""
import json
import unittest

from cli_case import ROOT
from test_comments import ID, comment
from test_content import HttpCase

PATH = "/aweme/v1/web/comment/list/"


class CommentTransportTests(HttpCase):
    def setUp(self):
        super().setUp()
        self.env["NODE_OPTIONS"] = '--no-warnings --experimental-loader ' + str(ROOT / "tests/network_hook/page-loader.mjs")

    def browser_pages(self, *, context=False):
        return {
            f"{PATH}|{ID}|{cursor}|{3 - index}": {
                **({"page": f"https://www.douyin.com/video/{ID}"} if context else {}),
                "body": {"status_code": 0, "comments": [comment(f"p{index}", f"有效评论{index}")],
                         "cursor": next_cursor, "has_more": int(index < 2)},
            }
            for index, (cursor, next_cursor) in enumerate(((0, 4), (4, 9), (9, 12)))
        }

    def calls_received(self):
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def test_primary_fallback_does_not_repeat_failed_direct_transport(self):
        self.respond({PATH: {"http_status": 200, "text": ""}, "browser_requests": self.browser_pages()})
        result = self.rows("comments", ID, "--limit", "3", "--with-meta")[0]
        calls = self.calls_received()
        self.assertEqual(len([row for row in calls if row["path"] == PATH]), 1)
        self.assertEqual(len([row for row in calls if row["path"] == "browser"]), 3)
        self.assertEqual([row["comment_id"] for row in result["items"]], ["p0", "p1", "p2"])
        self.assertEqual(result["request_control"], {"interval_seconds": 1.0, "http": 1, "browser": 3})
        self.assertTrue(result["completeness"]["range_complete"])

    def test_primary_direct_and_browser_requests_share_interval(self):
        self.respond({PATH: {"http_status": 200, "text": ""}, "browser_requests": self.browser_pages()})
        self.rows("comments", ID, "--limit", "3", "--with-meta")
        calls = [row for row in self.calls_received() if row["path"] in {PATH, "browser"}]
        intervals = [second["time"] - first["time"] for first, second in zip(calls, calls[1:])]
        self.assertTrue(intervals)
        self.assertGreaterEqual(min(intervals), 0.95, intervals)

    def test_primary_browser_reuses_ready_work_page(self):
        self.respond({PATH: {"http_status": 200, "text": ""}, "browser_requests": self.browser_pages(context=True),
                      "require_capture_before_navigation": True, "observe_browser_lifecycle": True})
        self.rows("comments", ID, "--limit", "3", "--with-meta")
        lifecycle = [row for row in self.calls_received() if row["path"] == "browser-lifecycle"]
        self.assertEqual([row["action"] for row in lifecycle], ["create", "navigate", "close"])
        self.assertEqual(lifecycle[1]["url"], f"https://www.douyin.com/video/{ID}")

    def test_primary_rate_limit_stops_without_retry_or_browser(self):
        self.respond({f"{PATH}|{ID}|0": {"comments": [comment("p0", "已保存评论")], "cursor": 4, "has_more": 1},
                      f"{PATH}|{ID}|4": {"http_status": 429, "headers": {"Retry-After": "600"}, "text": "Too many requests"}})
        result = self.cli("comments", ID, "--limit", "3", "--with-meta", expected=75)
        self.assertIn("RATE_LIMITED", self.error_text(result))
        calls = self.calls_received()
        self.assertEqual(len(calls), 2)
        receipt = json.loads(next((self.config_dir / "data/douyin/tasks").glob("*/receipt.json")).read_text())
        self.assertFalse(receipt["completeness"]["range_complete"])
        self.assertEqual([row["comment_id"] for row in receipt["items"]], ["p0"])
        self.assertEqual(receipt["completeness"]["stop_reason"], "RATE_LIMITED")

    def test_primary_browser_rate_limit_stops_without_more_fallback(self):
        self.respond({PATH: {"http_status": 200, "text": ""}, "browser_requests": {
            f"{PATH}|{ID}|0|1": {"http_status": 429, "body": {"status_code": 0, "comments": [], "cursor": 0, "has_more": 0}},
        }})
        result = self.cli("comments", ID, "--limit", "1", "--with-meta", expected=75)
        self.assertIn("RATE_LIMITED", self.error_text(result))
        calls = self.calls_received()
        self.assertEqual([row["path"] for row in calls], [PATH, "browser"])

    def test_primary_auth_response_never_falls_back(self):
        self.respond({PATH: {"http_status": 403, "body": {"status_msg": "captcha required"}}})
        result = self.cli("comments", ID, "--with-meta", expected=77)
        self.assertIn("AUTH_REQUIRED", self.error_text(result))
        self.assertEqual(len(self.calls_received()), 1)

    def test_primary_captcha_after_page_stops_all_later_requests(self):
        self.respond({PATH: {"http_status": 200, "text": ""}, "browser_requests": self.browser_pages(),
                      "browser_challenge_after_requests": 1})
        result = self.cli("comments", ID, "--limit", "3", "--with-meta", expected=77)
        self.assertIn("CAPTCHA_REQUIRED", self.error_text(result))
        calls = self.calls_received()
        self.assertEqual(len([row for row in calls if row["path"] == PATH]), 1)
        self.assertEqual(len([row for row in calls if row["path"] == "browser"]), 1)
        receipt = json.loads(next((self.config_dir / "data/douyin/tasks").glob("*/receipt.json")).read_text())
        self.assertEqual([row["comment_id"] for row in receipt["items"]], ["p0"])
        self.assertFalse(receipt["completeness"]["range_complete"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
