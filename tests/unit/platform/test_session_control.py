import sys
from types import SimpleNamespace
import pytest
from dodaios.platform.session_control import macos_session_blocker
from dodaios.cu.direct import Probes, readiness


@pytest.mark.parametrize('session,fragment', [
    ({'CGSSessionScreenIsLocked': True, 'kCGSSessionOnConsoleKey': True}, 'locked'),
    ({'kCGSSessionOnConsoleKey': False}, 'not the active desktop'),
    ({}, 'No logged-in'),
    ({'kCGSSessionOnConsoleKey': True}, None),
])
def test_native_session_states(monkeypatch, session, fragment):
    monkeypatch.setitem(sys.modules, 'Quartz', SimpleNamespace(CGSessionCopyCurrentDictionary=lambda: session))
    result = macos_session_blocker()
    assert result is None if fragment is None else fragment in result


def test_unknown_session_fails_closed_without_permission_prompt(monkeypatch):
    def unavailable(): raise RuntimeError('Window server unavailable')
    monkeypatch.setitem(sys.modules, 'Quartz', SimpleNamespace(CGSessionCopyCurrentDictionary=unavailable))
    assert 'not a request to grant' in macos_session_blocker()


def test_locked_desktop_never_reaches_permission_or_input_probes():
    def unexpected(*args): pytest.fail('No further probe/action allowed while locked')
    probes=Probes(platform=lambda:'darwin', display_present=unexpected,is_wayland=unexpected,
        macos_missing=unexpected,secure_desktop=unexpected,foreground_elevated=unexpected,
        process_elevated=unexpected,secure_input=unexpected,session_blocker=lambda:'Mac is locked')
    blocked=readiness(probes,enabled=True,need_input=True,need_typing=True)
    assert blocked.code=='desktop_session_unavailable'
    assert not blocked.permissions
