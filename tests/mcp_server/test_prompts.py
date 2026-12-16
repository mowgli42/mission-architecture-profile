import pytest

from map_mcp.errors import McpToolError
from map_mcp.prompts import (
    classify_component,
    new_service_workflow,
    review_event_payload,
)


def test_classify_component():
    text = classify_component("comp", "desc")
    assert "6.1" in text
    assert "Decision tree" in text

def test_new_service_workflow():
    text = new_service_workflow("x")
    assert "Before Implementing a Service" in text

def test_review_event_payload():
    text = review_event_payload("{}")
    assert "validate_envelope" in text

def test_prompt_overlong_name():
    with pytest.raises(McpToolError):
        classify_component("x" * 129, "d")
