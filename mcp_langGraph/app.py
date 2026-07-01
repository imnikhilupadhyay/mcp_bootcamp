
from langgraph.types import Command
from uuid import uuid4
from fastapi import FastAPI
from contextlib import asynccontextmanager
from langchain_openai import ChatOpenAI

from data_model import UserQuery
from mcp_manager import MCPManager
from build_graph import build_agent_graph

from config import openai_key

MCP_URL = "http://127.0.0.1:8000/mcp"


@asynccontextmanager
async def lifespan(app: FastAPI):
    mcp_manager = MCPManager(MCP_URL)
    await mcp_manager.connect()

    llm = ChatOpenAI(model="gpt-4o-mini", api_key=openai_key, temperature=0.2)

    app.state.llm = llm
    app.state.mcp_manager = mcp_manager
    app.state.graph = build_agent_graph()

    yield

    await mcp_manager.close()


app = FastAPI(lifespan=lifespan)

@app.get("/")
def health():
    return {"status": "running"}


@app.get("/tools")
async def tools():
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.inputSchema,
        }
        for tool in app.state.mcp_manager.tools
    ]

@app.post("/chat")
async def chat(payload: UserQuery):

    thread_id = payload.thread_id or str(uuid4())

    config = {
        "configurable": {
            "thread_id": thread_id,
            "llm": app.state.llm,
            "mcp_manager": app.state.mcp_manager,
        }
    }

    result = await app.state.graph.ainvoke(
        {
            "question": payload.question,
            "property_address": None,
            "tool_decision": None,
            "tool_result": None,
            "final_response": None,
        },
        config=config,
    )

    if "__interrupt__" in result and result["__interrupt__"]:
        return {
            "status": "needs_human_input",
            "thread_id": thread_id,
            "interrupt": result["__interrupt__"][0].value,
        }

    return {
        "status": "completed",
        "thread_id": thread_id,
        "answer": result.get("final_response"),
        # "tool_decision": result.get("tool_decision"),
        # "tool_result": result.get("tool_result"),
        # "debug_state": result,
    }


@app.post("/resume/{thread_id}")
async def resume(thread_id: str, payload: UserQuery):
    config = {
        "configurable": {
            "thread_id": thread_id,
            "llm": app.state.llm,
            "mcp_manager": app.state.mcp_manager,
        }
    }

    result = await app.state.graph.ainvoke(
        Command(resume=payload.question),
        config=config,
    )

    if "__interrupt__" in result and result["__interrupt__"]:
        return {
            "status": "needs_human_input",
            "thread_id": thread_id,
            "interrupt": result["__interrupt__"][0].value,
        }

    return {
        "status": "completed",
        "thread_id": thread_id,
        "answer": result["final_response"],
        "tool_decision": result["tool_decision"],
        "tool_result": result["tool_result"],
    }
