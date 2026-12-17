from mcp.server.fastmcp import FastMCP

from map_mcp import contract_tools, prompts, resources, tools
from map_mcp.live_config import load_live_config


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
    mcp.tool()(contract_tools.list_service_contracts)
    mcp.tool()(contract_tools.get_service_contract)
    mcp.tool()(contract_tools.check_contract_compatibility)
    mcp.tool()(contract_tools.lint_contract_draft)

    cfg = load_live_config()
    if cfg.mode != "off":
        from map_mcp import live_tools
        mcp.tool()(live_tools.get_assignment)
        mcp.tool()(live_tools.list_assignments)
        mcp.tool()(live_tools.get_task)
        mcp.tool()(live_tools.get_platform)
        mcp.tool()(live_tools.preflight_transition)
        mcp.tool()(live_tools.get_live_config)

    # Resources
    mcp.resource("map://docs/{name}")(resources.read_doc)
    mcp.resource("map://skill/map-skill")(resources.read_skill)
    mcp.resource("map://schemas/{name}")(resources.read_schema)
    mcp.resource("map://services/{service}/service-md")(resources.read_service_md)
    mcp.resource("map://services/{service}/state-model")(resources.read_state_model)
    mcp.resource("map://openspec/{capability}")(resources.read_openspec)
    mcp.resource("map://contracts/{name}")(resources.read_contract)

    # Prompts
    mcp.prompt()(prompts.classify_component)
    mcp.prompt()(prompts.new_service_workflow)
    mcp.prompt()(prompts.review_event_payload)

    return mcp
