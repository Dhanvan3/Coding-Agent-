"""Inter-agent communication contracts."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class StackSummary(BaseModel):
    language: str = "unknown"
    framework: str = "unknown"
    versions: dict[str, str] = Field(default_factory=dict)
    manifest_files: list[str] = Field(default_factory=list)


class TaskPlan(BaseModel):
    steps: list[str] = Field(default_factory=list)
    rationale: str = ""


class AgentHandoff(BaseModel):
    source_agent: str
    target_agent: str | None = None
    status: Literal["ok", "needs_input", "error", "skipped"] = "ok"
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)
    artifacts: list[str] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()
