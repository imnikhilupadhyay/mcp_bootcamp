from contextlib import asynccontextmanager
from fastapi import FastAPI
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import asyncio


@asynccontextmanager
async def lifespan(app: FastAPI):
    server_params = StdioServerParameters(
        command="python",
        args=["real_estate_mcp_server.py"],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()

            app.state.mcp_session = session
            app.state.mcp_tools = tools.tools

            yield

            # after yield: shutdown cleanup happens automatically
            # ClientSession closes
            # stdio pipes close
            # MCP server subprocess stops


app = FastAPI(lifespan=lifespan)


@app.get("/price")
async def price():
    result = await app.state.mcp_session.call_tool(
        "get_market_price",
        {"address": "742 Evergreen Terrace"},
    )
    return {"result": result.content}
