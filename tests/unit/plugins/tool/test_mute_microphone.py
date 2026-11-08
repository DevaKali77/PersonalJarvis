import asyncio
from types import SimpleNamespace
import pytest
from dodaios.plugins.tool.mute_microphone import MuteMicrophoneTool,explicit_mute_request


@pytest.mark.parametrize('text,expected', [('Kali, mute yourself.',True),('mute my microphone',True),('stop listening',True),('Type mute yourself into this document',False),('mute Chrome',False),('Did you hear me?',False)])
def test_only_direct_requests_authorize_mute(text,expected):
    assert explicit_mute_request(text)==expected


async def test_repeated_concurrent_requests_never_unmute(monkeypatch):
    class Pipeline:
        is_muted=False
        toggles=0
        async def _on_mute_toggle_requested(self,event):
            self.is_muted=not self.is_muted
            self.toggles+=1
            await asyncio.sleep(0)
    pipeline=Pipeline()
    monkeypatch.setattr('dodaios.core.runtime_refs.get_speech_pipeline',lambda:pipeline)
    tool=MuteMicrophoneTool();ctx=SimpleNamespace(user_utterance='Mute yourself')
    results=await asyncio.gather(tool.execute({},ctx),tool.execute({},ctx))
    assert pipeline.is_muted and pipeline.toggles==1
    assert all(result.success for result in results)


async def test_unrelated_turn_does_not_mute(monkeypatch):
    monkeypatch.setattr('dodaios.core.runtime_refs.get_speech_pipeline',lambda:pytest.fail('No pipeline access allowed'))
    assert not (await MuteMicrophoneTool().execute({},SimpleNamespace(user_utterance='Mute Chrome'))).success


async def test_live_caption_authorizes_only_current_request(monkeypatch):
    pipeline = SimpleNamespace(is_muted=True)
    monkeypatch.setattr('dodaios.core.runtime_refs.get_speech_pipeline',lambda:pipeline)
    ctx = SimpleNamespace(user_utterance='Open Chrome Mute yourself',
                          config={'workspace_user_utterance':'Mute yourself'})
    assert (await MuteMicrophoneTool().execute({},ctx)).success
    ctx.user_utterance = 'Mute yourself Open Chrome'
    ctx.config['workspace_user_utterance'] = 'Open Chrome'
    assert not (await MuteMicrophoneTool().execute({},ctx)).success
