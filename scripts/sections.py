"""The sections of an e-text, each printed once and in the order of the text.

BDRC keeps every section of an e-text as a file of its own, named by its heading and with no record of the order, and
the first conversion set them in the string order of those names ("## 1.", "## 10.", "## 2."). In some e-texts a
section also runs on into the sections that follow it, so that their text stands twice.

`section_order.json` lists, for each such e-text, the headings in the order of the text, with the evidence used. It is
meant to be edited by hand; apply a change with `python3 scripts/format_texts.py --redo <ID>`.

A passage that is the whole of another section is left to that section. What stands before the first such passage stays
under the section's own heading; what stands between or after them follows the section it comes after.
"""

from __future__ import annotations

import bisect
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent / "section_order.json"

# A section counts as printed inside another if it has this many letters (a short formula may well recur)...
CERTAIN = 100
# ...or this many, where the longer section also holds three or more sections that certainly are.
BESIDE = 60
# In passages this long, footnote numbers may differ between the two copies.
LONG = 300

# Lines the database printed where it had no text.
PLACEHOLDER = re.compile(
    r"(?m)^[ \t\xa0]*(?:commentary|Chapter[ \xa0]Empty|No[ \xa0](?:Chinese|English|Sanskrit|Tibetan)[0-9]*)[ \t\xa0]*(?:\n|\Z)"
)


def _entries() -> dict[str, dict]:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    return {ident: entry for entry in data["texts"] for ident in entry["files"]}


ENTRIES = _entries()


def _normal(text: str, digits: bool) -> tuple[str, list[int]]:
    """The text without white space (and, if not `digits`, without digits), and where each character stood."""
    where = [i for i, c in enumerate(text) if not c.isspace() and (digits or not c.isdigit())]
    return "".join(text[i] for i in where), where


def _letters(text: str) -> int:
    return sum(c.isalpha() for c in text)


def _contained(secs: list[tuple[str, str]]) -> dict[int, list[tuple[int, int, int]]]:
    """For each section, the (start, end, section) of other sections printed inside it, in normalised offsets."""
    full = [_normal(t, True) for _, t in secs]
    bare = [_normal(t, False) for _, t in secs]
    found: dict[int, list[tuple[int, int, int]]] = {}
    for c, (outer, outer_at) in enumerate(full):
        spans = []
        for k, (inner, _) in enumerate(full):
            if k == c or _letters(inner) < BESIDE:
                continue
            if len(inner) < len(outer) or (inner == outer and k > c):
                start = outer.find(inner)
                if start >= 0:
                    spans.append((start, start + len(inner), k))
                    continue
            if _letters(inner) >= LONG and len(bare[k][0]) < len(bare[c][0]):
                a = bare[c][0].find(bare[k][0])
                if a >= 0:
                    start = bisect.bisect_left(outer_at, bare[c][1][a])
                    end = bisect.bisect_right(outer_at, bare[c][1][a + len(bare[k][0]) - 1])
                    while end < len(outer) and outer[end].isdigit():
                        end += 1
                    spans.append((start, end, k))
        large = [s for s in spans if _letters(full[s[2]][0]) >= CERTAIN or secs[s[2]][0] == "Colophon"]
        if large:
            found[c] = sorted(spans if len(large) >= 3 else large, key=lambda s: (s[0], -s[1]))
    return found


def once(secs: list[tuple[str, str]]) -> list[str]:
    """The text of each section with the passages that belong to other sections taken out."""
    full = [_normal(t, True) for _, t in secs]
    found = _contained(secs)
    parent: dict[int, int] = {}
    for c, spans in found.items():
        for _, _, k in spans:
            if k not in parent or len(full[c][0]) < len(full[parent[k]][0]):
                parent[k] = c
    texts = [text for _, text in secs]
    following: list[list[str]] = [[] for _ in secs]
    last: dict[int, int] = {}  # the section that ends where this one ends

    for c in sorted(found, key=lambda c: len(full[c][0])):
        norm, where = full[c]
        text = secs[c][1]
        position, own, after = 0, "", None
        for start, end, k in found[c] + [(len(norm), len(norm), -1)]:
            if start < position:
                position = max(position, end)
                continue
            if _letters(norm[position:start]):
                piece = text[where[position] : where[start - 1] + 1]
                if after is None:
                    own = f"{own}\n\n{piece}" if own else piece
                else:
                    following[after].append(piece)
            if k >= 0 and parent[k] == c:
                after = last.get(k, k)
                last[c] = after
            position = end
        texts[c] = own
    return ["\n\n".join(p for p in [texts[i], *following[i]] if p.strip()) for i in range(len(secs))]


def arrange(ident: str, body: str) -> str:
    """The body of a plain e-text without placeholder lines, repeated passages or empty headings, in order."""
    body, placeholders = PLACEHOLDER.subn("", body)
    entry = ENTRIES.get(ident)
    if not entry and not placeholders:
        return body
    parts = re.split(r"(?m)^## +(.*)$", body)
    head = parts[0]
    secs = [(parts[i].strip(), parts[i + 1].strip("\n")) for i in range(1, len(parts), 2)]
    if not secs:
        return body
    if entry:
        order = entry["order"]
        names = [name for name, _ in secs]
        if sorted(names) != sorted(order):
            missing, unknown = sorted(set(names) - set(order)), sorted(set(order) - set(names))
            sys.exit(f"{ident}: section_order.json does not match the headings (missing {missing}, unknown {unknown})")
        texts = dict(zip(names, once(secs)))
        secs = [(name, texts[name]) for name in order]
    out = [head.rstrip("\n")]
    for name, text in secs:
        if not text.strip():
            continue
        if entry:
            name = entry.get("rename", {}).get(name, name)
            if entry.get("drop_codes"):
                name = re.sub(r"^C[IVXL]+_", "", name)
        out.append(f"## {name}\n\n{text}")
    return "\n\n".join(out) + "\n"
