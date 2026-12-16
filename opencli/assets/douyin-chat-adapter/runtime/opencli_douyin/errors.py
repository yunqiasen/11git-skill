from __future__ import annotations


class AdapterError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = 1, receipt: str | None = None):
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code
        self.receipt = receipt

    def as_dict(self):
        result = {"code": self.code, "message": str(self), "exit_code": self.exit_code}
        if self.receipt:
            result["receipt"] = self.receipt
        return result
