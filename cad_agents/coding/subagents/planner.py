"""planner sub-agent."""

import json
import logging

from cad_agents.shared.contracts import AgentHandoff, TaskPlan
from cad_agents.shared.llm import get_chat_model
from cad_config.settings import get_settings
from langchain_core.messages import HumanMessage, SystemMessage

logger = logging.getLogger(__name__)


async def run(state: dict) -> AgentHandoff:
    change_request = state.get("change_request", "")
    stack = state.get("stack_summary") or {}
    analysis = ""
    for h in state.get("handoffs", []):
        if h.get("source_agent") == "repo_analyst":
            analysis = h.get("payload", {}).get("analysis", "")

    llm = get_chat_model()
    settings = get_settings()

    if settings.anthropic_api_key:
        resp = await llm.ainvoke(
            [
                SystemMessage(
                    content=(
                        "Create an implementation plan as JSON with keys: "
                        "steps (list of strings), rationale (string). "
                        "Return ONLY valid JSON."
                    )
                ),
                HumanMessage(
                    content=(
                        f"Change request: {change_request}\n"
                        f"Stack: {json.dumps(stack)}\n"
                        f"Analysis:\n{analysis}"
                    )
                ),
            ]
        )
        try:
            plan_data = json.loads(str(resp.content))
        except json.JSONDecodeError:
            plan_data = {
                "steps": [str(resp.content)[:500]],
                "rationale": "LLM plan",
            }
    else:
        plan_data = {
            "steps": [
                "Review repository structure",
                "Consult documentation for stack versions",
                "Implement requested changes",
                "Review and summarize diffs",
            ],
            "rationale": "Default plan (mock LLM)",
        }

    plan = TaskPlan(**plan_data)
    return AgentHandoff(
        source_agent="planner",
        status="ok",
        summary=f"Plan with {len(plan.steps)} steps",
        payload=plan.model_dump(),
        target_agent="coder",
    )
