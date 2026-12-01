"""Turn an agent run into an animated GIF for the README: one frame per step with a caption bar."""

from __future__ import annotations

import io
from pathlib import Path

from .types import Action

CAPTION_H = 40


def step_caption(index: int, action: Action, ok: bool, error: str = "") -> str:
    target = f" [{action.id}]" if action.id is not None else ""
    text = f' "{action.text[:50]}"' if action.text else ""
    outcome = "ok" if ok else f"error: {error[:60]}" if error else "error"
    return f"Step {index} · {action.kind}{target}{text} · {outcome}"


def _font(size: int):
    from PIL import ImageFont

    # The bitmap default font has no umlauts; DejaVu ships with most Linux distros.
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def compose_gif(
    frames: list[bytes], captions: list[str], out: Path, width: int = 960, ms_per_frame: int = 1600
) -> Path:
    # Pillow is a dev dependency: only this README helper needs it, not the agent.
    from PIL import Image, ImageDraw

    if not frames or len(frames) != len(captions):
        raise ValueError("need at least one frame and exactly one caption per frame")
    font = _font(17)
    images = []
    for png, caption in zip(frames, captions, strict=True):
        shot = Image.open(io.BytesIO(png)).convert("RGB")
        shot = shot.resize((width, round(shot.height * width / shot.width)))
        canvas = Image.new("RGB", (width, shot.height + CAPTION_H), (28, 36, 30))
        canvas.paste(shot, (0, 0))
        ImageDraw.Draw(canvas).text(
            (14, shot.height + 10), caption[:100], fill=(236, 232, 214), font=font
        )
        images.append(canvas.convert("P", palette=Image.Palette.ADAPTIVE, colors=128))
    durations = [ms_per_frame] * len(images)
    durations[-1] = ms_per_frame * 3  # hold the end state so the result is readable
    out.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        out, save_all=True, append_images=images[1:], duration=durations, loop=0, optimize=True
    )
    return out
