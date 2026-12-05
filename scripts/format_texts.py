#!/usr/bin/env python3
"""Make the BDRC e-texts readable Markdown:  python3 scripts/format_texts.py

Three kinds of file under texts/:

* DSBC-origin e-texts listed in scripts/dsbc_rebuild.json. BDRC's copies lost line breaks and verse numbers, so their
  text is taken from the sibling repository ../dsbc (BDRC's file name, front matter and title are kept).
* Machine transliterations (front matter `transliterated_from`), made again from the formatted Devanāgarī file with the
  transliterator of ../dsbc.
* All other e-texts, formatted in place. A file still as converted from BDRC has `plain: true` in its front matter and
  is formatted once; a formatted file no longer has the key and is left as it is.

Running the script again therefore changes nothing. Without ../dsbc the first two kinds are left as they are. After
changing a rule or a data file that applies to an e-text formatted in place, run it with `--redo ID`.

sections.py puts sections in order (section_order.json), repairs.py mends defects of single e-texts (repairs.json), and
corrections.py applies titles and other front matter (corrections.json) and writes CATALOG.md. The rules for Markdown
itself are in readable.py.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corrections  # noqa: E402
import readable  # noqa: E402
import relayout  # noqa: E402
import repairs  # noqa: E402
import sections  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DSBC = ROOT.parent / "dsbc"
REBUILD = Path(__file__).resolve().parent / "dsbc_rebuild.json"
LAYOUT_FROM = Path(__file__).resolve().parent / "layout_from.json"
PLAIN = "88ffbf5"  # the commit that holds every e-text as first converted

STATS: Counter = Counter()
REMOVED: dict[str, list[str]] = {}

# ---------------------------------------------------------------------------------------------------------------------
# Printed page numbers, manuscript folio numbers and line numbers

PAGE = [
    r"\{\s*p\.\s*\d+[^{}\n]{0,6}\}",  # {p. 233}
    r"\[\s*[Pp]age\s*\d+\s*\]",  # [page 001]
    r"\[\s*(?:DhPr )?pp?\.\s*\d+\s*-?\s*\]",  # [DhPr p.2], [p. 2-]
    r"\[\d{3}\|\d{2}(?:-\d{3}\|\d{2})?\]",  # [001|08]: page and line
    r"\[P\d+[AB]?(?:/\d+| \d+)?\]",  # [P2A/9]: folio and line
    r"\[(?:S|T|Tib)\.\s*\d+\s*[ab]\.?\]",  # [S. 9a.]
    r"\[\[?\\?\s*fol\.[^\]\n]{0,14}\]\]?",  # [[fol.26r2]]
    r"\[\\fol[^\]\n]{0,12}\]",  # [\fol 9v]
    r"\(\.p\.\d+\.\)",  # (.p.9.)
    r"(?m)^[ \t]*% p\.\s?\d+[ \t]*$",
    r"\(Bibl\. Ind\.[^)\n]*p\.\s*\d+\)",
    r"(?m)^[ \t]*p\.\s?\d+[ \t]*$",  # a page number on a line of its own
]
PAREN_PAGE = r"\(p\.\s?\d+\)"  # (p.9): a page marker in GRETIL's texts and the files listed in PAREN_PAGE_ALSO
PAREN_PAGE_ALSO = {"P2CB5C9CD", "P2FFF2552"}
# (134b1), [3a], [[128b.1]], (S15b), (294v1 = GBM 901): a manuscript or block-print folio, with its side and line
FOLIO = (
    r"[(\[]{1,2}\(?\s*(?:[A-Z]\.?\s?)?\d{1,4}\s?(?:[abrv](?:\.?\s?\d{1,2})?|[AB]\d{1,2})\.?"
    r"(?:\s*=\s*GBM[ \d.]+)?\s*[)\]]{1,3}"
)
FOLIO_KEPT = {"P6F8A5FB9", "P90C4A964", "PB4A49AD3"}  # there (15a), (9a), (V. 27b) are verses and their quarters
# Page and folio references particular to one file; each runs in sequence through it.
FILE_PAGES = {
    "P2FFF2552": [r"(?<![\w(])p\.\s?\d+(?![\d)])"],  # bare page marks of the edition
    "P200C1848": [r"\(Abhidh-s \d+\)"],
    "P4393139B": [r"\(Rgv \d+\)"],
    "P446F0F53": [r"\(Bcp \d+\)"],
    "PD4672EBE": [r"\(Abhidh-k-vy \d+\)"],
    "P79437985": [r"\(Bhk \d+\)"],
    "P56C4344A": [r"\(#Uh \d+#\)"],
    "P938923DC": [r"\(#Nibandh \d+#\)"],
    "PE0CFDAE4": [r"\(Dutt \d+\)"],
    "PC6E46EBB": [r"\(Tś \d+\)"],
    "PF6119D65": [r"\(Hbṭ \d+\)"],
    "PB45C75B4": [r"\(Htu \d+\)"],
    "P6F41A143": [r"\(Ts \d+\)"],
    "PB4A49AD3": [r"\(Mvbh \d+\)"],
    "P5CE8E219": [r"\(Vv \d+\)", r"(?m)^Vv \d+[ \t]*$"],
    "PA444E331": [r"\(Vvs_\d+\)", r"(?m)^Vvs_\d+[ \t]*$"],  # page codes
    "PF88FBAEE": [r"\(Abhidh-s-bh \d+\)"],
    "PFE84A2FF": [r"\(SSS_\d+\)", r"(?m)^SSS_\d+[ \t]*$"],
    "P90C4A964": [r"\[Tvbh_\d+\]", r"(?m)^Tvbh_\d+[ \t]*$"],
    "PB0164B5E": [r"\(Pp_\d+\)", r"(?m)^Pp_\d+[ \t]*$"],
    "P2C4DE236": [r"\(Jaini_\d+\)", r"(?m)^Jaini_\d+[ \t]*$"],
    "PBBA685D6": [r"\(\d{1,3}\.\d{1,2}\)"],  # page and line
    "P3B3631B7": [r"\[\d{1,3}\.\d{1,3}\??\]", r"\[\d{3}\?\]"],  # page and line of the text commented on
    "PE8547E02": [r"\[DhPr \d+\]"],
    "P5D55E3DF": [r"\(pp_\d+\)"],
    "PA99912AF": [r"\[(?:M\d+[ab](?:, ?Sh\d+)?|Sh\d+)\]"],
    "P44480A8C": [r"(?<![\w(])\d{1,2}[rv](?!\w)"],  # bare folio sides
    "P32137138": [r"(?m)^[rv]?\d{1,2}(?=\s*///)"],  # manuscript line labels
    "P439CE0DC": [r"\(\s*(?:[1-9]|1[0-2])\s*\)", r"\[\s*(?:[1-9]|1[0-2])\s*\]"],  # line numbers counted per page
    "P7E04AFAF": [r"(?m)^[ \t]*\d+ \d+ \d+ \d{3,4}[a-z]?(?=[ \t])"],  # Sāmaveda line labels; verses are numbered
}
# Manuscript or block-print line numbers "(2)" ... "(10)" inside the text.
LINE_NUMBER = r"\((?:[1-9]|10)\)"
LINE_NUMBER_FILES = {
    # Tibetan (Wylie) layers: the lines of each folio side
    "P0111781C", "P07DCCE3D", "P0BA8D19A", "P1D3B5277", "P1D643E51", "P1EEE0E27", "P2DB71EFD", "P3088083F",
    "P339173BD", "P43A2EADA", "P53B02084", "P557F46A8", "P57EC2ACB", "P61D24912", "P64DDF66D", "P6557BD6F",
    "P692047DE", "P6EB98D99", "P73CB3C25", "P740FDF74", "P76B5FF67", "P785EFEE8", "P79A1EA21",
    "P7AD3904D", "P7FE00277", "P81AEF959", "P81B615D1", "P8943C89F", "P8BBAF02D", "P8C2257CB", "P8CC4E1E4",
    "PA05B1ACA", "PA0CB5F15", "PA0E646F6", "PA98FCA1A", "PAAE0ECE5", "PB8C2D4C4", "PBB225E8E", "PBFE6909C",
    "PC8DEAD65", "PC9404848", "PCAE050CC", "PCF523200", "PD73539D4", "PDD3DDF3C", "PDF0D19BE", "PDF214891",
    "PE43394E0", "PED4AE681", "PFE6FBA35",
    # Sanskrit manuscript transcriptions (and one translation of such lines)
    "P45A99B96", "P6DCC6AB4", "PFCF2244E", "P4118BA5B", "P28C5C558", "P06276882", "P9A49B482", "P80484769",
}
# Files of Motoi Ono's word index: a five-figure code begins each line.
PAGE_LINE_CODES = {"PD3BC130B", "P83B58385", "PE002FA9B"}  # page and line: removed
VERSE_CODES = {"P4C58E54A", "PBC16A862"}  # chapter and verse or sūtra: kept once, at its end
# DSBC-origin files formatted in place: DSBC's page markers.
DSBC_PAGES = [r"p\.\s?\d+", r"\[(?:83|८३)\]", r"(?m)^[ \t]*\([\d०-९]+\)[ \t]*$"]


def cut(pattern: str, text: str, removed: list[str]) -> str:
    """Take marks out, joining a word they stand inside; a line left empty is dropped. A mark may be divided between
    two lines, where BDRC wrapped the text inside it."""

    def replace(m: re.Match) -> str:
        found = m.group(0)
        if "\n\n" in found.strip("\n") or "\n#" in found:
            return found  # not one mark: it would run into another paragraph or a heading
        removed.append(" ".join(found.split()))
        before, after = m.string[max(0, m.start() - 1) : m.start()], m.string[m.end() : m.end() + 1]
        if before == " " and after == " ":
            return "\x03"  # one of the two spaces goes
        return "\x04"

    out = []
    for line in re.sub(pattern, replace, text).split("\n"):
        if "\x03" in line or "\x04" in line:
            line = line.replace("\x03 ", "").replace("\x03", "").replace("\x04", "")
            if not line.strip():
                continue
            line = line.rstrip()
        out.append(line)
    return "\n".join(out)


def remove_numbers(ident: str, meta: dict, body: str) -> str:
    removed = REMOVED.setdefault(ident, [])
    patterns: list[str] = []
    if meta.get("original_collection") == "DSBC":
        patterns += DSBC_PAGES
    patterns += PAGE
    if meta.get("original_collection") == "GRETIL" or ident in PAREN_PAGE_ALSO:
        patterns.append(PAREN_PAGE)
    patterns += FILE_PAGES.get(ident, [])
    if ident not in FOLIO_KEPT:
        patterns.append(FOLIO)
    if ident in LINE_NUMBER_FILES:
        patterns.append(LINE_NUMBER)
    for pattern in patterns:
        body = cut(pattern, body, removed)
    # A heading that only names a folio.
    body = cut(r"(?m)^#{1,6} (?:C[IVXL]+_)?Folio \d+[abrv]?\d*\s*$", body, removed)
    STATS["page, folio and line numbers removed"] += len(removed)
    return body


# ---------------------------------------------------------------------------------------------------------------------
# Reference codes: GRETIL's "MMK_1.1" and the like. The number is kept, the text's siglum and quarter letters are not.

OWN_SIGLA = {  # sigla written without "_"
    "P1CEE1431": r"Baudh",
    "P4FC86137": r"Ap",
    "P866560BF": r"Va\.",
    "P7204FDC4": r"Vaikh ",
    "PAE9B1A93": r"(?:TiUdgh|TimUdgh)",
}
UNDERSCORE = r"(?<![\w.\-])[A-Za-zĀ-ɏḀ-ỿ][A-Za-zĀ-ɏḀ-ỿ0-9\-]*(?:-[A-Za-zĀ-ɏḀ-ỿ]+)*_"
NUMBER = r"(?:[IVX]+,)?\d+(?:[a-z](?=[.,]\d))?(?:\s?[.,]\s?\d+(?:[a-z](?=[.,]\d))?|[\[{]\d+[\]}]|-\d+(?![\d/]))*(?:\*(?=[a-z]))?"
QUARTER = r"(?:[a-z]{1,4}(?:-[a-z])?(?![A-Za-z]))?"
EXTRA = r"(?::\d+(?:-\d+)?(?:/\d+(?:-\d+)?)?|/\d+(?:[,.\-]\d+)*(?=\)))?[.*]?"


def reference_codes(ident: str, body: str) -> str:
    sig = UNDERSCORE
    if ident == "P919205C3":  # the Ṛgveda's other numbering: eighth, lesson and group
        body, n = re.subn(r"-RV_(\d+:\d+/\d+)-", r"\1", body)
        REMOVED.setdefault(ident, []).extend(["RV_"] * n)
        STATS["reference codes reduced to their number"] += n
    if ident in OWN_SIGLA:
        sig = f"(?:{UNDERSCORE}|(?<![\\w.]){OWN_SIGLA[ident]})"
    removed = REMOVED.setdefault(ident, [])

    # 1. Between dandas, at the end of a verse: "// MMK_1.1 //" becomes "// 1.1 //".
    in_dandas = re.compile(
        rf"(?m)(?P<open>//|\|\||\||/)(?P<space>[ \t]*)(?P<sig>{sig})(?P<number>{NUMBER})(?P<quarter>{QUARTER})"
        rf"(?P<extra>{EXTRA})(?P<tail>[ \t]*(?://|\|\||\||/)|(?=[ \t]*\]?[ \t]*$)|(?=\]))"
    )
    matches = list(in_dandas.finditer(body))
    pieces, position = [], 0
    for i, m in enumerate(matches):
        pieces.append(body[position : m.start()])
        position = m.end()
        following = matches[i + 1] if i + 1 < len(matches) else None
        removed.append(m["sig"] + m["quarter"])
        halves = following and m["quarter"] and following["quarter"] not in ("", m["quarter"]) and not m["extra"]
        if halves and following["number"] == m["number"]:
            # The first part of a verse: its number comes once, after the last part.
            removed.append(m["number"])
            pieces.append(m["open"])
        else:
            pieces.append(f"{m['open']}{m['space']}{m['number']}{m['extra']}{m['tail']}")
        STATS["reference codes reduced to their number"] += 1
    body = "".join(pieces) + body[position:]

    # Before a closing danda that ends the line, and after "START", "END" or a row of asterisks.
    for pattern in (
        rf"(?m)(?<=[ \t])(?P<sig>{sig})(?=(?:{NUMBER}){QUARTER}{EXTRA}[ \t]*(?://|\|\||/|\|)[ \t]*$)",
        rf"(?m)(?<=START )(?P<sig>{sig})(?=\d)",
        rf"(?m)(?<=END )(?P<sig>{sig})(?=\d)",
        rf"(?m)(?<=\*\*\* )(?P<sig>{sig})(?=\d)",
    ):

        def strip(m: re.Match) -> str:
            removed.append(m["sig"])
            STATS["reference codes reduced to their number"] += 1
            return ""

        body = re.sub(pattern, strip, body)

    # 2. A label alone on its line becomes the number.
    alone = re.compile(
        rf"(?m)^[ \t]*[(\[]?(?P<start>START )?-?(?P<sig>{sig})(?P<number>{NUMBER}(?::\d+/\d+)?)(?P<quarter>{QUARTER})"
        rf"[)\]]?[:\-]?[ \t]*$"
    )

    def lone(m: re.Match) -> str:
        removed.append((m["start"] or "") + m["sig"] + m["quarter"])
        STATS["reference codes reduced to their number"] += 1
        return m["number"]

    body = alone.sub(lone, body)

    # 3. A label before the text moves, as the number, to the end of what it labels.
    label = re.compile(
        rf"^(?P<indent>[ \t]*)(?P<open>[(\[]?)(?P<sig>{sig})(?P<number>{NUMBER})(?P<quarter>{QUARTER})"
        rf"(?P<extra>(?::\d+(?:-\d+)?(?:/\d+(?:-\d+)?)?)?(?:\.\(\d+\.\d+(?:-\d+(?:\.\d+)?)?\))?)(?P<close>[)\]]?)"
        rf"(?:[ \t]*[:/][ \t]*|[ \t]+)(?=\S)"
    )
    double = len(re.findall(r"\|\|", body))
    slash = len(re.findall(r"//", body))
    mark = "||" if double > slash else "//"
    lines = body.split("\n")
    # A siglum that mostly stands elsewhere in the line is a citation, not a label.
    uses = Counter(m.group(0) for m in re.finditer(sig, body))
    starts = Counter(m["sig"] for m in map(label.match, lines) if m)
    labels = {s for s, n in starts.items() if n >= 3 and n >= 0.5 * uses[s]}
    out: list[str] = []
    pending = None  # (number, index of the last line of the labelled unit)

    def close() -> None:
        nonlocal pending
        if pending:
            number, last = pending
            line = out[last].rstrip()
            if re.search(rf"(?<![\d.,]){re.escape(number)}\s*(?:\|\||//|\||/)?$", line):
                removed.append(number)  # the line already ends with it
            elif line.endswith(mark) and not re.search(r"\d\s*(?:\|\||//)$", line):
                out[last] = f"{line} {number} {mark}"  # the closing dandas now enclose the number
            else:
                out[last] = f"{line} {mark} {number} {mark}"
            pending = None

    for line in lines:
        m = label.match(line)
        if m and m["sig"] in labels:
            if pending and pending[0] != m["number"]:
                close()
            elif pending:
                removed.append(m["number"])  # a verse's number is written once
            removed.append(m["sig"] + m["quarter"])
            if m["extra"]:
                removed.append(m["extra"])
            STATS["reference codes reduced to their number"] += 1
            out.append(m["indent"] + line[m.end() :])
            pending = (m["number"], len(out) - 1)
        elif not line.strip() or re.match(r"[#*=_]{2,}|#{1,6} ", line):
            close()
            out.append(line)
        else:
            out.append(line)
            if pending:
                pending = (pending[0], len(out) - 1)
    close()
    return "\n".join(out)


def word_index_codes(ident: str, body: str) -> str:
    """Motoi Ono's files, where each line begins with a five-figure code."""
    removed = REMOVED.setdefault(ident, [])
    if ident in PAGE_LINE_CODES:
        removed.extend(re.findall(r"(?m)^\d{5} ", body))
        return re.sub(r"(?m)^\d{5}(?: |$)", "", body)
    out: list[str] = []
    previous = None
    last = 0

    def close() -> None:
        if previous:
            chapter, verse = int(previous[1]), int(previous[2:])
            out[last] = f"{out[last].rstrip()} // {chapter}.{verse} //"
            out.insert(last + 1, "")

    for line in body.split("\n"):
        m = re.match(r"(\d{5}) (.*)$", line)
        if m:
            if previous and m[1] != previous:
                close()
            previous = m[1]
            removed.append(m[1])
            out.append(m[2])
            last = len(out) - 1
        else:
            if line.strip() and previous:
                close()
                previous = None
            out.append(line)
    close()
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------------------------------
# Footnotes: GRETIL's "__________NOTES__________" blocks

NOTE_MARK = re.compile(r"^_+NOTES_+\s*$")
NOTE_LINE = re.compile(r"^\[(\d+[a-z]?\*?)\] *(?=\S)")
# After a blank line the block goes on only with a mark set off by a space: "[5]ti …" there is the text again.
NOTE_AGAIN = re.compile(r"^\[(\d+[a-z]?\*?)\] +(?=\S)")


def footnotes(body: str) -> tuple[str, list[str]]:
    """Notes printed after a paragraph become footnotes; their marks "\\x02n\\x02" stay in the text."""
    lines = body.split("\n")
    out: list[str] = []
    notes: list[str] = []
    start = 0  # the first line of out that the next block of notes can refer to
    i = 0
    while i < len(lines):
        if not NOTE_MARK.match(lines[i]):
            out.append(lines[i])
            i += 1
            continue
        i += 1
        block: list[tuple[str, str]] = []
        while i < len(lines):
            if not lines[i].strip():
                j = i
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines) and NOTE_AGAIN.match(lines[j]):
                    i = j
                    continue
                break
            m = NOTE_LINE.match(lines[i])
            if not m:
                break
            block.append((m[1], lines[i][m.end() :].strip()))
            i += 1
        for label, text in block:
            notes.append(text)
            mark = f"\x02{len(notes)}\x02"
            for k in range(len(out) - 1, start - 1, -1):
                if f"[{label}]" in out[k]:
                    head, _, tail = out[k].rpartition(f"[{label}]")
                    out[k] = head + mark + tail
                    break
            else:
                # No mark in the text: the note is referred to at the end of the passage before it.
                for k in range(len(out) - 1, -1, -1):
                    if out[k].strip() and not out[k].startswith("#"):
                        out[k] += mark
                        STATS["footnotes without a mark in the text, attached to the passage"] += 1
                        break
        start = len(out)
        out.append("")
        STATS["footnotes"] += len(block)
    return "\n".join(out), notes


# ---------------------------------------------------------------------------------------------------------------------
# Escaping


def escape(text: str) -> str:
    """readable.escape, and addresses kept from turning into links."""
    text = readable.escape(text)
    text = re.sub(r"(?<=[\w.+\-])@(?=[\w\-]+\.)", r"\\@", text)
    text = re.sub(r"\b(https?|ftp):(?=//)", r"\1\\:", text)
    return re.sub(r"\bwww\.(?=\w)", r"www\\.", text)


# ---------------------------------------------------------------------------------------------------------------------
# Layout

CLOSE_END = re.compile(
    r"(?:\.\.\s*[\d०-९]+\s*$)|"
    r"(?:\|\||//|॥|।।)(?:\s*[\[(]?[\d०-९][\d०-९.,:\-– ]*[a-d]?[\])]?\s*(?:\|\||//|[|।॥/])?)?[)\]\"”’'\s\x02\d]*$"
)
END_PUNCT = re.compile(r"(?:[|।॥/.;:?!,]|\s[-–—]+|--)[\d०-९)\]\"”’'\s\x02]*$")
MID_PUNCT = re.compile(r"(?:\||।|॥|//|(?<=\s)/(?=\s)|[.?!](?=\s))\s*(?![\s\d०-९|।॥/)\]\"”’'.\-–])\S")
GLUED = re.compile(r"(?<=[|।॥/])(?<![^\s|।॥/][/])(?=[^\s|।॥/)\]\d०-९\"”’'.,;:?!\-–\x02])")
LONG = 110


def stanza_end(line: str) -> bool:
    return bool(CLOSE_END.search(line))


def mid_punct(line: str) -> bool:
    return bool(MID_PUNCT.search(re.sub(r"\.{2,}|…", " ", line)))


def long_line(line: str) -> bool:
    if len(line) > 200:
        return True
    if len(line) > LONG:
        return not (END_PUNCT.search(line) and not mid_punct(line))
    return len(line) > 80 and mid_punct(line)


def join(lines: list[str], keep_hyphens: bool) -> str:
    """Lines of running prose as one."""
    prepared = []
    for i, line in enumerate(lines):
        line = line.strip()
        following = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if re.search(r"[^\W\d_]-$|[ऀ-ॣॱ-ॿ]-$", line) and re.match(r"[^\W\d_]|[ऀ-ॣ]", following):
            vowel = re.match(r"[aāiīuūṛṝḷeoAĀIĪUŪṚEOअ-औ]", following)
            if keep_hyphens:
                # The text marks the members of compounds with hyphens: the hyphen stays.
                line += "\x00"
                STATS["line-end hyphens kept (compound hyphens)"] += 1
            elif vowel or re.search(r"(?:āha|uktam|uktaṃ|ktam|आह|उक्तम्)-$", line):
                line += "\x01"  # a dash before a quotation
                STATS["line-end dashes kept"] += 1
            else:
                STATS["words joined at a line-end hyphen"] += 1
        prepared.append(line)
    text = readable.join_wrapped(prepared)
    return text.replace("\x00 ", "").replace("\x00", "").replace("\x01", "")


def glued_verse(text: str) -> list[str] | None:
    """A verse whose line breaks BDRC replaced by nothing: "first quarter |second quarter || 1 ||"."""
    if not stanza_end(text):
        return None
    parts = [p.strip() for p in GLUED.split(text)]
    if 2 <= len(parts) <= 6 and all(8 <= len(p) <= LONG for p in parts):
        return parts
    return None


def restore_breaks(text: str) -> str:
    """A space where BDRC joined two lines after a danda with nothing between them."""
    new, n = GLUED.subn(" ", text)
    STATS["spaces restored after a danda where two lines were joined"] += n
    return new


def verse_blocks(lines: list[str], restore: bool = False) -> list[str]:
    escaped: list[str] = []
    for line in lines:
        escaped.append(escape(restore_breaks(line) if restore else line))
        if stanza_end(line):
            escaped.append("")
    return readable.stanzas(escaped)


def prose_blocks(text: str, restore: bool = False) -> list[str]:
    return [escape(p) for p in readable.paragraphs(restore_breaks(text) if restore else text)]


def sentences(lines: list[str]) -> bool:
    """Whether lines that no double danda closes are prose set a sentence to a line rather than verse."""
    if stanza_end(lines[-1]) or not any(map(mid_punct, lines)) and len(lines) <= 6:
        lengths = [len(line) for line in lines]
        return len(lines) > 8 and min(lengths[:-1]) < 0.45 * max(lengths)
    lengths = [len(line) for line in lines]
    return len(lines) > 6 or len(lines) >= 3 and min(lengths[:-1]) < 0.45 * max(lengths)


# A line that ends in its own section number, "… / 1,1.7 /", "… ॥ १२ ॥", "… (3.4)", or begins with one, "2.2.13: …".
SECTION = r"[\d०-९]+(?:(?:[.,:|\-]|\{|\[)[\d०-९]+[}\]]?)*[a-z]{0,4}\*?"
SECTION_END = re.compile(
    rf"(?:(?:\|\||//|\||/|॥|।|\.\.)\s*[\[(]?{SECTION}[\])]?\s*(?:\|\||//|\||/|॥|।)?"
    rf"|[\[(]\d+(?:[.,]\d+)+[a-z]*[\])])\s*\]?(?:\x02\d+\x02)*\s*$"
)
SECTION_START = re.compile(r"(\d+(?:[.,]\d+)+[a-z]{0,4})[:.]?\s+\S")


def numbered_units(lines: list[str]) -> list[list[str]]:
    """Where lines that follow one another each carry a section number, each numbered unit apart; else all together."""
    for pattern, ending in ((SECTION_END.search, True), (SECTION_START.match, False)):
        marked = [bool(pattern(line)) for line in lines]
        if not ending:
            # A number repeated at the head of line after line labels the lines of one section, not units.
            labels = [m[1] for m in map(pattern, lines) if m]
            if len(labels) != len(set(labels)):
                continue
        if any(a and b for a, b in zip(marked, marked[1:])):
            units: list[list[str]] = [[]]
            for line, numbered in zip(lines, marked):
                if numbered and not ending and units[-1]:
                    units.append([])
                units[-1].append(line)
                # A line wholly in brackets is a heading of the section, not the start of the next unit.
                if ending and (numbered or re.fullmatch(r"\(.*\)", line)):
                    units.append([])
            return [unit for unit in units if unit]
    return [lines]


def chunk_blocks(lines: list[str], style: str, keep_hyphens: bool) -> list[str]:
    """The Markdown for lines that the source sets together, between blank lines."""
    lines = [readable.clean_spaces(line) for line in lines]
    lines = [line for line in lines if line]
    if not lines:
        return []
    units = numbered_units(lines)
    if len(units) > 1:
        # First make one line of a bracketed heading that runs over two.
        whole: list[str] = []
        for line in lines:
            if whole and whole[-1].startswith("(") and ")" not in whole[-1] and line.endswith(")"):
                whole[-1] = join([whole[-1], line], keep_hyphens)
            else:
                whole.append(line)
        units = numbered_units(whole)
    if len(units) > 1:
        STATS["numbered units set apart"] += len(units)
        return [block for unit in units for block in chunk_blocks(unit, style, keep_hyphens)]
    if style == "filled":
        # BDRC wrapped these files at about 90 characters: a shorter line before another is a break of the text's own.
        parts: list[list[str]] = [[]]
        for i, line in enumerate(lines):
            parts[-1].append(line)
            if len(line) < 70 and i + 1 < len(lines):
                parts.append([])
        if len(parts) > 1 and all(len(p) == 1 and len(p[0]) <= LONG for p in parts):
            return verse_blocks([p[0] for p in parts], restore=True)
        blocks: list[str] = []
        for part in parts:
            text = join(part, keep_hyphens)
            verse = glued_verse(text)
            blocks += verse_blocks(verse, restore=True) if verse else prose_blocks(text, restore=True)
        return blocks
    if style == "wrapped":
        if 1 < len(lines) <= 8 and all(len(l) <= LONG and not mid_punct(l) and END_PUNCT.search(l) for l in lines):
            return verse_blocks(lines)
        blocks, prose = [], []
        for line in lines:
            prose.append(line)
            if stanza_end(line):
                blocks += prose_blocks(join(prose, keep_hyphens))
                prose = []
        if prose:
            blocks += prose_blocks(join(prose, keep_hyphens))
        return blocks
    # "lined": the lines are the source's own.
    blocks, verse, prose = [], [], []

    def flush() -> None:
        nonlocal verse, prose
        if prose:
            blocks.extend(prose_blocks(join(prose, keep_hyphens)))
        if len(verse) == 1:
            blocks.extend(prose_blocks(verse[0]))
        elif verse and sentences(verse):
            blocks.extend(prose_blocks(join(verse, keep_hyphens)))
        elif verse:
            blocks.extend(verse_blocks(verse))
        verse, prose = [], []

    for line in lines:
        previous = (prose or verse or [""])[-1]
        if previous.endswith("-") and line[:1].islower() and (prose or mid_punct(previous) or mid_punct(line)):
            # A word divided between two lines of prose.
            if verse:
                carried = verse.pop()
                flush()
                prose = [carried]
            prose.append(line)
            continue
        if long_line(line):
            if prose and END_PUNCT.search(previous):
                flush()
            elif verse:
                flush()
            prose.append(line)
        else:
            if prose:
                flush()
            verse.append(line)
            if stanza_end(line):
                flush()
    flush()
    return blocks


def file_style(meta: dict, body: str) -> str:
    lines = [l.strip() for l in body.split("\n") if l.strip() and not l.startswith("#")]
    if not lines:
        return "lined"
    lengths = sorted(map(len, lines))
    n = len(lines)
    median, ninth = lengths[n // 2], lengths[int(n * 0.9)]
    if meta.get("original_collection") != "GRETIL" and ninth >= 85 and ninth <= 130:
        return "filled"
    if sum(l > 130 for l in lengths) / n <= 0.04:
        hyphen = sum(l.endswith("-") for l in lines) / n
        mid = sum(mid_punct(l) for l in lines) / n
        no_end = sum(not END_PUNCT.search(l) for l in lines) / n
        if (mid >= 0.15 and no_end >= 0.2) or (hyphen >= 0.12 and mid >= 0.1) or no_end >= 0.7 and median >= 40:
            return "wrapped"
    return "lined"


def heading_text(text: str) -> str:
    # "CIII_Verses 1-20": the code is the chapter number, which is kept.
    m = re.match(r"C([IVXL]+)_(.*)$", text)
    if m:
        STATS["heading codes reduced to the chapter number"] += 1
        return f"{m[1]}. {m[2]}"
    return text


def blocks_of(body: str, style: str, keep_hyphens: bool) -> tuple[str | None, list[str]]:
    """The title line and the Markdown blocks of a source body."""
    lines = body.split("\n")
    title = None
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and re.match(r"# ", lines[0]):
        title = lines.pop(0)[2:].strip()
    shift = 1 if any(re.match(r"# \S", l) for l in lines) else 0
    blocks: list[str] = []
    chunk: list[str] = []

    def flush() -> None:
        blocks.extend(chunk_blocks(chunk, style, keep_hyphens))
        chunk.clear()

    for line in lines:
        heading = re.match(r"(#{1,6}) +(\S.*)$", line)
        if heading:
            flush()
            level = min(6, len(heading[1]) + shift)
            blocks.append(f"{'#' * level} {escape(heading_text(readable.clean_spaces(heading[2])))}")
        elif not line.strip():
            flush()
        else:
            chunk.append(line)
    flush()
    return title, blocks


def format_sanskrit(ident: str, meta: dict, body: str) -> str:
    body = repairs.source(ident, body)
    body = sections.arrange(ident, body)
    if meta.get("original_collection") != "DSBC":
        entities = len(re.findall(r"&#?\w+;", body))
        if entities:
            STATS["character references decoded"] += entities
            body = html.unescape(body)
    # What is left of HTML mark-up whose angle brackets were lost.
    body = cut(r"(?m)^[ \t]*/?blockquote[ \t]*$", body, REMOVED.setdefault(ident, []))
    body, notes = footnotes(body)
    body = repairs.apparatus(ident, body, notes)
    if ident in PAGE_LINE_CODES | VERSE_CODES:
        body = word_index_codes(ident, body)
    body = remove_numbers(ident, meta, body)
    if meta.get("original_collection") != "DSBC":
        body = reference_codes(ident, body)
    style = file_style(meta, body)
    words = max(1, len(body.split()))
    keep_hyphens = len(re.findall(r"(?<=[^\W\d_])-(?=[^\W\d_])", body)) / words > 0.05
    STATS[f"files laid out as {style}"] += 1
    title, blocks = blocks_of(body, style, keep_hyphens)
    text = "\n\n".join(blocks)
    definitions = []
    for number, note in enumerate(notes, start=1):
        definitions.append(f"[^{number}]: {escape(readable.clean_spaces(note))}")
    text = re.sub("\x02(\\d+)\x02", r"[^\1]", text)
    if definitions:
        text += "\n\n" + "\n".join(definitions)
    head = f"# {escape(readable.clean_spaces(title))}\n\n" if title is not None else ""
    return f"{head}{text}\n"


# Tibetan-script extracts: unproofread OCR. Only what is certain is changed.

TIBETAN_PAGE = r"[ \t]*<p\d+-\d+>"  # volume and page of the collated edition


def format_tibetan(ident: str, body: str) -> str:
    removed = REMOVED.setdefault(ident, [])
    removed.extend(m.strip() for m in re.findall(TIBETAN_PAGE, body))
    body = re.sub(TIBETAN_PAGE, "", body)
    body = repairs.controls(body)
    lines = body.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    title = lines.pop(0)[2:].strip() if lines and lines[0].startswith("# ") else None
    blocks: list[str] = []
    chunk: list[str] = []

    def flush() -> None:
        joined: list[str] = []
        for line in chunk:
            if joined and joined[-1].endswith("་"):
                joined[-1] += line  # a line ending in a tsheg runs on
                STATS["Tibetan lines joined after a tsheg"] += 1
            else:
                joined.append(line)
        if joined:
            blocks.append(readable.verse([escape(line) for line in joined]))
        chunk.clear()

    for line in lines:
        line = readable.clean_spaces(line)
        if line:
            chunk.append(line)
        else:
            flush()
    flush()
    head = f"# {escape(readable.clean_spaces(title))}\n\n" if title is not None else ""
    return head + "\n\n".join(blocks) + "\n"


# ---------------------------------------------------------------------------------------------------------------------
# Front matter: edited line by line, so that every key and value stays as it was


def read(path: Path) -> tuple[list[str], str]:
    _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
    return head.rstrip("\n").split("\n"), body


def values(head: list[str]) -> dict:
    meta = {}
    for line in head:
        m = re.match(r"([a-z_]+): *(.*)$", line)
        if m:
            value = m[2]
            if len(value) > 1 and value[0] == value[-1] == '"':
                value = json.loads(value)
            meta[m[1]] = value
    return meta


def front(head: list[str], rebuilt_from: str | None = None) -> str:
    meta = values(head)
    out = [line for line in head if not re.match(r"(plain|rebuilt_from):", line)]

    def add(key: str, value: str, after: str) -> None:
        if key in meta or not value:
            return
        position = next((i + 1 for i, line in enumerate(out) if line.startswith(after + ":")), len(out))
        out.insert(position, f"{key}: {json.dumps(value, ensure_ascii=False)}")

    add("source_url", meta.get("source_repository", ""), "source_repository")
    editor, publisher, year = (meta.get(k, "") for k in ("editor", "publisher", "year"))
    if editor or publisher:
        editor, publisher, year = (v.strip(" .,;") for v in (editor, publisher, year))
        parts = [f"ed. {editor}" if editor else "", ", ".join(x for x in (publisher, year) if x)]
        add("source_edition", ". ".join(p for p in parts if p) + ".", "source_url")
    if rebuilt_from:
        out.append(f"rebuilt_from: {json.dumps(rebuilt_from, ensure_ascii=False)}")
    return "---\n" + "\n".join(out) + "\n---\n"


def write(path: Path, text: str) -> None:
    if path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")
        STATS["files written"] += 1


# ---------------------------------------------------------------------------------------------------------------------


def rebuild(path: Path, source: str) -> None:
    head, body = read(path)
    title = re.search(r"(?m)^# (.*)$", body)[1]
    if "plain: true" in head:
        title = escape(readable.clean_spaces(title))
    _, theirs, text = (DSBC / source).read_text(encoding="utf-8").split("---\n", 2)
    text = re.sub(r"\A\n*# .*\n", "", text)
    # What dsbc records about the text itself holds for this copy of it.
    head = corrections.inherit(head, theirs)
    write(path, f"{front(head, f'dsbc: {source}')}# {title}\n{text}")
    STATS["files rebuilt from dsbc"] += 1


TRANSLITERATE = """
import json, re, sys
from dsbc import translit
from dsbc.cli import _transliterate_markdown
translit.NUKTA_RE = re.compile("(?!)")  # BDRC's transliterations keep the nukta, so these do too
json.dump([_transliterate_markdown(t) for t in json.load(sys.stdin)], sys.stdout)
"""


def transliterate(paths: list[Path], rebuilt: dict[str, str]) -> None:
    jobs = []
    for path in paths:
        head, _ = read(path)
        source = values(head)["transliterated_from"]
        source_head, source_body = read(ROOT / source)
        head = corrections.inherit(head, "\n".join(source_head))
        jobs.append((path, head, source, source_body))
    result = subprocess.run(
        ["uv", "run", "--quiet", "--project", str(DSBC), "python", "-c", TRANSLITERATE],
        input=json.dumps([job[3] for job in jobs]),
        capture_output=True,
        text=True,
        check=True,
    )
    for (path, head, source, _), body in zip(jobs, json.loads(result.stdout)):
        origin = f"dsbc: {rebuilt[source]}" if source in rebuilt else None
        write(path, front(head, origin) + body)
        STATS["transliterations made again"] += 1


DEVANAGARI = """
import json, sys
from aksharamukha import transliterate
text = json.load(sys.stdin)
json.dump(transliterate.process("IAST", "Devanagari", text, nativize=False).replace("..", "॥"), sys.stdout)
"""


def restore_layout(files: dict[str, str]) -> None:
    """Give the e-texts of layout_from.json the spacing of the dsbc file named for each (relayout.py)."""
    for name, source in files.items():
        path = ROOT / name
        head, body = read(path)
        other = read(DSBC / source)[1].replace("\\", "")
        done = subprocess.run(
            ["uv", "run", "--quiet", "--project", str(DSBC), "python", "-W", "ignore", "-c", DEVANAGARI],
            input=json.dumps(other), capture_output=True, text=True, check=True,
        )
        new = relayout.relayout(body, json.loads(done.stdout))
        if new != body:
            write(path, front(head) + new)
            STATS["files given the spacing of a dsbc file"] += 1


def restore(ident: str) -> None:
    """The plain files of an e-text, as first converted from BDRC, back from git."""
    names = [f"texts/{folder}/{ident}.md" for folder in ("devanagari", "romanized", "tibetan-script")]
    found = 0
    for name in names:
        result = subprocess.run(["git", "-C", str(ROOT), "show", f"{PLAIN}:{name}"], capture_output=True)
        if result.returncode == 0:
            (ROOT / name).write_bytes(result.stdout)
            found += 1
    if not found:
        sys.exit(f"{ident}: no file in commit {PLAIN}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--removed", type=Path, help="write the numbers and codes removed, per file, to this JSON file")
    parser.add_argument(
        "--redo",
        nargs="+",
        metavar="ID",
        default=[],
        help=f"format these e-texts again from the plain files of commit {PLAIN} (after changing a rule or a data file)",
    )
    args = parser.parse_args()
    for ident in args.redo:
        restore(ident)

    rebuilt = json.loads(REBUILD.read_text(encoding="utf-8"))["files"]
    sibling = DSBC.is_dir() and shutil.which("uv") is not None
    translations: list[Path] = []
    for path in sorted((ROOT / "texts").rglob("*.md")):
        name = path.relative_to(ROOT).as_posix()
        head, body = read(path)
        meta = values(head)
        if name in rebuilt:
            if DSBC.is_dir():
                rebuild(path, rebuilt[name])
            else:
                STATS["left as they are: ../dsbc not found"] += 1
        elif "transliterated_from" in meta:
            if sibling:
                translations.append(path)
            else:
                STATS["left as they are: ../dsbc or uv not found"] += 1
        elif meta.get("plain") == "true":
            if meta.get("script") == "tibt":
                new = format_tibetan(path.stem, body)
            else:
                new = format_sanskrit(path.stem, meta, body)
            write(path, front(head) + new)
            STATS["files formatted in place"] += 1
        else:
            STATS["files already formatted"] += 1
    if sibling:
        restore_layout(json.loads(LAYOUT_FROM.read_text(encoding="utf-8"))["files"])
    if translations:
        transliterate(translations, rebuilt)
    corrections.apply(ROOT, read, write)
    corrections.write_catalog(ROOT, read, values)

    if args.removed:
        args.removed.write_text(json.dumps({k: v for k, v in REMOVED.items() if v}, ensure_ascii=False), encoding="utf-8")
    for label, count in sorted(STATS.items()):
        print(f"{count:>9,}  {label}")


if __name__ == "__main__":
    main()
