"""A named ChatGPT prompt/reply transaction owned by a tracked voice task."""
from __future__ import annotations

from typing import Any
import json

from dodaios.core.protocols import ExecutionContext, ToolResult


class ChatGPTTaskTool:
    name = "chatgpt_task"
    risk_tier = "ask"
    description = (
        "Send the exact approved prompt to a named existing ChatGPT/Codex desktop chat, "
        "wait for its completed response, and return the verified answer. Supply the exact "
        "chat title and prompt. Never infer a target chat. This is one tracked task: a pending "
        "receipt means still working, not delivered or complete. Use task_status to follow it; "
        "never repeat an uncertain submission. Existing drafts are preserved."
    )
    schema = {
        "type": "object",
        "properties": {
            "target_chat": {"type": "string", "minLength": 1},
            "prompt": {"type": "string", "minLength": 1, "maxLength": 12000},
            "application": {"type": "string", "enum": ["ChatGPT", "Codex"],
                            "description": "The desktop app owning this chat. Saved exact target aliases resolve automatically when omitted."},
        },
        "required": ["target_chat", "prompt"],
        "additionalProperties": False,
    }

    def __init__(self, dispatch: Any) -> None:
        self._dispatch = dispatch

    async def execute(self, args: dict[str, Any], ctx: ExecutionContext) -> ToolResult:
        target = str(args.get("target_chat") or "").strip()
        prompt = str(args.get("prompt") or "")
        if not target or not prompt.strip() or len(prompt) > 12000:
            return ToolResult(False, None, error="An exact existing chat title and 1–12000 character prompt are required.")
        from dodaios.cu.chatgpt_desktop_flow import dispatch_prompt_flow
        application = args.get("application")
        try:
            target, application = resolve_chat_target(target, application)
        except (ValueError, OSError) as exc:
            return ToolResult(False, None, error=str(exc))

        # The supervisor owns ask-tier approval; the transaction's mutations
        # each retain ToolExecutor, foreground checks and exactly-once rules.
        return await dispatch_prompt_flow(
            self._dispatch, ctx, prompt=prompt, target=target, timeout_s=300,
            application=application,
            language=str(ctx.config.get("output_language") or "en"),
        )


def resolve_chat_target(target: str, application: str | None) -> tuple[str, str]:
    """Use only explicitly saved exact aliases; never fuzzy-match private chats."""
    from dodaios.core.paths import user_data_dir
    path = user_data_dir() / "desktop-chat-targets.json"
    if path.exists():
        try:
            records = json.loads(path.read_text())
            if not isinstance(records, dict):
                raise ValueError("Expected an object")
            matches = [value for key, value in records.items() if key.casefold() == target.casefold()]
            if len(matches) > 1:
                raise ValueError("Ambiguous saved target")
            if matches:
                record = matches[0]
                saved_app, saved_title = record["application"], record["title"]
                if application and application != saved_app:
                    raise ValueError("Requested app conflicts with the saved chat target")
                target, application = saved_title, saved_app
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Saved desktop chat target cannot be verified: {exc}") from exc
    application = application or "ChatGPT"
    if application not in {"ChatGPT", "Codex"} or not isinstance(target, str) or not target.strip():
        raise ValueError("A valid exact chat title and ChatGPT or Codex application are required")
    return target, application
