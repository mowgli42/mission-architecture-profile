from mcp.server.fastmcp import FastMCP

from map_mcp import prompts, resources, tools


def build_server() -> FastMCP:
    mcp = FastMCP("Mission Architecture Profile")

    # Tools
    mcp.tool()(tools.list_services)
    mcp.tool()(tools.get_rules)
    mcp.tool()(tools.get_service_template)
    mcp.tool()(tools.get_state_model)
    mcp.tool()(tools.get_event_schema)
    mcp.tool()(tools.list_contracts)
    mcp.tool()(tools.validate_transition)
    mcp.tool()(tools.validate_envelope)
    mcp.tool()(tools.validate_actor)
    mcp.tool()(tools.validate_state_transition_event)
    mcp.tool()(tools.reconstruct_entity)

    # Resources
    mcp.resource("map://docs/{name}")(resources.read_doc)
    mcp.resource("map://skill/map-skill")(resources.read_skill)
    mcp.resource("map://schemas/{name}")(resources.read_schema)
    mcp.resource("map://services/{service}/service-md")(resources.read_service_md)
    mcp.resource("map://services/{service}/state-model")(resources.read_state_model)
    mcp.resource("map://openspec/{capability}")(resources.read_openspec)

    # Prompts
    mcp.prompt()(prompts.classify_component)
    mcp.prompt()(prompts.new_service_workflow)
    mcp.prompt()(prompts.review_event_payload)

    return mcp
