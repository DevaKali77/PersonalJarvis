import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from dodaios.core.protocols import ToolResult
from dodaios.cu import chatgpt_desktop_flow as flow
from dodaios.plugins.tool.chatgpt_task import resolve_chat_target


def test_saved_exact_alias_resolves_app_and_canonical_title(tmp_path, monkeypatch):
    monkeypatch.setattr('dodaios.core.paths.user_data_dir', lambda: tmp_path)
    (tmp_path / 'desktop-chat-targets.json').write_text(json.dumps({
        'Audit a task': {'application': 'Codex', 'title': 'Audit task'}}))
    assert resolve_chat_target('audit a task', None) == ('Audit task', 'Codex')
    assert resolve_chat_target('Other', None) == ('Other', 'ChatGPT')
    with pytest.raises(ValueError, match='conflicts'):
        resolve_chat_target('Audit a task', 'ChatGPT')
    assert resolve_chat_target('Audit', 'Codex') == ('Audit', 'Codex')


def test_invalid_registry_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setattr('dodaios.core.paths.user_data_dir', lambda: tmp_path)
    (tmp_path / 'desktop-chat-targets.json').write_text('{')
    with pytest.raises(ValueError):
        resolve_chat_target('Anything', None)


@pytest.mark.parametrize('failure', ['launch', 'foreground', 'timeout'])
async def test_preflight_and_timeout_never_type_or_submit(monkeypatch, failure):
    calls = []
    cancelled = asyncio.Event()
    class Executor:
        async def execute(self, tool, args, **kwargs):
            calls.append(tool.name)
            return ToolResult(failure != 'launch', 'accepted', error='launch refused')
    class Dispatch:
        async def execute(self, args, ctx):
            calls.append('observe')
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
    def foreground(_app):
        if failure == 'foreground':
            raise flow.DesktopFlowError('Wrong foreground application')
    monkeypatch.setattr('dodaios.harness.computer_use_context.get_computer_use_context',
                        lambda: SimpleNamespace(tool_executor=Executor()))
    monkeypatch.setattr(flow, 'require_foreground_application', foreground)
    monkeypatch.setattr(flow, '_VERIFY_TIMEOUT_S', .01)
    ctx = SimpleNamespace(user_utterance='test', config={}, memory_read=None, trace_id=uuid4())
    result = await flow.dispatch_prompt_flow(Dispatch(), ctx, prompt='hello', target='Test',
                                             application='Codex', timeout_s=3, language='en')
    assert not result.success
    assert calls == (['open_app', 'observe'] if failure == 'timeout' else ['open_app'])
    if failure == 'timeout':
        assert cancelled.is_set()


async def test_codex_observer_never_receives_chatgpt_navigation_goal():
    goals = []
    async def observe(goal):
        goals.append(goal)
        return 'verified'
    async def identity():
        return 'same'
    async def mutation(*args):
        pass
    await flow.run_prompt_flow(prompt='hello', target='Test', application='Codex',
                               observe=observe, identity=identity, type_once=mutation, submit_once=mutation)
    assert len(goals) == 3
    assert all('Codex' in goal and 'ChatGPT' not in goal for goal in goals)


@pytest.mark.parametrize('name', ['codex', 'chatgpt'])
def test_desktop_assistant_never_resolves_to_same_named_cli(monkeypatch, name):
    from dodaios.plugins.tool import app_resolver
    monkeypatch.setattr(app_resolver.shutil, 'which', lambda _: '/opt/homebrew/bin/' + name)
    target = app_resolver._resolve_darwin(name)
    assert target.kind == 'open_a'
    assert target.value == {'codex': 'ChatGPT', 'chatgpt': 'chatgpt'}[name]


def test_selected_chat_discovery_ignores_unselected_and_refuses_ambiguity():
    from dodaios.cu.named_chat import selected_chat_titles
    read = lambda node, key: node.get(key)
    root = {'AXChildren': [
        {'AXTitle': 'Other', 'AXSelected': False},
        {'AXSelected': True, 'AXChildren': [{'AXTitle': 'My Chat'}]}]}
    assert selected_chat_titles(root, read) == ['My Chat']
    root['AXChildren'].append({'AXTitle': 'Second', 'AXSelected': True})
    assert len(selected_chat_titles(root, read)) == 2


async def test_context_tool_reports_missing_access_without_guessing(monkeypatch):
    from dodaios.plugins.tool import desktop_chat_context as context
    def refused():
        raise ValueError('AX unavailable')
    monkeypatch.setattr(context, 'read_current_chat', refused)
    result = await context.DesktopChatContextTool().execute({}, None)
    assert not result.success
    assert result.error == 'AX unavailable'
