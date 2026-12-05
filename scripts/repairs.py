"""Repairs to defects of BDRC's e-texts: characters, e-text codes and, for two files, layout.

Tables that name single strings are in `repairs.json`; the rules are here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parent / "repairs.json").read_text(encoding="utf-8"))

# ---------------------------------------------------------------------------------------------------------------------
# Characters

# Characters of a legacy font left in Unicode's private-use area. The readings are those of the dsbc repository
# (src/dsbc/parser.py), settled from the words they stand in and from the other script's edition:
#   U+F141 candrabindu   U+F157 r, or vocalic ṛ between consonants (two together are one such letter)   U+F148 k
# and U+E83A, in the Udānavarga's metrical lacunae, stands where the same line has "˚" (TITUS "Y", a lost syllable:
# "Y Y Y ghatano" is "\ue83a\ue83a˚ghatano").
_CONSONANTS = "bcdghjklmnpstvyñśṣṭḍṇṅḻḷ"


def _legacy_r(m: re.Match) -> str:
    before = m.string[m.start() - 1 : m.start()].lower()
    after = m.string[m.end() : m.end() + 1].lower()
    consonant_before = bool(before) and before in _CONSONANTS + "r"
    consonant_after = after == "." or (bool(after) and after in _CONSONANTS.replace("y", "") + "ṃṁḥ")
    return "ṛ" if consonant_before and consonant_after else "r"


def characters(text: str) -> str:
    text = text.replace("â€¦", "…")  # an ellipsis saved as UTF-8 read as Windows-1252
    text = re.sub("(?<=[\u0900-\u097f])\uf141", "\u0901", text)
    # After m, or a nasalised semivowel ("vidvāl̐"), only the mark; elsewhere the m is part of the sign.
    text = re.sub("(?<=[mMlyvLYV])\uf141", "\u0310", text).replace("\uf141", "m\u0310")
    text = re.sub("\uf157+", _legacy_r, text).replace("\uf148", "k")
    return text.replace("\ue83a", "˚")


def controls(text: str) -> str:
    """No control characters. A NUL stands for a character that was lost, so it is shown as one; the single DEL of the
    Vaiśeṣikasūtra stands where GRETIL's text has nothing."""
    text = text.replace("\x00", "\ufffd")
    return re.sub(r"[\x01\x03\x05-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text)


# ---------------------------------------------------------------------------------------------------------------------
# Devanāgarī transliterated with brackets inside syllables (PABFB6474)

VOWEL_SIGNS = dict(zip("आइईउऊऋॠऌएऐओऔ", "ािीुूृॄॢेैोौ"))
SYLLABLE = re.compile(r"(?:[क-हक़-य़]़?(?:्[क-हक़-य़]़?)*(?:्|[ा-ौॢॣ])?|.)[ऀ-ः]*", re.S)


def _whole_syllables(run: str) -> str:
    """A bracketed restoration that cuts a syllable, widened to the whole syllables it touches."""
    if not re.search(r"\[[ऀ-ः्ा-ौ]|्[\[\]][अ-औ]", run):
        return run
    chars: list[str] = []
    brackets: list[tuple[str, int]] = []
    for c in run:
        if c == "[":
            brackets.append((c, len(chars)))  # before this character
        elif c == "]":
            brackets.append((c, len(chars) - 1))  # after this one
        else:
            chars.append(c)
    cut = {at for b, at in brackets if b == "["} | {at + 1 for b, at in brackets if b == "]"}
    kept: list[str] = []
    place: list[int] = []
    for i, c in enumerate(chars):
        if kept and kept[-1] == "्" and i in cut and (c == "अ" or c in VOWEL_SIGNS):
            kept.pop()  # a consonant and the vowel written after the bracket are one syllable
            if c != "अ":
                kept.append(VOWEL_SIGNS[c])
            place.append(len(kept) - 1)
        else:
            kept.append(c)
            place.append(len(kept) - 1)
    text = "".join(kept)
    if not text:
        return run
    spans = [m.span() for m in SYLLABLE.finditer(text)]
    marks: dict[int, str] = {}
    for b, at in brackets:
        i = min(max(place[min(max(at, 0), len(place) - 1)], 0), len(text) - 1)
        start, end = next(s for s in spans if s[0] <= i < s[1])
        at = start if b == "[" else end
        marks[at] = marks.get(at, "") + b if b == "[" else b + marks.get(at, "")
    return "".join(marks.get(i, "") + c for i, c in enumerate(text)) + marks.get(len(text), "")


# ---------------------------------------------------------------------------------------------------------------------
# The Bodhicaryāvatāra e-text I1187C7C4: lines wrapped inside words, "---" inside words, chapters in one paragraph


def verses(body: str, joins: set[str]) -> str:
    chunks: list[str] = []
    text, previous = "", ""
    for line in body.replace("---", "").split("\n"):
        line = line.strip()
        heading = re.match(r"[०-९]+ .*परिच्छेदः।?$", line) or line.startswith("#")
        if not line and not text.endswith("॥"):
            continue  # BDRC's paragraph breaks fall inside verses: only a closed verse ends here
        if not line or heading:
            chunks.append(text)
            text, previous = "", ""
            if heading:
                chunks.append(line if line.startswith("#") else f"## {line}")
            continue
        text += line if not text or f"{previous[-12:]}|{line[:12]}" in joins else f" {line}"
        previous = line
    chunks.append(text)
    out: list[str] = []
    for chunk in filter(None, chunks):
        if chunk.startswith("#"):
            out.append(chunk)
            continue
        # A stanza ends with its number between double dandas; a line ends at each danda.
        for stanza in re.split(r"(?<=॥[०-९]॥)|(?<=॥[०-९]{2}॥)|(?<=॥[०-९]{3}॥)", chunk):
            stanza = re.sub(r"।(?!।)\s*(?=\S)", "।\n", stanza.strip())
            if stanza:
                out.append(stanza)
    return "\n\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------------------------------------


def source(ident: str, body: str) -> str:
    """Repairs made to a plain e-text before anything else."""
    body = controls(characters(body))
    body = re.sub(r"[ \t]*<\s*br\s*/?\s*>[ \t]*", "\n", body)  # HTML left in some Tibetan layers
    for old, new in DATA["replace"].get(ident, []):
        body = body.replace(old, new)
    if ident == "PABFB6474":
        body = re.sub(r"[ऀ-ॿ\[\]]+", lambda m: _whole_syllables(m[0]), body)
    if ident == "I1187C7C4":
        body = verses(body, set(DATA["joins"][ident]))
    if ident == "P7D46A341":
        body = re.sub(r"\$(?=\d)", "§", body)  # the e-text's mark for a section number
    return body


# ---------------------------------------------------------------------------------------------------------------------
# TeX apparatus (PAE9B1A93) and apparatus comments (PAA4BC8B9): kept, as footnotes

TEX = {"lem": "]", "em": "em.", "emV": "em.", "Cf": "cf."}


def _braced(text: str, start: int) -> int:
    """The end of the group that opens at text[start] == "{"."""
    depth = 0
    for i in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return i + 1
    return len(text)


def _plain_tex(text: str) -> str:
    text = re.sub(r"\\([A-Za-z]+)", lambda m: TEX.get(m[1], m[1]), text)
    return re.sub(r"\s+", " ", text).strip()


def numbered_notes(body: str, notes: list[str]) -> str:
    """The Mīmāṃsā e-text P8A006550: marks "{*1/9*}" in the text, the notes "*{1/9: ...}*" under "NOTES:"."""
    definition = re.compile(r"(?ms)^\*\{(\d+/\d+): ?(.*?)\}\*[ \t]*$")
    texts = {label: " ".join(note.split()) for label, note in definition.findall(body)}
    body = re.sub(r"(?m)^NOTES:[ \t]*\n", "", definition.sub("\x05", body)).replace("\x05\n", "")
    used: set[str] = set()

    def mark(m: re.Match) -> str:
        used.add(m[1])
        notes.append(texts[m[1]])
        return f"\x02{len(notes)}\x02"

    body = re.sub(r"\{\*(\d+/\d+)\*\}", mark, body).replace("\x05", "")
    # A note the text has no mark for follows the last one.
    for label in [label for label in texts if label not in used]:
        notes.append(f"{label}: {texts[label]}")
        previous = f"\x02{len(notes) - 1}\x02"
        body = body.replace(previous, f"{previous}\x02{len(notes)}\x02", 1)
    return body


def apparatus(ident: str, body: str, notes: list[str]) -> str:
    """Add the file's apparatus to `notes`, leaving a mark "\\x02n\\x02" in the text."""
    if ident == "P8A006550":
        return numbered_notes(body, notes)
    if ident not in ("PAE9B1A93", "PAA4BC8B9", "P7F11CC9A"):
        return body
    body = re.sub(r"\[\[\s*fol\.?\s?\d[^\]\n]*\]\][ \t]*", "", body) if ident == "PAE9B1A93" else body
    body = body.replace("\\orn ", "").replace("\\orn", "")
    out: list[str] = []
    waiting: list[str] = []  # marks for notes that stand before any text

    def mark(note: str) -> str:
        notes.append(note)
        return f"\x02{len(notes)}\x02"

    for line in body.split("\n"):
        found: list[str] = []
        while m := re.search(r"\\(?:var|testim|com)(?=\{)", line):
            end = _braced(line, m.end())
            found.append(_plain_tex(line[m.end() + 1 : end - 1]))
            line = line[: m.start()].rstrip() + line[end:]
        if "%" in line:
            line, comment = line.split("%", 1)
            comment = _plain_tex(comment.strip("% "))
            if ident == "PAA4BC8B9":
                # "% a reading ...] p.25": the page of the edition is left out.
                comment = re.sub(r"\s*\bp[./]\s?\d+\.?$", "", comment)
            if comment:
                found.append(comment)
            if not line.strip() and not found:
                continue
        marks = "".join(mark(note) for note in found)
        if line.strip() and not line.startswith("#"):
            out.append(line.rstrip() + "".join(waiting) + marks)
            waiting = []
        else:
            if line.strip() or not marks:
                out.append(line)
            if marks:
                for i in range(len(out) - 1, -1, -1):
                    if out[i].strip() and not out[i].startswith("#"):
                        out[i] += marks
                        break
                else:
                    waiting.append(marks)
    return "\n".join(out)
