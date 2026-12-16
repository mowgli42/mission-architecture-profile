import json
from unittest.mock import patch

from map_mcp.tools import get_rules, validate_envelope


def test_malformed_json():
    res = validate_envelope("{not json")
    assert res["error"]["code"] == "MALFORMED_JSON"
    assert "{" not in res["error"]["message"]

def test_top_level_list():
    res = validate_envelope(json.dumps([]))
    assert res["error"]["code"] == "INVALID_INPUT"

def test_payload_too_large():
    big = "x" * (1024 * 1024 + 1)
    res = validate_envelope(json.dumps({"event_id": big}))
    assert res["error"]["code"] == "PAYLOAD_TOO_LARGE"

def test_internal_error():
    with patch("map_mcp.tools.read_allowed", side_effect=RuntimeError("boom secret")):
        res = get_rules()
        assert res["error"]["code"] == "INTERNAL_ERROR"
        assert "boom" not in res["error"]["message"]
