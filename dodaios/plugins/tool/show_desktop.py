"""Show the desktop through the OS, without minimizing or closing documents."""
from __future__ import annotations

import asyncio
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from dodaios.core.protocols import ToolResult


def show_macos_desktop() -> None:
    from dodaios.platform.privileged_prompt import privileged_prompt_active
    if privileged_prompt_active():
        raise RuntimeError('Finish the macOS authentication dialog first; it will not be answered or hidden for you.')
    app = Path('/System/Applications/Mission Control.app')
    if not app.is_dir():
        raise RuntimeError('macOS Mission Control is unavailable. No keyboard fallback was attempted.')
    # A full-screen app's Space may ignore Show Desktop. Bring Finder's
    # desktop Space forward first, without closing or minimizing documents.
    subprocess.run(['open', '-a', 'Finder'], shell=False, check=True,
                   capture_output=True, timeout=10)
    from AppKit import NSWorkspace
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        front = NSWorkspace.sharedWorkspace().frontmostApplication()
        if front is not None and str(front.bundleIdentifier()) == 'com.apple.finder':
            break
        time.sleep(.05)
    else:
        raise RuntimeError('Finder did not become active; no desktop toggle was attempted.')
    time.sleep(.35)  # Allow the native Space transition to settle.
    # Verified against this Mac's Mission Control notification table: mode 1
    # is com.apple.showdesktop.awake; mode 2 is front-application Expose.
    # Use Launch Services, not synthetic
    # input, private credential access or a System Events permission bypass.
    subprocess.run(['open', '-n', '-a', str(app), '--args', '1'], shell=False,
                   check=True, capture_output=True, timeout=10)


class ShowDesktopTool:
    name = 'show_desktop'
    risk_tier = 'monitor'
    description = ('Show the Mac desktop by moving windows aside with Mission Control. '
                   'Use when asked show my desktop or minimize everything to see the desktop. '
                   'Preserves documents. Do not repeat blindly: this OS action toggles; '
                   'check a fresh screenshot before claiming the desktop is visible.')
    schema = {'type': 'object', 'properties': {}, 'additionalProperties': False}

    async def execute(self, args: dict[str, Any], ctx: Any) -> ToolResult:
        if sys.platform != 'darwin':
            return ToolResult(False, None, error='This native desktop action currently supports macOS only.')
        try:
            await asyncio.to_thread(show_macos_desktop)
            return ToolResult(True, {'launch_accepted': True, 'verified': False,
                'message': 'macOS accepted Show Desktop. Check a fresh screenshot before claiming it is visible. Do not repeat automatically.'})
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            return ToolResult(False, None, error=f'Show Desktop failed: {exc}')
