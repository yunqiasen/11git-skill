from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
import re
import unicodedata

from .config import atomic_json
from .errors import AdapterError

RULE_VERSION = "1"
PLATFORM_EMOJI = re.compile(r"\[(?:赞|比心|爱心|微笑|大笑|捂脸|泣不成声|流泪|玫瑰|鼓掌|666|呲牙|笑哭|发呆|耶|害羞|可爱|抠鼻|灵机一动|绝|抱抱|感谢|太阳|惊讶|裂开|强)\]")
AD_SOLICIT = re.compile(r"(?:加(?:我|微|v|V)|私信|联系|点击链接|领取|代办|招代理|返利)")
AD_DESTINATION = re.compile(r"(?:(?:微信|微[信xX]|[vV][xX]|[vV][:：]|QQ|扣扣)[:：\s]*[A-Za-z0-9_-]{4,}|https?://\S+|\b1\d{10}\b|优惠|返利|代办|招代理)")
AD_CONTEXT = re.compile(r"(?:警惕|举报|诈骗|骗局|骗人|(?:不要|别|勿|小心)\s*(?:去)?\s*(?:加|私信|联系|点击|领取|返利|相信|信广告)|广告.{0,5}(?:不要|别|勿|是假|骗子))")


def normalize(text):
    value = unicodedata.normalize("NFKC", str(text or ""))
    value = "".join(char for char in value if unicodedata.category(char) != "Cf")
    return " ".join(value.split())


def normalize_comment(raw, index):
    if not isinstance(raw, dict):
        raise AdapterError("ARGUMENT", "原始评论包含非对象记录", 2)
    author = raw.get("user") or {}
    return {"comment_id": str(raw.get("cid", raw.get("comment_id", "")) or ""),
            "aweme_id": str(raw.get("aweme_id", "") or ""),
            "parent_comment_id": str(raw.get("parent_comment_id", "") or ""),
            "author_id": str(author.get("uid", raw.get("author_id", "")) or ""),
            "nickname": author.get("nickname", raw.get("nickname", "")),
            "text": raw.get("text", ""), "digg_count": raw.get("digg_count", 0),
            "reply_count": raw.get("reply_comment_total", raw.get("reply_count", 0)),
            "create_time": raw.get("create_time"), "fetched_at": raw.get("fetched_at"),
            "attachments": raw.get("attachments") or raw.get("image_list") or [],
            "raw_index": index, "source": raw.get("source", "douyin")}


def comment_key(row):
    if row["comment_id"]:
        return (row["aweme_id"], row["parent_comment_id"], row["comment_id"])
    if row["author_id"] and isinstance(row["create_time"], (int, float)):
        return (row["aweme_id"], row["parent_comment_id"], row["author_id"], row["create_time"], row["text"])
    return ("unknown", row["raw_index"])


def is_emoji_only(text):
    try:
        import emoji
    except ImportError as exc:
        raise AdapterError("CONFIG", "评论去噪依赖 emoji 不可用", 78) from exc
    stripped = PLATFORM_EMOJI.sub("", text)
    stripped = emoji.replace_emoji(stripped, replace="")
    has_emoji = stripped != text
    return has_emoji and not any(unicodedata.category(c)[0] in {"L", "N", "S"} for c in stripped)


def clean_records(raw, config, mode):
    if mode not in {"useful", "basic", "off"}:
        raise AdapterError("ARGUMENT", "清洗模式必须是useful、basic或off", 2)
    rows = [normalize_comment(row, i) for i, row in enumerate(raw)]
    seen = set()
    reasons = defaultdict(list)
    unique = []
    for row in rows:
        key = comment_key(row)
        if key in seen:
            reasons[row["raw_index"]].append("duplicate_fetch")
        else:
            seen.add(key)
            unique.append(row)
    if mode != "off":
        groups = defaultdict(list)
        phrases = {normalize(x) for x in config["short_phrases"]}
        for row in unique:
            idx = row["raw_index"]
            text = normalize(row["text"])
            attachment = bool(row["attachments"])
            if not text and not attachment:
                reasons[idx].append("empty_content")
            if AD_SOLICIT.search(text) and AD_DESTINATION.search(text) and not AD_CONTEXT.search(text):
                reasons[idx].append("advertisement")
            if mode == "useful":
                if text and not attachment and is_emoji_only(text):
                    reasons[idx].append("emoji_only")
                if text in phrases and not attachment:
                    reasons[idx].append("low_information")
                if row["author_id"] and isinstance(row["create_time"], (int, float)):
                    groups[(row["aweme_id"], row["author_id"], text)].append(row)
        if mode == "useful":
            for group in groups.values():
                group.sort(key=lambda row: (row["create_time"], row["comment_id"], row["raw_index"]))
                start = 0
                while start < len(group):
                    end = start + 1
                    while end < len(group) and group[end]["create_time"] < group[start]["create_time"] + config["flood_seconds"]:
                        end += 1
                    if end-start >= config["flood_count"]:
                        for row in group[start+1:end]:
                            reasons[row["raw_index"]].append("flood_repeat")
                    start = end
    kept = [row for row in unique if not reasons[row["raw_index"]]]
    filtered = [{**row, "reasons": reasons[row["raw_index"]], "rule_version": RULE_VERSION}
                for row in rows if reasons[row["raw_index"]]]
    counts = Counter(reason for row in filtered for reason in row["reasons"])
    rules = {"version": RULE_VERSION, "mode": mode, "short_phrases": config["short_phrases"],
             "flood_count": config["flood_count"], "flood_seconds": config["flood_seconds"]}
    rules["sha256"] = hashlib.sha256(json.dumps(rules, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return kept, filtered, {"received": len(rows), "unique": len(unique),
                            "duplicates": len(rows)-len(unique), "kept": len(kept),
                            "filtered": len(filtered), "reasons": dict(counts)}, rules


def save_cleaning(receipt, raw, config, mode):
    artifacts = {key: str(receipt.directory/f"comments-{key}.json") for key in ("raw", "clean", "filtered")}
    atomic_json(receipt.directory/"comments-raw.json", raw, private=True)
    receipt.save(artifacts={"raw": artifacts["raw"]})
    kept, rejected, stats, rules = clean_records(raw, config, mode)
    for key, data in (("clean", kept), ("filtered", rejected)):
        atomic_json(receipt.directory/f"comments-{key}.json", data, private=True)
    return receipt.save(items=kept, artifacts=artifacts, statistics=stats, rules=rules)
