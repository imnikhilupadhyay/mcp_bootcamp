

from contextlib import asynccontextmanager

from fastapi import FastAPI
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


MCP_URL = "http://127.0.0.1:8000/mcp"


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with streamable_http_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()

            app.state.mcp = session
            app.state.mcp_tools = tools.tools

            yield


app = FastAPI(lifespan=lifespan)


@app.get("/tools")
async def list_tools():
    return [
        {
            "name": tool.name,
            "description": tool.description,
        }
        for tool in app.state.mcp_tools
    ]


@app.post("/price")
async def price():
    result = await app.state.mcp.call_tool(
        "get_market_price",
        {
            "address": "742 Evergreen Terrace, Austin TX 78701",
        },
    )

    return {
        "result": result.content,
    }


@app.post("/validate-offer")
async def validate_offer(role: str, offer_price: int):
    result = await app.state.mcp.call_tool(
        "validate_offer",
        {
            "role": role,
            "offer_price": offer_price,
        },
    )

    return {
        "result": result.content,
    }
