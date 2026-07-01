
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from langchain_core.prompts import ChatPromptTemplate
from data_model import ToolStructure, UserQuery
from dotenv import load_dotenv
import os
import json
from jsonschema import validate, ValidationError

load_dotenv()

openai_key = os.getenv("openai_key", "")
MCP_URL = "http://127.0.0.1:8000/mcp"

llm = ChatOpenAI(model="gpt-4o-mini", api_key=openai_key, temperature=0.2)

@asynccontextmanager
async def lifespan(app: FastAPI):

    async with streamable_http_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:

            await session.initialize()

            tools = await session.list_tools()

            app.state.mcp = session
            app.state.mcp_tools = tools.tools
            app.state.mcp_tool_map = {tool.name: tool for tool in tools.tools}

            yield

app = FastAPI(lifespan=lifespan)

def validate_decision(decision: dict, tool_map: dict)-> ToolStructure:
    tool_name = decision.get("tool_name", "")
    arguments = decision.get("arguments", {})

    if tool_name not in tool_map:
        raise HTTPException(400, f"Invalid tool: {tool_name}")
    
    tool = tool_map[tool_name]
    schema = tool.inputSchema

    try:
        validate(instance=arguments, schema=schema)
    except ValidationError as e:
        raise HTTPException(400, f"Invalid args for {tool_name}: {e.message}")
    
    response: ToolStructure = {
        "tool_name": tool_name,
        "arguments": arguments
    }

    return response


async def choose_tools(question: str, tools) -> dict:
    tools_description = [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.inputSchema
        }
        for tool in tools
    ]

    prompt_template = """
        You are a tool-routing agent.

        Your job:
        Choose the best MCP tool for the user question.

        User question:
        {question}

        Available MCP tools:
        {tool_descriptions}

        Return a tool decision with:
        - tool_name: exactly one tool name from the available tools
        - arguments: JSON object matching that tool's input schema

        Rules:
        - Choose only from the available MCP tools.
        - Do not invent tool names.
        - Do not invent argument names.
        - Use the tool description and input schema to infer required arguments.
        - If the user did not provide a required argument but it can be safely inferred, infer it.
        - If required information is missing and cannot be inferred, choose the closest tool and set missing values to null.
        - Return only the structured tool decision.
    """
    PROMPT = ChatPromptTemplate.from_template(prompt_template)

    llm_structured = llm.with_structured_output(ToolStructure, method="function_calling")

    response = await (PROMPT | llm_structured).ainvoke(
        {
            "question": question,
            "tool_descriptions": tools_description
        }
    )

    return response.model_dump()

@app.get("/")
def status():
    return "FastAPI is running"

@app.get("/tools")
async def get_tools():
    return [
        {
            "name": tool.name,
            "description": tool.description
        }
        for tool in app.state.mcp_tools
    ]

@app.post("/chat")
async def chat(payload: UserQuery):
    raw_decision = await choose_tools(payload.question, app.state.mcp_tools)

    decision = validate_decision(raw_decision, app.state.mcp_tool_map)

    result = await app.state.mcp.call_tool(
        decision["tool_name"],
        decision["arguments"]
    )

    prompt_template = """
        You are a sythenizer agent.

        Your task is to take the information:
        - what tool is used.
        - result of the tool call with the arguments.
        - Use the result of the tool to create a final summary.

        tool_used:
        {decision}

        tool_result:
        {result}

        Summary: 

    """

    PROMPT = ChatPromptTemplate.from_template(prompt_template)

    response = await (PROMPT | llm | StrOutputParser()).ainvoke({
         "decision": decision,
         "result": result.content
     })
    
    return response
