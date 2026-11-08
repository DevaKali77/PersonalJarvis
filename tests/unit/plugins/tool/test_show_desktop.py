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
    monkeypatch.setattr('dodaios.platform.privileged_prompt.privileged_prompt_active', lambda: True)
    monkeypatch.setattr(module.subprocess, 'run', lambda *args, **kw: pytest.fail('Must not launch'))
    with pytest.raises(RuntimeError, match='authentication'):
        module.show_macos_desktop()
