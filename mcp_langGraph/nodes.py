import json
from typing import Any, Literal

from langgraph.graph import END
from langchain_core.runnables import RunnableConfig

from fastapi import HTTPException
from jsonschema import validate, ValidationError
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import AIMessage
from langgraph.types import Command, interrupt

from data_model import ToolDecision
from graph_state import State
from prompts import router_prompt_template, synthesizer_prompt_template


def get_runtime(config: dict):
    configurable = config.get("configurable", {})
    return configurable["llm"], configurable["mcp_manager"]


def has_property_address(state: State) -> bool:
    if state.get("property_address"):
        return True

    question = state["question"].lower()

    property_keywords = [
        "evergreen",
        "terrace",
        "property",
        "house",
        "home",
        "address",
    ]

    return any(keyword in question for keyword in property_keywords)


async def route_manager_agent(
    state: State,
    config: RunnableConfig,
) -> Command[Literal["ask_property_human", "call_mcp_tool"]]:

    if not has_property_address(state):
        return Command(
            goto="ask_property_human",
            update={
                "tool_decision": None,
            },
        )

    llm, mcp_manager = get_runtime(config)

    tools_description = [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.inputSchema,
        }
        for tool in mcp_manager.tools
    ]

    prompt = ChatPromptTemplate.from_template(router_prompt_template)

    router_llm = llm.with_structured_output(
        ToolDecision,
        method="function_calling",
    )

    decision: ToolDecision = await (prompt | router_llm).ainvoke(
        {
            "question": state["question"],
            "property_address": state.get("property_address"),
            "tools": json.dumps(tools_description, indent=2),
        }
    )

    return Command(
        goto="call_mcp_tool",
        update={
            "tool_decision": decision.model_dump(),
            "messages": [AIMessage(json.dumps(decision.model_dump(), indent=2))]
        },
    )


def ask_property_human(
    state: State,
) -> Command[Literal["route_manager_agent"]]:

    property_address = interrupt(
        {
            "type": "missing_property",
            "message": "Which property address should I use?",
            "example": "742 Evergreen Terrace",
        }
    )

    return Command(
        goto="route_manager_agent",
        update={
            "property_address": property_address,
            "question": f"{state['question']} Property address: {property_address}",
        },
    )


def validate_tool_decision(
    decision: dict[str, Any],
    mcp_manager,
) -> dict[str, Any]:

    if not decision:
        raise HTTPException(400, "Missing tool decision")

    tool_name = decision.get("tool_name")
    arguments = decision.get("arguments", {})

    if tool_name not in mcp_manager.tool_map:
        raise HTTPException(400, f"Invalid tool selected: {tool_name}")

    schema = mcp_manager.tool_map[tool_name].inputSchema

    try:
        validate(instance=arguments, schema=schema)
    except ValidationError as e:
        raise HTTPException(
            400,
            f"Invalid arguments for {tool_name}: {e.message}",
        )

    return {
        "tool_name": tool_name,
        "arguments": arguments,
    }


async def call_mcp_tool(
    state: State,
    config: RunnableConfig,
) -> Command[Literal["synthesize_agent"]]:

    _, mcp_manager = get_runtime(config)

    decision = validate_tool_decision(
        state["tool_decision"],
        mcp_manager,
    )

    result = await mcp_manager.call_tool(
        decision["tool_name"],
        decision["arguments"],
    )

    return Command(
        goto="synthesize_agent",
        update={
            "tool_decision": decision,
            "tool_result": result.content
        },
    )


async def synthesize_agent(state: State, config: RunnableConfig) -> Command:
    llm, _ = get_runtime(config)

    prompt = ChatPromptTemplate.from_template(synthesizer_prompt_template)

    answer = await (prompt | llm | StrOutputParser()).ainvoke(
        {
            "question": state["question"],
            "decision": json.dumps(state["tool_decision"], indent=2),
            "tool_result": str(state["tool_result"]),
        }
    )

    return Command(
        goto=END,
        update={
            "final_response": answer,
            "messages": [AIMessage(content=answer)],
        },
    )