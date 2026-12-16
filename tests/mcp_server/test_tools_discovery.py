import platform_service.domain.state_machine as platform_sm

from map_mcp.tools import get_state_model


def test_platform_state_model():
    res = get_state_model("platform")
    assert res["ok"] is True
    assert res["initial_state"] == "AVAILABLE"
    assert res["transitions"] == {s: list(tgts) for s, tgts in platform_sm.TRANSITIONS.items()}

def test_unknown_service():
    res = get_state_model("mission")
    assert res["ok"] is False
    assert res["error"]["code"] == "UNKNOWN_SERVICE"
    assert res["error"]["details"]["allowed"] == ["assignment", "task", "platform"]

def test_alias_task_service():
    res = get_state_model("task-service")
    assert res["ok"] is True
    assert res["service"] == "task"
