"""One-sentence description of what an action changed on the page."""

from __future__ import annotations

from .types import Observation

_MAX = 200


def _label(e) -> str:
    return f'{e.role} "{e.name[:30]}"'


def describe_change(before: Observation, after: Observation) -> str:
    parts: list[str] = []
    if before.url != after.url:
        parts.append(f"URL changed to {after.url}")
    if before.title != after.title:
        parts.append(f'title is now "{after.title}"')
    b = {e.id: e for e in before.elements}
    a = {e.id: e for e in after.elements}
    appeared = [_label(a[i]) for i in a if i not in b]
    gone = [_label(b[i]) for i in b if i not in a]
    if appeared:
        parts.append("appeared: " + ", ".join(appeared[:3]) + ("..." if len(appeared) > 3 else ""))
    if gone:
        parts.append("disappeared: " + ", ".join(gone[:3]) + ("..." if len(gone) > 3 else ""))
    changed: list[str] = []
    for i, e in a.items():
        old = b.get(i)
        if old is None:
            continue
        if old.value != e.value:
            changed.append(f'[{i}] value is now "{e.value[:30]}"')
        added = set(e.states) - set(old.states)
        removed = set(old.states) - set(e.states)
        if added:
            changed.append(f"[{i}] now {', '.join(sorted(added))}")
        if removed:
            changed.append(f"[{i}] no longer {', '.join(sorted(removed))}")
    parts.extend(changed[:3])
    if not parts:
        return "No visible change."
    text = "; ".join(parts)
    text = text[0].upper() + text[1:] + "."
    return text if len(text) <= _MAX else text[: _MAX - 3] + "..."
