# MAP Reference Implementation Artifacts

This contribution adds two Python 3.12/FastAPI reference services, a read-only MCP server, conformance tests, pure debrief reconstruction functions, an expanded AI Skill, and OpenSpec lifecycle/observability scenarios.

Install dependencies with `pip install -r requirements.txt`. Run all tests with `pytest services/assignment-service/tests services/task-service/tests tests/conformance debrief/test_reconstruct.py`.

Run the MCP server with `python mcp/server.py` after installing requirements. It reads repository specifications and caller-supplied event data only; it does not connect to mission data.

The service reference adapters use SQLite. The state row and outbox event are written in one database transaction. A separate transport publisher is intentionally not implemented in this reference skeleton.
