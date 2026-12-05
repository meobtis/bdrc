"""Restore the spaces and line breaks of an e-text that BDRC ran together, from an e-text of the same edition in dsbc.

layout_from.json lists the files. The letters stay BDRC's: only space is added, never taken away. dsbc's file (in IAST)
is read in Devanāgarī, the two are aligned letter by letter, and a space, line break or paragraph break of dsbc's is
taken over where the letters on both sides of it agree. A line or paragraph break counts only after a danda or a verse
number; elsewhere it becomes a space.
"""

from __future__ import annotations

import difflib
import re

NONE, SPACE, LINE, PARA = range(4)
SEPARATORS = ["", " ", "  \n", "\n\n"]
DANDAS = "।॥|"


def split(body: str) -> list[tuple[int, str]]:
    """The characters of a Markdown body, each with the kind of space before it."""
    out, gap = [], NONE
    for token in re.findall(r"\s+|\S", body):
        if token.isspace():
            gap = PARA if token.count("\n") > 1 else LINE if "\n" in token else SPACE
        else:
            out.append((gap, token))
            gap = NONE
    return out


def text_of(body: str) -> tuple[str, str]:
    """The title lines of a body, and what follows them."""
    match = re.match(r"\s*# [^\n]*\n+", body)
    return (match.group(0), body[match.end():]) if match else ("", body)


def relayout(body: str, other: str) -> str:
    """``body`` with the spacing that ``other``, the same text in the same script, has and ``body`` lacks."""
    head, text = text_of(body)
    mine = split(text)
    theirs = [(gap, char) for gap, char in split(text_of(other)[1]) if char != "\\"]
    kept = [i for i, (_, char) in enumerate(mine) if char != "\\"]
    matcher = difflib.SequenceMatcher(None, [c for _, c in theirs], [mine[i][1] for i in kept], autojunk=False)
    gaps = [gap for gap, _ in mine]
    for a, b, size in matcher.get_matching_blocks():
        for k in range(1, size):
            gap = theirs[a + k][0]
            if gap == NONE:
                continue
            index = kept[b + k]
            before, after = mine[kept[b + k - 1]][1], mine[index][1]
            digit_after_danda = before in DANDAS and after.isdigit()
            if digit_after_danda or after in DANDAS + "]).,?" or before in "[(" or re.match(r"[ऀ-ःऺ-ॏ]", after):
                continue
            if gap >= LINE and not (before in DANDAS or before.isdigit()):
                gap = SPACE
            if index and mine[index - 1][1] == "\\":
                index -= 1  # the space goes before the escaping backslash
            gaps[index] = max(gaps[index], gap)
    end = text[len(text.rstrip()):]
    return head + "".join(SEPARATORS[gap] + char for gap, (_, char) in zip(gaps, mine)).lstrip() + end
