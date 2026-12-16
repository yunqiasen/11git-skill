from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import uuid

from .config import atomic_json


class Receipt:
    def __init__(self, config, operation, request):
        self.directory = Path(config["state_dir"]).expanduser().resolve() / "tasks" / uuid.uuid4().hex
        self.path = self.directory / "receipt.json"
        self.value = {"protocol_version": 1, "task_id": self.directory.name,
                      "operation": operation, "status": "running", "request": request,
                      "created_at": datetime.now(timezone.utc).isoformat(),
                      "items": [], "completeness": {}, "statistics": {}, "warnings": [],
                      "receipt": str(self.path)}
        self.save()

    def save(self, **values):
        self.value.update(values)
        self.value["updated_at"] = datetime.now(timezone.utc).isoformat()
        atomic_json(self.path, self.value, private=True)
        return self.value

    def fail(self, error):
        error.receipt = str(self.path)
        self.save(status="interrupted" if error.exit_code == 130 else "failed", error=error.as_dict())
        return error
