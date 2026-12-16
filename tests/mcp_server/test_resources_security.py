from map_mcp.resources import read_doc, read_openspec, read_schema
from map_mcp.tools import list_contracts


def test_traversal_encoded():
    res = read_openspec("..%2F..%2Fetc")
    assert "UNKNOWN_RESOURCE" in res

def test_traversal_dotdot():
    res = read_openspec("../x")
    assert "UNKNOWN_RESOURCE" in res

def test_nonexistent_cap():
    res = read_openspec("nonexistent-cap")
    assert "UNKNOWN_RESOURCE" in res

def test_read_doc_traversal():
    res = read_doc("../../etc/passwd")
    assert "UNKNOWN_RESOURCE" in res

def test_read_schema_actor_context():
    content = read_schema("actor-context")
    assert '"auth_method"' in content

def test_read_openspec_mcp_server():
    content = read_openspec("mcp-server")
    assert "MCP Server" in content

def test_list_contracts_uris():
    res = list_contracts()
    uris = [r["uri"] for r in res["resources"]]
    assert "map://openspec/mcp-server" in uris
    assert "map://services/platform/state-model" in uris
