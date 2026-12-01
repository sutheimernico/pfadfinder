import io

import pytest
from PIL import Image

from pfadfinder.demo import compose_gif, step_caption
from pfadfinder.types import Action


def _png(color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (640, 400), color).save(buf, format="PNG")
    return buf.getvalue()


def test_step_caption_names_action_target_and_result():
    assert step_caption(2, Action("click", 14, ""), True) == "Step 2 · click [14] · ok"
    assert step_caption(3, Action("type", 5, "Trail Jacket"), False) == (
        'Step 3 · type [5] "Trail Jacket" · error'
    )
    assert step_caption(4, Action("click", 5, ""), False, "this is a dropdown") == (
        "Step 4 · click [5] · error: this is a dropdown"
    )


def test_compose_gif_writes_one_frame_per_step_and_holds_the_last(tmp_path):
    out = compose_gif(
        [_png((255, 0, 0)), _png((0, 0, 255))], ["Goal", "Step 1"], tmp_path / "d.gif", width=320
    )
    gif = Image.open(out)
    assert gif.n_frames == 2
    assert gif.size == (320, 200 + 40)
    gif.seek(1)
    assert gif.info["duration"] == 1600 * 3


def test_compose_gif_rejects_mismatched_captions(tmp_path):
    with pytest.raises(ValueError):
        compose_gif([_png((0, 0, 0))], [], tmp_path / "d.gif")
