import hashlib
import json
from pathlib import Path
import unittest

from test_content import HttpCase

ID = "7660000000000000001"


def comment(identity, text, *, author="u1", time=1700000000, reply_count=0):
    return {"cid": identity, "aweme_id": ID, "text": text, "create_time": time,
            "user": {"uid": author, "nickname": author}, "digg_count": 0,
            "reply_comment_total": reply_count}


class CommentTests(HttpCase):
    def test_v2_comment_rows_can_be_cleaned_without_another_request(self):
        self.respond({f"/aweme/v1/web/comment/list/|{ID}|0": {
            "comments": [comment("c1", "需要保留的具体说明")], "cursor": 1, "has_more": 0}})
        result = self.cli("comments", ID)
        before = self.calls.read_bytes()
        source = self.home / "cli-comments.json"
        source.write_text(result.stdout, encoding="utf-8")
        cleaned = self.rows("comments-clean", str(source), "--clean", "off")[0]
        self.assertEqual([row["comment_id"] for row in cleaned["items"]], ["c1"])
        self.assertEqual(self.calls.read_bytes(), before)
        self.assertEqual(source.read_text(encoding="utf-8"), result.stdout)

    def test_v2_cleaning_report_can_be_reused_as_local_input(self):
        source = self.home / "raw.json"
        source.write_text(json.dumps([comment("c1", "具体说明")]), encoding="utf-8")
        first = self.cli("comments-clean", str(source), "--clean", "off")
        wrapped = self.home / "report-output.json"
        wrapped.write_text(first.stdout, encoding="utf-8")
        result = self.rows("comments-clean", str(wrapped), "--clean", "off")[0]
        self.assertEqual([row["comment_id"] for row in result["items"]], ["c1"])
        self.assertFalse(self.calls.exists())

    def test_failed_v2_comment_input_is_not_a_successful_empty_clean(self):
        source = self.home / "failed.json"
        for value in (
            {"ok": False, "data": [], "error": {"code": "CAPTCHA_REQUIRED"}},
            {"ok": True, "data": [{"items": [], "completeness": {"range_complete": False}}]},
            {"ok": True, "data": [{"items": []}]},
        ):
            with self.subTest(value=value):
                source.write_text(json.dumps(value), encoding="utf-8")
                self.cli("comments-clean", str(source), expected=2)
                self.assertFalse(self.calls.exists())

    def test_local_cleaning_preserves_raw_and_explains_b_rules(self):
        records = [comment("c1", "不好看"), comment("c2", "👍👍"), comment("c3", "好看"),
                   comment("c4", "加微信abc123领取优惠"), comment("c5", "不错👍"),
                   comment("c6", "   "), comment("c1", "不好看"), comment("c7", "微信广告不要信")]
        path = self.home / "raw-comments.json"
        path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
        original = path.read_bytes()
        result = self.rows("comments-clean", str(path))[0]
        self.assertEqual([x["comment_id"] for x in result["items"]], ["c1", "c5", "c7"])
        self.assertEqual(path.read_bytes(), original)
        rejected = json.loads(Path(result["artifacts"]["filtered"]).read_text())
        reasons = {reason for row in rejected for reason in row["reasons"]}
        self.assertEqual(reasons, {"emoji_only", "low_information", "advertisement", "empty_content", "duplicate_fetch"})
        self.assertFalse(self.calls.exists())
        self.assertEqual(result["statistics"]["received"], 8)
        self.assertEqual(result["statistics"]["kept"], 3)

    def test_paginated_comments_replies_and_parent_cleaning(self):
        first = comment("p1", "👍", reply_count=1)
        second = comment("p2", "怎么做的")
        reply = comment("r1", "详细解释步骤", author="u2")
        self.respond({
            f"/aweme/v1/web/comment/list/|{ID}|0": {"comments":[first],"cursor":1,"has_more":1},
            f"/aweme/v1/web/comment/list/|{ID}|1": {"comments":[first,second],"cursor":2,"has_more":0},
            "/aweme/v1/web/comment/list/reply/|p1|0": {"comments":[reply],"cursor":1,"has_more":0},
        })
        result = self.rows("comments",ID,"--replies","--with-meta",timeout=10)[0]
        self.assertEqual([r["comment_id"] for r in result["items"]],["p2","r1"])
        self.assertEqual(result["items"][1]["parent_comment_id"],"p1")
        self.assertTrue(result["completeness"]["range_complete"])
        self.assertEqual(result["statistics"]["duplicates"],1)
        raw = json.loads(Path(result["artifacts"]["raw"]).read_text())
        self.assertEqual(len(raw),4)

    def test_comment_budget_failure_preserves_raw_and_is_not_success(self):
        self.respond({f"/aweme/v1/web/comment/list/|{ID}|0": {"comments":[comment("p1","有用")],"cursor":1,"has_more":1}})
        result = self.cli("comments",ID,"--all","--max-pages","1","--with-meta",expected=1)
        self.assertIn("PAGE_BUDGET", self.error_text(result))
        error = json.loads(result.stdout)["error"]
        self.assertNotIn("receipt", error)
        self.assertTrue(error["hint"].startswith("任务回执："))
        receipt_path = Path(error["hint"].removeprefix("任务回执："))
        self.assertTrue(receipt_path.is_file())
        receipt = json.loads(receipt_path.read_text())
        self.assertFalse(receipt["completeness"]["range_complete"])
        self.assertEqual(len(json.loads(Path(receipt["artifacts"]["raw"]).read_text())),1)

    def test_count_limit_is_not_source_exhaustion_and_all_filtered_is_valid(self):
        self.respond({f"/aweme/v1/web/comment/list/|{ID}|0": {"comments":[comment("c1","👍"),comment("c2","好看")],"cursor":1,"has_more":1}})
        result = self.rows("comments",ID,"--limit","2","--with-meta")[0]
        self.assertEqual(result["items"],[])
        self.assertTrue(result["completeness"]["range_complete"])
        self.assertFalse(result["completeness"]["comments"]["source_exhausted"])
        self.assertEqual(result["statistics"]["filtered"],2)

    def test_invalid_page_and_reply_budget_are_not_empty_success(self):
        self.respond({f"/aweme/v1/web/comment/list/|{ID}|0": {"comments":[],"cursor":1,"has_more":1}})
        self.cli("comments",ID,"--with-meta",expected=1)
        self.respond({f"/aweme/v1/web/comment/list/|{ID}|0": {"comments":[comment("p1","正文",reply_count=3)],"cursor":1,"has_more":0},
                      "/aweme/v1/web/comment/list/reply/|p1|0": {"comments":[comment("r1","解释")],"cursor":1,"has_more":1}})
        self.cli("comments",ID,"--replies","--reply-max-pages","1","--with-meta",expected=1)

    def test_attachments_and_different_authors_are_not_false_duplicates(self):
        rows=[comment("a1","",author="u1"),comment("a2","正常表达",author="u2"),comment("a3","正常表达",author="u3")]
        rows[0]["image_list"]=[{"url":"https://image.example.test/p.png"}]
        source=self.home/"attachments.json"
        source.write_text(json.dumps(rows))
        result=self.rows("comments-clean",str(source))[0]
        self.assertEqual(len(result["items"]),3)

    def test_empty_reply_transport_can_use_authorized_browser(self):
        from cli_case import ROOT
        self.respond({f"/aweme/v1/web/comment/list/|{ID}|0":{"comments":[comment("p1","正文",reply_count=1)],"cursor":1,"has_more":0},
                      "/aweme/v1/web/comment/list/reply/|p1|0":{"http_status":200,"text":""},
                      "browser":{"status_code":0,"comments":[comment("r1","真实回复",author="other")],"cursor":1,"has_more":0}})
        self.env["NODE_OPTIONS"]='--no-warnings --experimental-loader '+str(ROOT/"tests/network_hook/page-loader.mjs")
        value=self.rows("comments",ID,"--replies","--with-meta")[0]
        self.assertEqual([row["comment_id"] for row in value["items"]],["p1","r1"])
        self.assertTrue(value["completeness"]["range_complete"])

    def test_reply_fallback_uses_work_context_and_server_cursor(self):
        from cli_case import ROOT
        first, second = "7660000000000000011", "7660000000000000022"
        requests = {}
        for parent, cursor, count, children, next_cursor, more in [
            (first, "0", "3", [("a1", "第一次回复"), ("a2", "第二次回复")], 4, 1),
            (first, "4", "1", [("a3", "第三次回复")], 5, 0),
            (second, "0", "3", [("b1", "另一个讨论")], 3, 0),
        ]:
            replies = [{**comment(cid, text), "reply_id": parent} for cid, text in children]
            requests[f"/aweme/v1/web/comment/list/reply/|{parent}|{cursor}|{count}"] = {
                "page": f"https://www.douyin.com/video/{ID}",
                "params": {"item_id": ID, "comment_id": parent, "cursor": cursor, "count": count},
                "body": {"status_code": 0, "comments": replies, "cursor": next_cursor, "has_more": more},
            }
        self.respond({
            f"/aweme/v1/web/comment/list/|{ID}|0": {
                "comments": [comment(first, "主评论一", reply_count=3), comment(second, "主评论二", reply_count=1)],
                "cursor": 2, "has_more": 0,
            },
            "/aweme/v1/web/comment/list/reply/": {"http_status": 200, "text": ""},
            "browser_requests": requests,
            "require_capture_before_navigation": True,
            "observe_browser_lifecycle": True,
        })
        self.env["NODE_OPTIONS"] = '--no-warnings --experimental-loader ' + str(ROOT / "tests/network_hook/page-loader.mjs")
        result = self.rows("comments", ID, "--limit", "2", "--replies", "--reply-limit", "3", "--with-meta")[0]
        replies = [row for row in result["items"] if row["parent_comment_id"]]
        self.assertEqual([(row["comment_id"], row["parent_comment_id"]) for row in replies],
                         [("a1", first), ("a2", first), ("a3", first), ("b1", second)])
        self.assertEqual(result["completeness"]["replies"][first]["pages"], 2)
        self.assertTrue(result["completeness"]["range_complete"])
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        browser_calls = [row for row in calls if row["path"] == "browser"]
        self.assertEqual([(row["params"]["comment_id"], row["params"]["cursor"], row["params"]["count"])
                          for row in browser_calls], [(first, "0", "3"), (first, "4", "1"), (second, "0", "3")])
        lifecycle = [row for row in calls if row["path"] == "browser-lifecycle"]
        self.assertEqual([row["action"] for row in lifecycle], ["create", "navigate", "close"])
        self.assertEqual(len({row["session"] for row in lifecycle}), 1)

    def test_reply_captcha_stops_before_browser_request_and_preserves_primary(self):
        from cli_case import ROOT
        self.respond({
            f"/aweme/v1/web/comment/list/|{ID}|0": {
                "comments": [comment("parent", "有内容的主评论", reply_count=1)], "cursor": 1, "has_more": 0,
            },
            "/aweme/v1/web/comment/list/reply/": {"http_status": 200, "text": ""},
            "browser_challenge": "captcha",
            "browser": {"status_code": 0, "comments": [comment("reply", "不应发出的请求")], "cursor": 1, "has_more": 0},
        })
        self.env["NODE_OPTIONS"] = '--no-warnings --experimental-loader ' + str(ROOT / "tests/network_hook/page-loader.mjs")
        result = self.cli("comments", ID, "--replies", "--with-meta", expected=77)
        self.assertIn("CAPTCHA_REQUIRED", self.error_text(result))
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertFalse(any(row["path"] == "browser" for row in calls))
        report = json.loads(next((self.config_dir / "data/douyin/tasks").glob("*/receipt.json")).read_text())
        self.assertFalse(report["completeness"]["range_complete"])
        self.assertEqual(report["items"][0]["comment_id"], "parent")
        self.assertEqual(report["completeness"]["replies"]["parent"]["pages"], 0)

    def test_reused_reply_session_stops_on_later_captcha_and_keeps_received_replies(self):
        from cli_case import ROOT
        first, second = "7660000000000000011", "7660000000000000022"
        self.respond({
            f"/aweme/v1/web/comment/list/|{ID}|0": {
                "comments": [comment(first, "主评论一", reply_count=1), comment(second, "主评论二", reply_count=1)],
                "cursor": 2, "has_more": 0,
            },
            "/aweme/v1/web/comment/list/reply/": {"http_status": 200, "text": ""},
            "observe_browser_lifecycle": True,
            "browser_challenge_after_requests": 1,
            "browser_requests": {
                f"/aweme/v1/web/comment/list/reply/|{first}|0|1": {
                    "page": f"https://www.douyin.com/video/{ID}",
                    "body": {"status_code": 0, "comments": [{**comment("r1", "已取得的回复"), "reply_id": first}], "cursor": 3, "has_more": 0},
                },
            },
        })
        self.env["NODE_OPTIONS"] = '--no-warnings --experimental-loader ' + str(ROOT / "tests/network_hook/page-loader.mjs")
        result = self.cli("comments", ID, "--limit", "2", "--replies", "--reply-limit", "1", "--with-meta", expected=77)
        self.assertIn("CAPTCHA_REQUIRED", self.error_text(result))
        report = json.loads(next((self.config_dir / "data/douyin/tasks").glob("*/receipt.json")).read_text())
        self.assertEqual([(row["comment_id"], row["parent_comment_id"]) for row in report["items"] if row["parent_comment_id"]], [("r1", first)])
        self.assertTrue(report["completeness"]["replies"][first]["range_complete"])
        self.assertFalse(report["completeness"]["range_complete"])
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual(len([row for row in calls if row["path"] == "browser"]), 1)
        self.assertEqual([row["action"] for row in calls if row["path"] == "browser-lifecycle"], ["create", "navigate", "close"])

    def test_advertisement_context_does_not_drop_complaints_or_keep_sales(self):
        path=self.home/"advert-context.json"
        path.write_text(json.dumps([comment("complaint","联系vivo客服一周没人理，体验差"),
                                    comment("ad","不要错过！加微信abc123领取优惠")],ensure_ascii=False))
        result=self.rows("comments-clean",str(path))[0]
        self.assertEqual([row["comment_id"] for row in result["items"]],["complaint"])

    def test_cleaning_modes_and_nonoverlapping_flood_windows(self):
        rows = [comment(f"f{i}", "这是一条重复的正常内容",time=1700000000+minute*60) for i,minute in enumerate([0,8,9,17])]
        rows += [comment("short","来了"),comment("emoji","👍"),comment("normal","有用"),comment("same-other","这是一条重复的正常内容",author="other")]
        source = self.home/"flood.json"
        source.write_text(json.dumps(list(reversed(rows)),ensure_ascii=False))
        useful = self.rows("comments-clean",str(source))[0]
        self.assertEqual({r["comment_id"] for r in useful["items"]},{"f0","f3","normal","same-other"})
        basic = self.rows("comments-clean",str(source),"--clean","basic")[0]
        self.assertEqual(len(basic["items"]),8)
        off = self.rows("comments-clean",str(source),"--clean","off")[0]
        self.assertEqual(len(off["items"]),8)
        again = self.rows("comments-clean",str(source))[0]
        self.assertEqual(again["items"],useful["items"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
