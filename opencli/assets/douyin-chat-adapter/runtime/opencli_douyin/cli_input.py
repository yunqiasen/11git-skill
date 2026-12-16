"""公开 CLI JSON 输入与原始记录的边界。"""
from .errors import AdapterError


def unwrap_cli_input(value):
    if not isinstance(value, dict) or "ok" not in value:
        return value
    if value.get("ok") is not True or "data" not in value:
        raise AdapterError("ARGUMENT", "输入不是成功的 OpenCLI JSON 结果，不能继续处理失败任务", 2)
    data = value["data"]
    report = data[0] if isinstance(data, list) and len(data) == 1 else data
    if isinstance(report, dict) and "items" in report:
        completeness = report.get("completeness")
        if not isinstance(completeness, dict) or completeness.get("range_complete") is not True:
            raise AdapterError("ARGUMENT", "输入回执未完成所选范围，请先处理原任务的停止原因", 2)
        data = report["items"]
    return data
