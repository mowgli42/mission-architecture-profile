import re
from pathlib import Path

import assignment_service.domain.state_machine as asm
import platform_service.domain.state_machine as psm
import task_service.domain.state_machine as tsm

from map_mcp.tools import get_state_model


def test_no_duplicated_transitions():
    for svc, mod in [("assignment", asm), ("task", tsm), ("platform", psm)]:
        res = get_state_model(svc)
        assert res["transitions"] == {s: list(tgts) for s, tgts in mod.TRANSITIONS.items()}

def test_no_transition_literals_in_source():
    src_dir = Path(__file__).resolve().parents[2] / "map_mcp"
    files = list(src_dir.glob("*.py"))
    assert files
    pattern = re.compile(r'["\'](?:PLANNED|REQUESTED|AVAILABLE)["\']\s*:')
    for py in files:
        assert not pattern.search(py.read_text())
