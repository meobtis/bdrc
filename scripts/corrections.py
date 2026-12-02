"""Front matter: what a rebuilt text takes from dsbc, the corrections listed in corrections.json, and CATALOG.md."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Callable

import readable

DATA = Path(__file__).resolve().parent / "corrections.json"

# What dsbc records about a text itself, and so about a copy of it.
INHERITED = ("language", "language_note", "buddhist", "buddhist_note", "author", "content_note", "script_note")


def set_line(head: list[str], key: str, line: str) -> None:
    """Replace the front matter line of `key`, or add it: notes after what they explain, others at the end."""
    for i, old in enumerate(head):
        if old.startswith(key + ":"):
            head[i] = line
            return
    after = {"language_note": "language", "buddhist_note": "buddhist", "content_note": "buddhist_note"}.get(key)
    for name in (after, "buddhist"):
        position = next((i + 1 for i, old in enumerate(head) if name and old.startswith(name + ":")), None)
        if position:
            head.insert(position, line)
            return
    head.append(line)


def inherit(head: list[str], theirs: str) -> list[str]:
    head = list(head)
    for key in INHERITED:
        m = re.search(rf"(?m)^{key}:.*$", theirs)
        if m:
            set_line(head, key, m[0])
    return head


def apply(root: Path, read: Callable, write: Callable) -> None:
    for name, fields in json.loads(DATA.read_text(encoding="utf-8"))["files"].items():
        path = root / name
        head, body = read(path)
        head = list(head)
        for key, value in fields.items():
            if value is None:  # a field that BDRC has wrong, with nothing to put in its place
                head = [line for line in head if not line.startswith(key + ":")]
                continue
            plain = key in ("language", "buddhist")
            text = str(value).lower() if isinstance(value, bool) else value if plain else json.dumps(value, ensure_ascii=False)
            set_line(head, key, f"{key}: {text}")
        if "title" in fields:
            heading = "# " + readable.escape(fields["title"])
            body = re.sub(r"(?m)^# .*$", lambda m: heading, body, count=1)
        write(path, "---\n" + "\n".join(head) + "\n---\n" + body)


def _order(row: tuple[str, str]) -> tuple[str, str]:
    title, name = row
    decomposed = unicodedata.normalize("NFD", title)
    return "".join(c for c in decomposed if not unicodedata.category(c) == "Mn" or c >= "ऀ").casefold(), name


def write_catalog(root: Path, read: Callable, values: Callable) -> None:
    rows = {}
    for path in (root / "texts").rglob("*.md"):
        meta = values(read(path)[0])
        rows[(meta["title"], path.relative_to(root).as_posix())] = meta
    lines = [
        "# Catalogue",
        "",
        "| Title | Original collection | Script | Sanskrit lines (Tibetan-script extracts) | File |",
        "|---|---|---|---|---|",
    ]
    for title, name in sorted(rows, key=_order):
        meta = rows[(title, name)]
        cells = [title.replace("|", "\\|"), meta.get("original_collection", ""), meta.get("script", "")]
        cells += [meta.get("sanskrit_lines", ""), f"[{Path(name).name}]({name})"]
        lines.append("| " + " | ".join(cells) + " |")
    text = "\n".join(lines) + "\n"
    target = root / "CATALOG.md"
    if not target.exists() or target.read_text(encoding="utf-8") != text:
        target.write_text(text, encoding="utf-8")
