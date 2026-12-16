MAX_JSON_BYTES = 1_048_576
MAX_EVENTS = 10_000
MAX_NAME_LEN = 128
MAX_FILE_BYTES = 1_048_576

MAX_RESPONSE_BYTES = 1_048_576
LIST_DEFAULT_LIMIT = 100
LIST_MAX_LIMIT = 500
MAX_ID_LEN = 128

from map_mcp.errors import McpToolError


def check_name(s: str, name: str) -> str:
    check_string_size(s, MAX_NAME_LEN, name)
    return s

def check_string_size(s: str, limit: int = MAX_JSON_BYTES, name: str = "Payload") -> None:
    if not isinstance(s, str):
        raise McpToolError("INVALID_INPUT", f"{name} must be a string")
    if not s:
        raise McpToolError("INVALID_INPUT", f"{name} cannot be empty")
    if len(s.encode("utf-8")) > limit:
        raise McpToolError("PAYLOAD_TOO_LARGE", f"{name} exceeds {limit} bytes limit")
