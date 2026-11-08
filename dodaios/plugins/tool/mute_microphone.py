"""A spoken, input-only privacy control. Never unmutes the microphone."""
from __future__ import annotations
import re
from typing import Any
from dodaios.core.protocols import ToolResult


def explicit_mute_request(text: str) -> bool:
    value = ' '.join(str(text or '').casefold().split()).strip(' .!?')
    value = re.sub(r'^(?:hey )?(?:kali|jarvis)[, ]+', '', value)
    return bool(re.fullmatch(r'(?:please )?(?:mute yourself|mute (?:my|your|the) (?:mic|microphone)|stop listening|pause listening)(?: please)?', value))


class MuteMicrophoneTool:
    name = 'mute_microphone'
    risk_tier = 'monitor'
    description = ('Mute only the microphone input to Kali when the user explicitly says mute yourself, '
                   'mute my mic or stop listening. Does not stop other agents or change OS permissions. '
                   'Never unmutes; the user resumes with the visible mic control.')
    schema = {'type': 'object', 'properties': {}, 'additionalProperties': False}

    async def execute(self, args: dict[str, Any], ctx: Any) -> ToolResult:
        # Live requests retain several captions for task context. Authorize a
        # privacy command from the latest caption, not an old order or the
        # concatenation of an unrelated order with the current mute request.
        config = getattr(ctx, 'config', {})
        utterance = config.get('workspace_user_utterance', ctx.user_utterance)
        if not explicit_mute_request(utterance):
            return ToolResult(False, None, error='No explicit request to mute Kali microphone input in the current user turn.')
        from dodaios.core.runtime_refs import get_speech_pipeline
        from dodaios.core.events import VoiceMuteToggleRequested
        pipeline = get_speech_pipeline()
        if pipeline is None:
            return ToolResult(False, None, error='The desktop microphone controller is unavailable. Use the visible mic control.')
        if not pipeline.is_muted:
            # The existing callback sets its flag synchronously before its first
            # await and broadcasts VoiceMuteChanged to the audio gate and UI.
            # Checking and entering it without an intervening await prevents a
            # repeated mute request from toggling input back on.
            await pipeline._on_mute_toggle_requested(VoiceMuteToggleRequested(source='voice_command'))
        if not pipeline.is_muted:
            return ToolResult(False, None, error='Microphone mute was not confirmed. Do not claim it is muted.')
        return ToolResult(True, {'input_muted': True, 'agents_stopped': False,
                                 'message': 'Microphone muted. Resume with the visible mic control.'})
