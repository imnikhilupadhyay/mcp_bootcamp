
from typing import Any, TypedDict, Annotated, List
from langgraph.graph.message import add_messages
from langchain_core.messages import AnyMessage

class State(TypedDict):
    question: str
    tool_decision: dict[str, Any] | None
    tool_result: Any | None
    final_response: str | None
    property_address: str | None
    messages: Annotated[List[AnyMessage], add_messages]
    