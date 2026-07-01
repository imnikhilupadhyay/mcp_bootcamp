
from typing import Dict, Any
from pydantic import Field, BaseModel

class ToolDecision(BaseModel):
    tool_name: str = Field(description="Tool that needs to be called")
    arguments: Dict[str, str] = Field(
        default_factory=dict,
        description="Arguments passed to the tool"
    )

class UserQuery(BaseModel):
    question: str
    thread_id: str | None = None

class ResumeQuery(BaseModel):
    answer: str
    