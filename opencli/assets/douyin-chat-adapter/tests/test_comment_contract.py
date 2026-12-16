"""验证 OpenCLI 评论入口在两种认证路径下的默认范围与返回契约。"""
import json
import unittest

from cli_case import ROOT
from test_comments import ID, comment
from test_content import HttpCase

PRIMARY = "/aweme/v1/web/comment/list/"
REPLY = "/aweme/v1/web/comment/list/reply/"


class CommentContractTests(HttpCase):
    def prepare_primary(self, *, browser=False):
        parent = comment("parent", "需要保留的一级评论", reply_count=2)
        payload = {"status_code": 0, "comments": [parent], "cursor": 1, "has_more": 0}
        if browser:
            (self.config_dir / "credentials/douyin.json").unlink()
            self.env["NODE_OPTIONS"] = '--no-warnings --experimental-loader ' + str(ROOT / "tests/network_hook/page-loader.mjs")
            self.respond({"browser_requests": {
                f"{PRIMARY}|{ID}|0|20": {"page": f"https://www.douyin.com/video/{ID}", "body": payload},
            }})
        else:
            self.respond({f"{PRIMARY}|{ID}|0": payload})

    def assert_only_primary(self):
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        paths = [row.get("endpoint", row["path"]) for row in calls if row["path"] != "browser-lifecycle"]
        self.assertEqual(paths, [PRIMARY])

    def test_default_with_credentials_only_fetches_primary_rows(self):
        self.prepare_primary()
        rows = self.rows("comments", ID)
        self.assertEqual([row["comment_id"] for row in rows], ["parent"])
        self.assertEqual(rows[0]["parent_comment_id"], "")
        self.assert_only_primary()

    def test_all_does_not_enable_replies(self):
        self.prepare_primary()
        rows = self.rows("comments", ID, "--all")
        self.assertEqual([row["comment_id"] for row in rows], ["parent"])
        self.assert_only_primary()

    def test_help_explains_primary_default_and_explicit_replies(self):
        help_text = json.loads(self.cli("comments", "--help").stdout)
        self.assertEqual(help_text["command"], "opencli douyin comments")
        self.assertIn("默认仅抓取一级评论", help_text["description"])
        options = {item["name"]: item for item in help_text["command_options"]}
        self.assertIs(options["replies"]["default"], False)
        self.assertIn("仅 --replies 生效", options["reply-limit"]["help"])
        self.assertIn("自动化调用", options["with-meta"]["help"])
        self.assertFalse(self.calls.exists())

    def test_explicit_false_does_not_enable_replies(self):
        self.prepare_primary()
        rows = self.rows("comments", ID, "--replies", "false")
        self.assertEqual([row["comment_id"] for row in rows], ["parent"])
        self.assert_only_primary()

    def test_explicit_replies_fetches_and_preserves_parent(self):
        self.respond({f"{PRIMARY}|{ID}|0": {
            "comments": [comment("parent", "一级评论", reply_count=1)], "cursor": 1, "has_more": 0,
        }, f"{REPLY}|parent|0": {
            "comments": [comment("child", "回复的具体内容")], "cursor": 1, "has_more": 0,
        }})
        rows = self.rows("comments", ID, "--replies")
        self.assertEqual([(row["comment_id"], row["parent_comment_id"]) for row in rows],
                         [("parent", ""), ("child", "parent")])

    def test_browser_default_only_fetches_primary_rows(self):
        self.prepare_primary(browser=True)
        rows = self.rows("comments", ID)
        self.assertEqual([row["comment_id"] for row in rows], ["parent"])
        self.assertEqual(rows[0]["parent_comment_id"], "")
        self.assert_only_primary()

    def test_reply_parameters_do_not_implicitly_enable_replies(self):
        self.prepare_primary()
        rows = self.rows("comments", ID, "--reply-limit", "2", "--reply-max-pages", "1")
        self.assertEqual([row["comment_id"] for row in rows], ["parent"])
        self.assert_only_primary()

    def test_browser_reply_parameters_do_not_implicitly_enable_replies(self):
        self.prepare_primary(browser=True)
        rows = self.rows("comments", ID, "--reply-limit", "2", "--reply-max-pages", "1")
        self.assertEqual([row["comment_id"] for row in rows], ["parent"])
        self.assert_only_primary()

    def test_browser_metadata_is_explicit_and_preserves_scope(self):
        self.prepare_primary(browser=True)
        report = self.rows("comments", ID, "--with-meta")[0]
        self.assertEqual([row["comment_id"] for row in report["items"]], ["parent"])
        self.assertTrue(report["completeness"]["range_complete"])
        self.assertEqual(report["completeness"]["replies"], {})
        self.assertIs(report["request"]["replies"], False)
        self.assertEqual(report["request_control"], {"interval_seconds": 1.0, "http": 0, "browser": 1})
        self.assert_only_primary()

    def test_browser_invalid_reply_limit_fails_before_requests(self):
        self.prepare_primary(browser=True)
        self.cli("comments", ID, "--replies", "--reply-limit", "0", expected=2)
        self.assertFalse(self.calls.exists())

    def test_browser_invalid_reply_page_budget_fails_before_requests(self):
        self.prepare_primary(browser=True)
        self.cli("comments", ID, "--replies", "--reply-max-pages", "0", expected=2)
        self.assertFalse(self.calls.exists())

    def test_browser_existing_captcha_stops_before_request(self):
        self.prepare_primary(browser=True)
        self.respond({"browser_challenge": "captcha", "browser_requests": {
            f"{PRIMARY}|{ID}|0|20": {"body": {"status_code": 0, "comments": [], "cursor": 0, "has_more": 0}},
        }})
        result = self.cli("comments", ID, "--with-meta", expected=77)
        self.assertIn("CAPTCHA_REQUIRED", self.error_text(result))
        self.assertFalse(self.calls.exists())

    def test_browser_later_captcha_preserves_first_page_and_stops(self):
        self.prepare_primary(browser=True)
        self.respond({"browser_challenge_after_requests": 1, "browser_requests": {
            f"{PRIMARY}|{ID}|0|2": {"body": {"status_code": 0, "comments": [comment("first", "已取到的评论")], "cursor": 5, "has_more": 1}},
            f"{PRIMARY}|{ID}|5|1": {"body": {"status_code": 0, "comments": [comment("second", "不应请求的评论")], "cursor": 6, "has_more": 0}},
        }})
        result = self.cli("comments", ID, "--limit", "2", "--with-meta", expected=77)
        self.assertIn("CAPTCHA_REQUIRED", self.error_text(result))
        self.assert_only_primary()
        receipt = json.loads(next((self.config_dir / "data/douyin/tasks").glob("*/receipt.json")).read_text())
        self.assertEqual([row["comment_id"] for row in receipt["items"]], ["first"])
        self.assertFalse(receipt["completeness"]["range_complete"])

    def test_browser_separates_primary_and_each_parent_reply_request(self):
        self.prepare_primary(browser=True)
        parents = [comment("parent1", "第一条一级评论", reply_count=1), comment("parent2", "第二条一级评论", reply_count=1)]
        self.respond({"browser_requests": {
            f"{PRIMARY}|{ID}|0|20": {"body": {"status_code": 0, "comments": parents, "cursor": 2, "has_more": 0}},
            f"{REPLY}|parent1|0|20": {"body": {"status_code": 0, "comments": [comment("r1", "第一条回复")], "cursor": 1, "has_more": 0}},
            f"{REPLY}|parent2|0|20": {"body": {"status_code": 0, "comments": [comment("r2", "第二条回复")], "cursor": 1, "has_more": 0}},
        }})
        rows = self.rows("comments", ID, "--replies")
        self.assertEqual(len(rows), 4)
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        intervals = [second["time"] - first["time"] for first, second in zip(calls, calls[1:])]
        self.assertEqual(len(intervals), 2)
        self.assertGreaterEqual(min(intervals), 0.95, intervals)

    def test_browser_rate_limit_cannot_be_hidden_by_json_payload(self):
        self.prepare_primary(browser=True)
        self.respond({"browser_requests": {
            f"{PRIMARY}|{ID}|0|2": {"body": {"status_code": 0, "comments": [comment("first", "已保存评论")], "cursor": 5, "has_more": 1}},
            f"{PRIMARY}|{ID}|5|1": {"http_status": 429, "body": {"status_code": 0, "comments": [], "cursor": 6, "has_more": 0}},
        }})
        result = self.cli("comments", ID, "--limit", "2", "--with-meta", expected=75)
        self.assertIn("RATE_LIMITED", self.error_text(result))
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual(len(calls), 2)
        receipt = json.loads(next((self.config_dir / "data/douyin/tasks").glob("*/receipt.json")).read_text())
        self.assertEqual([row["comment_id"] for row in receipt["items"]], ["first"])
        self.assertFalse(receipt["completeness"]["range_complete"])

    def test_browser_http_permission_failure_cannot_look_empty_success(self):
        self.prepare_primary(browser=True)
        self.respond({"browser_requests": {
            f"{PRIMARY}|{ID}|0|20": {"http_status": 403, "body": {"status_code": 0, "comments": [], "cursor": 0, "has_more": 0}},
        }})
        self.cli("comments", ID, "--with-meta", expected=77)
        self.assert_only_primary()

    def test_direct_invalid_reply_limit_fails_before_requests(self):
        self.prepare_primary()
        self.cli("comments", ID, "--replies", "--reply-limit", "0", expected=2)
        self.assertFalse(self.calls.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
