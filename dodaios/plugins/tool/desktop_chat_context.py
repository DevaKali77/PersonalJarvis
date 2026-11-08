"""Read the visible, selected desktop chat without capture or model calls."""
from __future__ import annotations

from typing import Any
from dodaios.core.protocols import ToolResult


def read_current_chat() -> dict[str, Any]:
    import sys
    if sys.platform != 'darwin':
        raise ValueError('Native current-chat discovery is currently available on macOS only.')
    from AppKit import NSWorkspace
    import ApplicationServices as ax
    from dodaios.vision.ax_tree import _ax_copy_attr
    from dodaios.cu.named_chat import selected_chat_titles
    from dodaios.cu.target_guard import read_foreground_target

    before = read_foreground_target()
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    # The unified ChatGPT desktop client also uses com.openai.codex. A bundle
    # identity establishes the app, not whether Chat/Work/Codex mode is active.
    names = {'com.openai.codex': 'ChatGPT', 'com.openai.chat': 'ChatGPT'}
    bundle = str(app.bundleIdentifier()) if app else ''
    if bundle not in names or before.window is None or app.processIdentifier() != before.window.pid:
        raise ValueError('Show the intended ChatGPT or Codex chat first; the foreground app is different.')
    root = ax.AXUIElementCreateApplication(before.window.pid)
    window = _ax_copy_attr(root, 'AXFocusedWindow')
    titles = selected_chat_titles(window, _ax_copy_attr) if window is not None else []
    if len(titles) != 1:
        raise ValueError('The selected chat is unreadable or ambiguous. No chat was guessed.')
    after = read_foreground_target()
    if before.signature != after.signature:
        raise ValueError('The foreground window changed while reading the chat. Try again with it visible.')
    return {'application': names[bundle], 'target_chat': titles[0],
            'window_signature': before.signature, 'verified_selected': True,
            'bundle_id': bundle, 'mode_verified': False,
            'message_sent': False}


class DesktopChatContextTool:
    name = 'desktop_chat_context'
    risk_tier = 'safe'
    description = ('Identify the currently visible selected ChatGPT/Codex desktop chat when the user '
                   'says this chat or select that. Read-only, local accessibility metadata; never '
                   'guesses from a list of chats. Returns title and desktop app; a unified app '
                   'bundle does not verify Chat/Work/Codex mode. Do not infer a mode or send from this result alone. '
                   'If unavailable, use computer to show/select the intended chat and retry.')
    schema = {'type': 'object', 'properties': {}, 'additionalProperties': False}

    async def execute(self, args: dict[str, Any], ctx: Any) -> ToolResult:
        import asyncio
        try:
            result = await asyncio.to_thread(read_current_chat)
            return ToolResult(True, result)
        except Exception as exc:
            return ToolResult(False, None, error=str(exc))
