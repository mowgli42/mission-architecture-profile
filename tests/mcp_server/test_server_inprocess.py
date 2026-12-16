import asyncio
import json

from mcp.shared.memory import create_connected_server_and_client_session

from map_mcp.app import build_server


def test_inprocess():
    async def run():
        async with create_connected_server_and_client_session(build_server()) as client:
            tools = await client.list_tools()
            names = [t.name for t in tools.tools]
            assert len(names) == 11
            prompts = await client.list_prompts()
            assert len(prompts.prompts) == 3
            templates = await client.list_resource_templates()
            assert len(templates.resourceTemplates) == 5
            resources = await client.list_resources()
            assert any(str(r.uri) == "map://skill/map-skill" for r in resources.resources)
            res = await client.call_tool("get_state_model", {"service_name": "platform"})
            assert not res.isError
            data = json.loads(res.content[0].text)
            assert data["ok"] is True
            p = await client.get_prompt("new_service_workflow", {"service_name": "x"})
            assert "Before Implementing a Service" in p.messages[0].content.text
    asyncio.run(run())
