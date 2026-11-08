"""Read-only macOS session gate for desktop operations, separate from TCC."""
from __future__ import annotations


def macos_session_blocker() -> str | None:
    """Never treat a lock screen or absent console as a missing permission."""
    try:
        import Quartz
        session = Quartz.CGSessionCopyCurrentDictionary()
        if not session:
            return 'No logged-in graphical desktop is available.'
        if session.get('CGSSessionScreenIsLocked'):
            return 'Your Mac is locked. Unlock it with the normal login controls (Touch ID or password), then try again. The assistant will not enter credentials.'
        if session.get('kCGSSessionOnConsoleKey') is False:
            return 'This login session is not the active desktop. Switch to it before asking for computer control.'
        return None
    except Exception:
        return 'The desktop session could not be verified. Computer control stopped before acting; this is not a request to grant more permissions.'
