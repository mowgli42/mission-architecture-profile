import logging
from collections.abc import Callable
from functools import wraps
from typing import Any

logger = logging.getLogger(__name__)

class McpToolError(Exception):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

def error_response(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message, "details": details}}

def safe_tool(func: Callable) -> Callable:
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except McpToolError as e:
            return error_response(e.code, e.message, e.details)
        except Exception:
            logger.exception("Unexpected server error in tool %s", func.__name__)
            return error_response("INTERNAL_ERROR", "Unexpected server error")
    return wrapper
