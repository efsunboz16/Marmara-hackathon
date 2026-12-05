"""Tek tip hata gövdesi: {"error": {"code", "message", "field"}} (ARCHITECTURE §12)."""

HTTP_STATUS = {
    "NO_FACE": 422,
    "MISSING_FILE": 422,
    "BAD_REQUEST": 422,
    "BAD_FILE_TYPE": 415,
    "FILE_TOO_LARGE": 413,
    "JOB_NOT_FOUND": 404,
    "FILE_NOT_FOUND": 404,
    "JOB_NOT_READY": 409,
    "PIPELINE_FAILED": 500,
    "BUSY": 429,
}


class ApiError(Exception):
    def __init__(self, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.field = field
        self.status = HTTP_STATUS.get(code, 400)

    def body(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "field": self.field}}
