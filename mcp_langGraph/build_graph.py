
from langgraph.graph import StateGraph, START
from langgraph.checkpoint.memory import InMemorySaver

from graph_state import State
from nodes import route_manager_agent, call_mcp_tool, synthesize_agent, ask_property_human

def build_agent_graph():
    
    builder = StateGraph(State)
    builder.add_node("route_manager_agent", route_manager_agent)
    builder.add_node("call_mcp_tool", call_mcp_tool)
    builder.add_node("synthesize_agent", synthesize_agent)
    builder.add_node("ask_property_human", ask_property_human)

    builder.add_edge(START, "route_manager_agent")

    checkpointer = InMemorySaver()

    graph = builder.compile(checkpointer=checkpointer)

    return graph
