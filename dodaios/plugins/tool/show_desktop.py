"""Show the desktop through Mission Control without closing documents."""
from __future__ import annotations

import asyncio
import sys
import threading
import time
from pathlib import Path
from typing import Any

from dodaios.core.protocols import ToolResult


class DesktopLaunchUncertain(RuntimeError):
    """The OS request was made but its completion was not confirmed."""


def show_macos_desktop(*, timeout_s: float = 4) -> None:
    from dodaios.platform.session_control import macos_session_blocker
    blocked = macos_session_blocker()
    if blocked:
        raise RuntimeError(blocked)
    from dodaios.platform.privileged_prompt import privileged_prompt_active
    if privileged_prompt_active():
        raise RuntimeError('Finish the macOS authentication dialog first; it will not be answered or hidden for you.')
    app = Path('/System/Applications/Mission Control.app')
    if not app.is_dir():
        raise RuntimeError('macOS Mission Control is unavailable. No keyboard fallback was attempted.')

    from AppKit import NSWorkspace, NSWorkspaceOpenConfiguration
    from Foundation import NSDate, NSRunLoop, NSURL

    # Use the supported Cocoa launcher with explicit arguments and a fresh
    # instance. On the audited Mac, mode 1 selects Show Desktop; mode 2 selects
    # front-app Expose. The command-line launch did not produce the desktop,
    # while this configuration was verified on the device. Do not directly
    # execute the protected system binary or emulate a keyboard shortcut.
    config = NSWorkspaceOpenConfiguration.configuration()
    config.setArguments_(['1'])
    config.setCreatesNewApplicationInstance_(True)
    config.setActivates_(False)
    finished = threading.Event()
    errors: list[str] = []

    def completed(_app: Any, error: Any) -> None:
        if error is not None:
            errors.append(str(error))
        finished.set()

    NSWorkspace.sharedWorkspace().openApplicationAtURL_configuration_completionHandler_(
        NSURL.fileURLWithPath_(str(app)), config, completed)
    deadline = time.monotonic() + timeout_s
    while not finished.is_set():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise DesktopLaunchUncertain('macOS did not confirm the launch. Check the desktop before any further action; do not retry automatically.')
        # Cocoa application-state notifications need a run-loop turn. This is
        # the operation's worker-thread loop, not a sleep on the app UI thread.
        NSRunLoop.currentRunLoop().runUntilDate_(
            NSDate.dateWithTimeIntervalSinceNow_(min(.05, remaining)))
    if errors:
        raise RuntimeError('macOS refused Show Desktop: ' + errors[0])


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
                'retry_safe': False,
                'message': 'macOS accepted Show Desktop. Check a fresh screenshot before claiming it is visible. Do not repeat automatically.'})
        except DesktopLaunchUncertain as exc:
            return ToolResult(False, {'retry_safe': False, 'status': 'launch_uncertain'}, error=str(exc))
        except (OSError, RuntimeError) as exc:
            return ToolResult(False, None, error=f'Show Desktop failed: {exc}')
