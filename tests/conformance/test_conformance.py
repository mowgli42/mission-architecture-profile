import json, uuid
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator, FormatChecker
from assignment_service.application.handlers import transition as assignment_transition
from assignment_service.contracts.commands import TransitionCommand as AssignmentCommand
from assignment_service.infrastructure.repository import Repository as AssignmentRepository
from task_service.application.handlers import transition as task_transition
from task_service.contracts.commands import TransitionCommand as TaskCommand
from task_service.infrastructure.repository import Repository as TaskRepository

ROOT=Path(__file__).resolve().parents[2]
SCHEMA=json.loads((ROOT/"schemas/events/state-transition-event.schema.json").read_text())
VALIDATOR=Draft202012Validator(SCHEMA, format_checker=FormatChecker())

@pytest.mark.parametrize("repo_cls,handler,command_cls,initial,target,kind", [
 (AssignmentRepository,assignment_transition,AssignmentCommand,"REQUESTED","ASSIGNED","Assignment"),
 (TaskRepository,task_transition,TaskCommand,"PLANNED","ASSIGNED","Task")])
def test_event_schema_atomicity_and_context(repo_cls,handler,command_cls,initial,target,kind):
    repo=repo_cls(); repo.create("entity-1",initial)
    command=command_cls(command_id="cmd-1",entity_id="entity-1",target_state=target,actor_type="operator",actor_id="op-1",reason_code="ACCEPTED_BY_AUTHORITY",correlation_id="corr-1",causation_id="cause-1")
    result=handler(repo,command); event=result["event"]
    VALIDATOR.validate(event)
    assert event["correlation_id"] == "corr-1" and event["causation_id"] == "cause-1"
    assert repo.get("entity-1")["state"] == target
    assert len(repo.events("entity-1")) == 1

@pytest.mark.parametrize("repo_cls,handler,command_cls,initial,invalid", [
 (AssignmentRepository,assignment_transition,AssignmentCommand,"REQUESTED","RELEASED"),
 (TaskRepository,task_transition,TaskCommand,"PLANNED","COMPLETED")])
def test_invalid_transition_does_not_mutate_state_or_emit(repo_cls,handler,command_cls,initial,invalid):
    repo=repo_cls(); repo.create("entity-2",initial)
    command=command_cls(command_id="cmd-2",entity_id="entity-2",target_state=invalid,actor_type="operator",actor_id="op-1",reason_code="TEST",correlation_id="corr-2",causation_id="cause-2")
    with pytest.raises(ValueError): handler(repo,command)
    assert repo.get("entity-2")["state"] == initial
    assert repo.events("entity-2") == []
