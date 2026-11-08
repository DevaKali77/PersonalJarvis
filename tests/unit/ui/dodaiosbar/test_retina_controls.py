from dodaios.ui.dodaiosbar import renderer, interaction
from ui.orb.controls import pet_strip_layout


def test_retina_frame_has_native_backing_pixels_without_changing_ui_geometry():
    before = renderer.WIN_W, renderer.WIN_H
    paint = renderer.JarvisBarRenderer()
    one = paint.render(0, 'idle', pixel_ratio=1)
    two = paint.render(0, 'idle', pixel_ratio=2)
    assert two.width >= one.width * 2 - 2
    assert two.height >= one.height * 2 - 2
    assert before == (renderer.WIN_W, renderer.WIN_H)


def test_middle_control_ends_live_call_even_with_prompt_mode_enabled():
    layout = pet_strip_layout(renderer.strip_scale())
    _, x0, x1 = next(slot for slot in layout.slots if slot[0] == 'orb')
    x = (x0 + x1) / 2
    for mode in ['listen', 'think', 'speak']:
        assert interaction.resolve_click(x, renderer.WIN_W, mode, prompt_mode=True) == 'hangup'
        assert interaction.control_hint('orb', mode, prompt_mode=True) == 'End voice conversation'
    assert interaction.resolve_click(x, renderer.WIN_W, 'idle', prompt_mode=True) == 'prompt_mode_toggle'
    assert interaction.control_hint('orb', 'idle', prompt_mode=True, prompt_paused=True) == 'Resume dictation mode'


def test_every_visible_control_has_an_explanation():
    for action in ['bell', 'mic_mute', 'orb', 'speaker', 'call']:
        assert interaction.control_hint(action, 'idle')
    assert 'unmute' in interaction.control_hint('speaker', 'idle', speaker_muted=True)
