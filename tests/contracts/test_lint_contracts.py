"""Contract linter: the repo's contracts pass, drift in code/schemas/docs fails with the right rule."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from map_contracts.lint import compatibility, lint, load_system  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


def rules(result):
    return sorted({f.rule for f in result.findings})


def test_repo_contracts_are_clean():
    result = lint(ROOT)
    assert [str(f) for f in result.findings] == []
    assert {c.id for c in result.contracts} == {"assignment-service", "task-service", "platform-service", "debrief-service"}


def test_enum_from_reads_the_real_state_machines():
    result = lint(ROOT)
    assert result.dictionary["task_status"]["enum"][0] == "PLANNED"
    assert "RELEASED" in result.dictionary["assignment_status"]["enum"]
    assert result.dictionary["actor.kind"]["enum"] == ["human_operator", "service_account", "ai_agent", "system"]


def test_detection_fusion_ok_fixture_is_clean():
    assert lint(ROOT, FIXTURES / "detection_fusion_ok/contracts").findings == []


def test_detection_fusion_mismatch_fails_with_each_problem():
    found = {(f.rule, f.message.split(":")[0]) for f in lint(ROOT, FIXTURES / "detection_fusion_mismatch/contracts").findings}
    assert found == {
        ("C003", "message ThreatDetected.confidence"),
        ("C004", "message ThreatDetected.threat_class"),
        ("C005", "consumes 'ThreatAssessed' but no contract produces it"),
        ("C006", "ThreatDetected.location.lon"),
        ("C007", "ThreatDetected.confidence"),
        ("C008", "ThreatDetected.detected_at"),
    }


def test_pairwise_compatibility():
    sys_ = lint(ROOT, FIXTURES / "detection_fusion_mismatch/contracts")
    pair = compatibility(sys_, "detection-service", "fusion-service")
    assert {f.rule for f in pair} == {"C006", "C007", "C008"}
    assert compatibility(lint(ROOT), "task-service", "debrief-service") == []
    assert compatibility(lint(ROOT), "nope", "debrief-service")[0].rule == "C005"


def test_cli_exit_codes_and_output_format():
    script = [sys.executable, str(ROOT / "scripts/lint_contracts.py")]
    assert subprocess.run(script, capture_output=True, text=True).returncode == 0
    bad = subprocess.run(script + ["--contracts", str(FIXTURES / "detection_fusion_mismatch/contracts")], capture_output=True, text=True)
    assert bad.returncode == 1
    lines = bad.stdout.strip().splitlines()
    assert len(lines) == 6 and all(re.match(r"^\S+CONTRACT\.md: C00\d: ", ln) for ln in lines)


# ---- drift in a copy of the repo is caught ----

@pytest.fixture
def repo(tmp_path):
    for d in ("contracts", "schemas", "services"):
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__", "*.db", "*.jsonl"))
    return tmp_path


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text, old
    path.write_text(text.replace(old, new, 1))


TASK_MAIN = "services/task-service/src/task_service/main.py"
TASK_CONTRACT = "contracts/task-service/CONTRACT.md"


@pytest.mark.parametrize("path, old, new, rule", [
    # code grows a request field the contract doesn't list
    (TASK_MAIN, "    title: str = Field(..., min_length=1)\n", "    title: str = Field(..., min_length=1)\n    priority: int = 0\n", "C011"),
    # code makes a request field optional
    (TASK_MAIN, "    title: str = Field(..., min_length=1)", "    title: str = Field(default='x')", "C011"),
    # event payload gains a key not in the contract
    (TASK_MAIN, '"version": version,\n    }', '"version": version,\n        "priority": 1,\n    }', "C011"),
    # response drops a key
    (TASK_MAIN, '            "title": row[1],\n', "", "C011"),
    # contract field type disagrees with dictionary and schema
    (TASK_CONTRACT, "  - name: version\n    type: integer\n    required: true\n    notes: entity version", "  - name: version\n    type: string\n    required: true\n    notes: entity version", "C003"),
    # const outside the dictionary enum
    (TASK_CONTRACT, "const: Task", "const: Tsk", "C004"),
    # human table drifts from front matter
    (TASK_CONTRACT, "| `title` | string | yes | `title` |  |\n", "", "C012"),
    # diagram uses an undeclared endpoint and an unknown participant
    (TASK_CONTRACT, "GW->>SVC: POST /tasks\n", "GW->>SVC: POST /nope\n", "C010"),
    (TASK_CONTRACT, "participant R as mcp-reader", "participant R as ghost-service", "C009"),
    # dictionary entry removed
    ("contracts/data-dictionary.md", "  title:\n", "  title_removed:\n", "C002"),
    # enum_from points at a moved symbol
    ("contracts/data-dictionary.md", "state_machine.py#TRANSITIONS", "state_machine.py#MISSING", "C013"),
    # producer drops a field debrief requires
    ("contracts/platform-service/CONTRACT.md", "  - name: occurred_at\n    type: string\n    required: true\n", "  - name: occurred_at\n    type: string\n    required: false\n", "C008"),
])
def test_drift_is_caught(repo, path, old, new, rule):
    assert lint(repo).findings == []
    edit(repo / path, old, new)
    assert rule in rules(lint(repo)), [str(f) for f in lint(repo).findings]


def test_new_state_in_code_flows_into_the_dictionary(repo):
    edit(repo / "services/task-service/src/task_service/domain/state_machine.py", '"CANCELLED": (),', '"CANCELLED": (),\n    "ARCHIVED": (),')
    assert "ARCHIVED" in lint(repo).dictionary["task_status"]["enum"]


def test_missing_front_matter_is_reported(repo):
    (repo / "contracts/broken").mkdir()
    (repo / "contracts/broken/CONTRACT.md").write_text("# no front matter\n")
    assert [f.rule for f in load_system(repo).findings] == ["C001"]


# ---- review follow-ups: nested keys, malformed input, mermaid names, $ref fragments, Optional ----

def test_nested_event_key_rename_is_caught(repo):
    edit(repo / TASK_MAIN, '"transition": {"from": from_state, "to": to_state, "reason": reason}',
         '"transition": {"from": from_state, "to": to_state, "reason_code": reason}')
    msgs = [f.message for f in lint(repo).findings]
    assert any("transition.reason: missing from" in m for m in msgs), msgs
    assert any("transition.reason_code: missing from contract" in m for m in msgs), msgs


def test_actor_context_schema_drift_is_caught(repo):
    edit(repo / "schemas/common/actor-context.schema.json", '"auth_method"', '"auth_kind"')
    assert "C011" in rules(lint(repo))


@pytest.mark.parametrize("front", [
    "messages: oops", "messages: [1, 2]", "messages:\n  - name: X\n    fields: oops", "consumes:\n  - message: X\n    from: task-service",
])
def test_malformed_contracts_report_c001_without_crashing(repo, front):
    (repo / "contracts/bad").mkdir()
    (repo / "contracts/bad/CONTRACT.md").write_text(
        "---\ncontract: bad\nformat: map-contract/1\nversion: 1.0.0\nkind: service\nproduces: []\n" + front + "\n---\n")
    found = lint(repo).findings
    assert found and all(f.rule == "C001" for f in found), [str(f) for f in found]


def test_unaliased_hyphenated_mermaid_names_are_checked(repo):
    edit(repo / TASK_CONTRACT, "    SVC-)DJ: StateTransitioned\n", "    task-service-)debrief-service: NotAnEvent\n")
    assert any("NotAnEvent" in f.message for f in lint(repo).findings)


def test_ref_fragments_and_array_items(tmp_path):
    from map_contracts.lint import schema_fields
    (tmp_path / "defs.json").write_text('{"$defs": {"Pos": {"type": "object", "required": ["lat"], "properties": {"lat": {"type": "number"}}}}}')
    (tmp_path / "s.json").write_text('{"type": "object", "required": ["pos", "hits"], "properties": {'
                                      '"pos": {"$ref": "defs.json#/$defs/Pos"},'
                                      '"hits": {"type": "array", "items": {"$ref": "#/$defs/Hit"}}},'
                                      '"$defs": {"Hit": {"type": "object", "properties": {"id": {"type": "string"}}}}}')
    types, required, _ = schema_fields(tmp_path / "s.json")
    assert types["pos.lat"] == "number" and "pos.lat" in required
    assert types["hits"] == "array" and types["hits[].id"] == "string"


def test_pydantic_optional_and_annotated(tmp_path):
    from map_contracts.lint import pydantic_fields
    (tmp_path / "m.py").write_text(
        "from typing import Annotated, ClassVar, Optional\nimport pydantic\n"
        "class Base(pydantic.BaseModel):\n    a: int\n"
        "class M(Base):\n    b: Optional[str] = None\n    c: Annotated[float, 'x'] = pydantic.Field(...)\n"
        "    d: ClassVar[int] = 1\n    e: str | None = pydantic.Field(default=None)\n")
    assert pydantic_fields(tmp_path / "m.py", "M") == {
        "a": ("integer", True), "b": ("string", False), "c": ("number", True), "e": ("string", False)}


def test_blank_mermaid_label_is_a_finding_not_a_crash(repo):
    edit(repo / TASK_CONTRACT, "    SVC-)DJ: StateTransitioned\n", "    SVC-)DJ:   \n")
    assert "C010" in rules(lint(repo))
