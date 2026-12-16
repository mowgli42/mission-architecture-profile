import asyncio
import importlib
import os
import sys
import tempfile
from pathlib import Path

from mcp.client.stdio import stdio_client

from mcp import ClientSession, StdioServerParameters

ROOT = Path(__file__).resolve().parents[2]

def test_bootstrap_plain_start():
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    async def run(cwd):
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "mcp" / "server.py")], cwd=str(cwd), env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert len(tools.tools) == 11
    asyncio.run(run(ROOT))
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(Path(tmp)))

def test_bootstrap_fastmcp_site_packages():
    mod = importlib.import_module("mcp.server.fastmcp")
    assert "site-packages" in mod.__file__
