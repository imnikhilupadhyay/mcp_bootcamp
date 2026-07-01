
from pydantic import Field, BaseModel
from typing import Dict, Any

class ToolStructure(BaseModel):
    tool_name: str = Field(description="Name of the tool")
    arguments: Dict[str, str] = Field(
        default_factory=dict,
        description="Arguments passed to the tool"
    )

class UserQuery(BaseModel):
    question: str