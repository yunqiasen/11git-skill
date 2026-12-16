import json
from datetime import datetime, timezone
from pathlib import Path
import unittest

from test_content import HttpCase

USER = "MS4wLjABAAAA_user"
BASE = 7660000000000000000


def work(number):
    return {"aweme_id": str(BASE + number), "desc": f"作品{number}",
            "create_time": 1700000000 + number * 3600,
            "author": {"sec_uid": USER, "uid": "123", "nickname": "作者"},
            "video": {"play_addr": {"url_list": [f"https://v.douyinvod.com/{number}.mp4"]}, "duration": 2000},
            "statistics": {"digg_count": number}}


class WorksTests(HttpCase):
    def pages(self):
        groups = [[work(1), *[work(n) for n in range(65, 48, -1)]],
                  [work(65), *[work(n) for n in range(48, 30, -1)]],
                  [work(n) for n in range(30, 12, -1)],
                  [work(n) for n in range(12, 0, -1)]]
        return {f"/aweme/v1/web/aweme/post/|{USER}|{index}":
                {"status_code": 0, "aweme_list": group, "max_cursor": index + 1, "has_more": int(index < 3)}
                for index, group in enumerate(groups)}

    def test_all_works_span_pages_and_range_ignores_pinned_order(self):
        self.respond(self.pages())
        result = self.rows("user-works", USER, "--range", "2:4")[0]
        self.assertEqual([row["aweme_id"] for row in result["items"]],
                         [str(BASE + 64), str(BASE + 63), str(BASE + 62)])
        self.assertTrue(result["completeness"]["range_complete"])
        self.assertTrue(result["completeness"]["source_exhausted"])
        self.assertEqual(result["statistics"]["unique"], 65)
        self.assertEqual(result["statistics"]["pages"], 4)
        self.assertTrue(Path(result["receipt"]).is_file())

    def test_budget_is_incomplete_and_resume_reuses_saved_rows(self):
        self.respond(self.pages())
        self.cli("user-works", USER, "--all", "--max-pages", "1", expected=1)
        receipt = next((self.config_dir / "data/douyin/tasks").glob("*/receipt.json"))
        value = json.loads(receipt.read_text())
        self.assertFalse(value["completeness"]["range_complete"])
        self.assertEqual(value["completeness"]["stop_reason"], "PAGE_BUDGET")
        resumed = self.rows("user-works", USER, "--all", "--resume", str(receipt))[0]
        self.assertEqual(len(resumed["items"]), 65)
        self.assertTrue(resumed["completeness"]["range_complete"])

    def test_datetime_and_id_ranges_and_empty_user(self):
        self.respond(self.pages())
        start = datetime.fromtimestamp(1700000000 + 10 * 3600, timezone.utc).isoformat()
        end = datetime.fromtimestamp(1700000000 + 13 * 3600, timezone.utc).isoformat()
        value = self.rows("user-works", USER, "--since", start, "--until", end)[0]
        self.assertEqual([r["aweme_id"] for r in value["items"]], [str(BASE+12), str(BASE+11), str(BASE+10)])
        value = self.rows("user-works", USER, "--ids", f"{BASE+1},{BASE+65}")[0]
        self.assertEqual([r["aweme_id"] for r in value["items"]], [str(BASE+65), str(BASE+1)])
        self.respond({f"/aweme/v1/web/aweme/post/|{USER}|0": {"aweme_list": [], "has_more": 0}})
        value = self.rows("user-works", USER, "--all")[0]
        self.assertEqual(value["items"], [])
        self.assertTrue(value["completeness"]["source_exhausted"])

    def test_repeated_cursor_and_foreign_author_are_not_complete(self):
        self.respond({f"/aweme/v1/web/aweme/post/|{USER}|0": {"aweme_list": [work(1)], "has_more": 1, "max_cursor": 0}})
        result = self.cli("user-works", USER, "--all", expected=1)
        self.assertIn("PAGINATION_STALLED", self.error_text(result))
        foreign = work(1)
        foreign["author"]["sec_uid"] = "other-user"
        self.respond({f"/aweme/v1/web/aweme/post/|{USER}|0": {"aweme_list": [foreign], "has_more": 0}})
        result = self.cli("user-works", USER, "--all", expected=1)
        self.assertIn("AUTHOR_MISMATCH", self.error_text(result))

    def test_selector_conflict_fails_before_request(self):
        self.respond(self.pages())
        self.cli("user-works", USER, "--all", "--limit", "5", expected=2)
        self.assertFalse(self.calls.exists())

    def test_legacy_user_videos_keeps_fields_and_optional_comments(self):
        self.respond({f"/aweme/v1/web/aweme/post/|{USER}|0": {"aweme_list": [work(1)], "has_more": 0},
                      f"/aweme/v1/web/comment/list/|{BASE+1}|0": {"comments": [{"cid": "c1", "text": "旧评论", "digg_count": 2, "user": {"nickname": "乙"}}], "has_more": 0}})
        rows = self.rows("user-videos", USER, "--limit", "1", timeout=5)
        self.assertEqual(rows[0]["index"], 1)
        self.assertEqual(rows[0]["aweme_id"], str(BASE+1))
        self.assertEqual(rows[0]["duration"], 2)
        self.assertEqual(rows[0]["top_comments"][0]["text"], "旧评论")

    def test_compact_date_until_includes_the_whole_day(self):
        item = work(1)
        item["create_time"] = int(datetime(2026, 10, 14, 8, tzinfo=timezone.utc).timestamp())
        self.respond({f"/aweme/v1/web/aweme/post/|{USER}|0": {"aweme_list": [item], "has_more": 0}})
        value = self.rows("user-works", USER, "--since", "20261014", "--until", "20261014")[0]
        self.assertEqual(len(value["items"]), 1)

    def test_zero_limit_is_rejected_not_changed_to_twenty(self):
        self.respond(self.pages())
        self.cli("user-works",USER,"--limit","0",expected=2)
        self.assertFalse(self.calls.exists())

    def test_completed_snapshot_does_not_change_on_resume(self):
        self.respond(self.pages())
        first = self.rows("user-works", USER, "--range", "2:4")[0]
        self.respond({})
        replay = self.rows("user-works", USER, "--range", "2:4", "--resume", first["receipt"])[0]
        self.assertEqual([r["aweme_id"] for r in replay["items"]], [str(BASE+64),str(BASE+63),str(BASE+62)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
