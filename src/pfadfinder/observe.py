"""Compact text observation of the current page, built by a single page.evaluate call."""

from __future__ import annotations

from playwright.sync_api import Page

from .types import Element, Observation

# MiniWoB chrome: the goal is already in the prompt, the rest is noise.
EXCLUDE_SELECTOR = "#query, #reward-display, #sync-task-cover"

_JS = """
([maxElements, textChars, exclude]) => {
  if (window.__pfNext === undefined) window.__pfNext = 1;
  const vw = window.innerWidth, vh = window.innerHeight;
  const INTERACTIVE = 'a[href], button, input:not([type=hidden]), select, textarea, ' +
    '[role=button], [role=link], [role=tab], [role=checkbox], [role=radio], [role=option], ' +
    '[role=menuitem], [role=treeitem], [role=combobox], [role=textbox], [onclick], ' +
    '[tabindex], [contenteditable]';
  const clean = (s) => (s || '').replace(/\\s+/g, ' ').trim();

  const visible = (el) => {
    if (el.closest('[aria-hidden=true]')) return false;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return false;
    return r.bottom > -vh * 0.5 && r.top < vh * 1.5 && r.right > 0 && r.left < vw;
  };

  const roleOf = (el) => {
    const explicit = el.getAttribute('role');
    if (explicit) return explicit;
    const tag = el.tagName.toLowerCase();
    if (tag === 'a') return 'link';
    if (tag === 'button') return 'button';
    if (tag === 'select') return 'combobox';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'input') {
      const t = (el.getAttribute('type') || 'text').toLowerCase();
      if (t === 'checkbox' || t === 'radio') return t;
      if (['button', 'submit', 'reset', 'image'].includes(t)) return 'button';
      return 'textbox';
    }
    if (el.isContentEditable) return 'textbox';
    return 'clickable';
  };

  const nameOf = (el, role) => {
    const al = el.getAttribute('aria-label');
    if (clean(al)) return clean(al);
    const lb = el.getAttribute('aria-labelledby');
    if (lb) {
      const t = lb.split(/\\s+/).map((id) => {
        const n = document.getElementById(id);
        return n ? clean(n.textContent) : '';
      }).join(' ');
      if (clean(t)) return clean(t);
    }
    if (el.labels && el.labels.length) {
      const t = clean(Array.from(el.labels).map((l) => l.textContent).join(' '));
      if (t) return t;
    }
    const tag = el.tagName.toLowerCase();
    if (tag !== 'input' && tag !== 'textarea' && tag !== 'select') {
      const t = clean(el.innerText || el.textContent);
      if (t) return t;
    }
    if (clean(el.getAttribute('placeholder'))) return clean(el.getAttribute('placeholder'));
    if (clean(el.getAttribute('title'))) return clean(el.getAttribute('title'));
    if (tag === 'input' && role === 'button') return clean(el.value);
    return '';
  };

  const elements = [];
  let omitted = 0;
  // Elements whose click handler is attached in JS (e.g. <span class="link">) match no
  // selector; their pointer cursor is the only signal. Keep the topmost pointer element only.
  const candidates = new Set(document.querySelectorAll(INTERACTIVE));
  const all = document.body ? document.body.getElementsByTagName('*') : [];
  for (let i = 0; i < all.length && i < 4000; i++) {
    const el = all[i];
    if (candidates.has(el) || el.closest(INTERACTIVE)) continue;
    if (getComputedStyle(el).cursor !== 'pointer') continue;
    const parent = el.parentElement;
    if (parent && getComputedStyle(parent).cursor === 'pointer') continue;
    el.setAttribute('data-pf-clickable', '1');
    candidates.add(el);
  }
  const ordered = [...candidates].sort((a, b) =>
    a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1);
  for (const el of ordered) {
    if (exclude && el.closest(exclude)) continue;
    if (el.tagName === 'OPTION' || el.tagName === 'OPTGROUP') continue;
    if (el.hasAttribute('tabindex') && parseInt(el.getAttribute('tabindex'), 10) < 0 &&
        !el.matches('a[href], button, input, select, textarea, [role], [onclick]')) continue;
    if (el.closest('[inert]')) continue;
    if (!visible(el)) continue;
    if (elements.length >= maxElements) { omitted++; continue; }
    let id = el.getAttribute('data-pf');
    if (id === null) {
      id = String(window.__pfNext++);
      el.setAttribute('data-pf', id);
    }
    const role = roleOf(el);
    const tag = el.tagName.toLowerCase();
    const states = [];
    if (el.checked || el.getAttribute('aria-checked') === 'true') states.push('checked');
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') states.push('disabled');
    if (el.getAttribute('aria-expanded') === 'true') states.push('expanded');
    if (el.getAttribute('aria-selected') === 'true') states.push('selected');
    if (document.activeElement === el) states.push('focused');
    let value = '';
    let options = [];
    if (tag === 'select') {
      options = Array.from(el.options).map((o) => clean(o.textContent));
      if (options.length > 60) {
        const extra = options.length - 60;
        options = options.slice(0, 60);
        options.push('+' + extra + ' more');
      }
      const sel = el.options[el.selectedIndex];
      value = sel ? clean(sel.textContent) : '';
    } else if (tag === 'input' || tag === 'textarea') {
      if (role === 'textbox') value = el.value || '';
    } else if (el.isContentEditable) {
      value = clean(el.textContent);
    }
    elements.push({
      id: parseInt(id, 10), role, name: nameOf(el, role).slice(0, 80), tag,
      value: value.slice(0, 120), states, options,
    });
  }

  const parts = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let total = 0;
  while (walker.nextNode() && total < textChars * 2) {
    const node = walker.currentNode;
    const t = clean(node.nodeValue);
    if (!t) continue;
    const p = node.parentElement;
    if (!p || p.closest('script, style, noscript, template')) continue;
    if (exclude && p.closest(exclude)) continue;
    if (!visible(p)) continue;
    parts.push(t);
    total += t.length + 1;
  }
  return {
    url: location.href, title: document.title || '', elements, omitted,
    text: clean(parts.join(' ')).slice(0, textChars),
  };
}
"""


def observe(page: Page, max_elements: int = 80, text_chars: int = 1500) -> Observation:
    data = page.evaluate(_JS, [max_elements, text_chars, EXCLUDE_SELECTOR])
    elements = tuple(
        Element(
            id=e["id"],
            role=e["role"],
            name=e["name"],
            tag=e["tag"],
            value=e["value"],
            states=tuple(e["states"]),
            options=tuple(e["options"]),
        )
        for e in data["elements"]
    )
    return Observation(
        url=data["url"],
        title=data["title"],
        elements=elements,
        text=data["text"],
        omitted=int(data.get("omitted", 0)),
    )


def render_element(e: Element) -> str:
    line = f'[{e.id}] {e.role} "{e.name}"'
    if e.role == "textbox" or e.value:
        line += f' value="{e.value}"'
    if e.options:
        line += f" options=[{'|'.join(e.options)}]"
    if e.states:
        line += f" ({', '.join(e.states)})"
    return line


def render(obs: Observation) -> str:
    lines = [f"URL: {obs.url}"]
    if obs.title:
        lines.append(f"TITLE: {obs.title}")
    lines.append("ELEMENTS:")
    lines.extend(render_element(e) for e in obs.elements or ())
    if obs.omitted:
        lines.append(f"({obs.omitted} more elements not shown — scroll)")
    if not obs.elements:
        lines.append("(none)")
    lines.append("TEXT:")
    lines.append(obs.text or "(empty)")
    return "\n".join(lines)
