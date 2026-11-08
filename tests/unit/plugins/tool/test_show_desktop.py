from types import SimpleNamespace
from uuid import uuid4

import pytest
from dodaios.plugins.tool import show_desktop as module
from dodaios.core.protocols import ExecutionContext
from dodaios.core.bus import EventBus
from dodaios.core.config import SafetyConfig
from dodaios.safety.tool_executor import ToolExecutor
from dodaios.safety.risk_tier import RiskTierEvaluator
from dodaios.safety.approval import ApprovalWorkflow


@pytest.mark.parametrize('refuse', [False, True])
async def test_show_desktop_runs_once_through_executor_and_reports_os_failure(monkeypatch, refuse):
    calls = []
    monkeypatch.setattr(module.sys, 'platform', 'darwin')
    def show():
        calls.append(True)
        if refuse:
            raise OSError('Mission Control refused')
    monkeypatch.setattr(module, 'show_macos_desktop', show)
    bus = EventBus()
    executor = ToolExecutor(bus, RiskTierEvaluator(SafetyConfig(approval_mode='ask')), ApprovalWorkflow(bus))
    result = await executor.execute(module.ShowDesktopTool(), {}, user_utterance='Show my desktop')
    assert result.success == (not refuse)
    assert calls == [True]
    if not refuse:
        assert result.output['verified'] is False


def test_authentication_dialog_is_never_hidden(monkeypatch):
    monkeypatch.setattr('dodaios.platform.session_control.macos_session_blocker', lambda: None)
    monkeypatch.setattr('dodaios.platform.privileged_prompt.privileged_prompt_active', lambda: True)
    monkeypatch.setattr(module.Path, 'is_dir', lambda _: pytest.fail('Must stop before any launch probe'))
    with pytest.raises(RuntimeError, match='authentication'):
        module.show_macos_desktop()


@pytest.mark.parametrize('outcome', ['success', 'refused', 'timeout'])
def test_native_configuration_and_uncertain_launch_never_repeat(monkeypatch, outcome):
    monkeypatch.setattr('dodaios.platform.session_control.macos_session_blocker', lambda: None)
    import sys
    from types import SimpleNamespace
    monkeypatch.setattr('dodaios.platform.privileged_prompt.privileged_prompt_active', lambda: False)
    monkeypatch.setattr(module.Path, 'is_dir', lambda _: True)
    operations = []
    class Config:
        def setArguments_(self, value): operations.append(('arguments', value))
        def setCreatesNewApplicationInstance_(self, value): operations.append(('fresh', value))
        def setActivates_(self, value): operations.append(('activates', value))
    class Workspace:
        def openApplicationAtURL_configuration_completionHandler_(self, url, config, callback):
            operations.append(('launch', url))
            if outcome != 'timeout':
                callback(None, 'OS refused' if outcome == 'refused' else None)
    monkeypatch.setitem(sys.modules, 'AppKit', SimpleNamespace(
        NSWorkspace=SimpleNamespace(sharedWorkspace=lambda: Workspace()),
        NSWorkspaceOpenConfiguration=SimpleNamespace(configuration=lambda: Config())))
    monkeypatch.setitem(sys.modules, 'Foundation', SimpleNamespace(
        NSURL=SimpleNamespace(fileURLWithPath_=lambda value: value),
        NSDate=SimpleNamespace(dateWithTimeIntervalSinceNow_=lambda value: value),
        NSRunLoop=SimpleNamespace(currentRunLoop=lambda: SimpleNamespace(runUntilDate_=lambda _: None))))
    if outcome == 'success':
        module.show_macos_desktop(timeout_s=0)
    else:
        with pytest.raises(module.DesktopLaunchUncertain if outcome == 'timeout' else RuntimeError):
            module.show_macos_desktop(timeout_s=0)
    assert operations[:3] == [('arguments', ['1']), ('fresh', True), ('activates', False)]
    assert sum(op[0] == 'launch' for op in operations) == 1


async def test_uncertain_result_tells_caller_not_to_retry(monkeypatch):
    monkeypatch.setattr(module.sys, 'platform', 'darwin')
    def uncertain():
        raise module.DesktopLaunchUncertain('No confirmation')
    monkeypatch.setattr(module, 'show_macos_desktop', uncertain)
    result = await module.ShowDesktopTool().execute({}, None)
    assert not result.success
    assert result.output == {'retry_safe': False, 'status': 'launch_uncertain'}


def test_locked_session_never_launches_mission_control(monkeypatch):
    monkeypatch.setattr('dodaios.platform.session_control.macos_session_blocker', lambda: 'Your Mac is locked')
    monkeypatch.setattr(module.Path, 'is_dir', lambda _: pytest.fail('Must stop before probing apps'))
    with pytest.raises(RuntimeError, match='locked'):
        module.show_macos_desktop()
