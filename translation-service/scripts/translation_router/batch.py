from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .extract import detect_input_type
from .router import build_route_plan, route_translate


def batch_translate_directory(input_dir: Path, output_dir: Path, pattern: str = "*", dispatch_mode: str = "primary_then_fallback", target_lang: str = "zh-cn") -> dict:
    files = sorted(path for path in input_dir.rglob(pattern) if path.is_file())
    output_dir.mkdir(parents=True, exist_ok=True)

    results = []
    if dispatch_mode == "primary_then_fallback":
        for path in files:
            results.append(_translate_one(path, input_dir, output_dir, dispatch_mode, target_lang))
        return _summarize(results)

    routed_groups: dict[tuple[str, str, str | None], list[Path]] = {}
    for path in files:
        input_type = detect_input_type(path, None)
        plan = build_route_plan(input_type)
        key = (input_type, plan.primary_channel, plan.fallback_channel)
        routed_groups.setdefault(key, []).append(path)

    for (_, primary, fallback), group_files in routed_groups.items():
        assignments = []
        for index, file_path in enumerate(group_files):
            channel_hint = primary if index % 2 == 0 or not fallback else fallback
            assignments.append((file_path, channel_hint, primary, fallback))

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(_translate_one_split, file_path, channel_hint, primary_channel, fallback_channel, input_dir, output_dir, target_lang)
                for file_path, channel_hint, primary_channel, fallback_channel in assignments
            ]
            for future in as_completed(futures):
                results.append(future.result())

    return _summarize(sorted(results, key=lambda item: item.get("source_path", "")))


def _translate_one(path: Path, input_dir: Path, output_dir: Path, dispatch_mode: str, target_lang: str = "zh-cn") -> dict:
    output_path = output_dir / path.relative_to(input_dir)
    return route_translate(file_path=str(path), output_path=str(output_path), dispatch_mode=dispatch_mode, target_lang=target_lang)


def _translate_one_split(path: Path, channel_hint: str, primary_channel: str, fallback_channel: str | None, input_dir: Path, output_dir: Path, target_lang: str = "zh-cn") -> dict:
    output_path = output_dir / path.relative_to(input_dir)
    if channel_hint == primary_channel:
        preferred_primary = primary_channel
        preferred_fallback = fallback_channel
    else:
        preferred_primary = channel_hint
        preferred_fallback = primary_channel
    result = route_translate(
        file_path=str(path),
        output_path=str(output_path),
        dispatch_mode="primary_then_fallback",
        force_primary_channel=preferred_primary,
        force_fallback_channel=preferred_fallback,
        target_lang=target_lang,
    )
    result["assigned_channel"] = channel_hint
    result["primary_channel"] = primary_channel
    result["fallback_channel"] = fallback_channel
    result["source_path"] = str(path)
    return result


def _summarize(results: list[dict]) -> dict:
    success_count = sum(1 for item in results if item.get("success"))
    failed_count = len(results) - success_count
    return {
        "success": failed_count == 0,
        "total": len(results),
        "success_count": success_count,
        "failed_count": failed_count,
        "results": results,
    }
