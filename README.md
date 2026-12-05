# bdrc

Sanskrit e-texts from the [Buddhist Digital Resource Center](https://www.bdrc.io) (BDRC), converted to Markdown for the
[MEOBTIS](https://meobtis.github.io) index of Buddhist texts in Sanskrit.

BDRC publishes its e-texts as open data in the [OpenPecha-Data](https://github.com/Openpecha-Data) GitHub organisation,
one repository per e-text. All 9,804 repositories were scanned; the 785 whose text is predominantly Sanskrit in
Devanāgarī (90) or Roman transliteration (695) are converted here, with every volume of a text in one file. The text is
laid out as readable Markdown, and that of 367 e-texts which came from DSBC is taken from the MEOBTIS `dsbc` repository
(see [Conversion](#conversion)); each file's front matter gives the title, editor, publisher and year (where BDRC records them), the
original collection the e-text came from (GRETIL or DSBC, where stated), and the OpenPecha-Data repository it was
taken from (`bdrc_id`).

Some e-texts are the same text as one in GRETIL, DSBC or SARIT, which BDRC mirrors; they are kept as BDRC publishes them.
Where two e-texts have the same text, the later one names the first (`duplicate_of`).
Sanskrit that BDRC holds as Tibetan-script transliteration inside Tibetan-language volumes is in `texts/tibetan-script/`:
for each of the 1,328 e-texts with at least 20 such lines, the Sanskrit lines (recognised by Sanskrit-only Tibetan letters
and vowel signs such as ཱ, ྀ, ཾ, ཊ, ཎ, ཥ) are extracted in order, with the Tibetan text omitted. These are OCR-derived and
unproofread, and a few of the largest files are mostly OCR noise.

Each of the 90 Devanāgarī e-texts also has an IAST transliteration in `texts/romanized/` (made with Aksharamukha 2.3;
the Devanāgarī file is the authoritative text; its front matter says `transliterated_from`, and dandas are written `|`
and `||`).

Each file has `language` and `buddhist: true` or `false`; the MEOBTIS index lists the Sanskrit Buddhist ones. Of the
785 e-texts in Latin or Devanāgarī script, 691 are Sanskrit (`sa`), 2 Sanskrit mixed with another language (`mixed`),
73 Tibetan in Wylie (`bo`), 15 English (`en`), 1 Chinese (`zh`), 1 Newar (`new`), 1 Pāli (`pi`) and 1 Gāndhārī
(`pgd`). The non-Sanskrit ones are mostly layers of multilingual editions, kept for completeness. `language_note`,
`buddhist_note` and `content_note` give reasons and limits.

See [CATALOG.md](CATALOG.md) for the list.

## Markdown layout

The files are written to be read as they stand, in the same way in every MEOBTIS source repository:

- A title, headings for chapters and sections, one paragraph per line, and one verse line per line with a blank line
  between stanzas.
- Section and verse numbers are kept. Line numbers, printed page numbers and manuscript folio numbers are left out;
  cite from the printed edition or the source.
- Words divided at a line end are joined.
- Ordinary Markdown: signs in the text that Markdown would read as markup are escaped with a backslash.

## Conversion

```bash
python3 scripts/format_texts.py                      # rebuilt texts, transliterations, corrections, CATALOG.md
python3 scripts/format_texts.py --redo P1BBB8BE4     # one e-text again from the plain file, after changing a rule
```

The script rewrites `texts/` and `CATALOG.md` in place; running it again changes nothing. It needs the `dsbc`
repository beside this one (and `uv`) for the first two points below, and no network. An e-text formatted in place is
formatted once, from the plain file as converted from BDRC (commit `88ffbf5`); `--redo` takes that file back from git.

Everything a person decides is in files to edit by hand:

| File | Holds | After a change |
|---|---|---|
| [`scripts/corrections.json`](scripts/corrections.json) | titles, languages, notes of single files | run the script |
| [`scripts/section_order.json`](scripts/section_order.json) | the order of each e-text's sections, and the evidence | `--redo` the IDs |
| [`scripts/repairs.json`](scripts/repairs.json) | single strings repaired in single e-texts | `--redo` the IDs |
| [`scripts/dsbc_rebuild.json`](scripts/dsbc_rebuild.json) | which files are rebuilt from `dsbc` | run the script (`--redo` after removing one) |
| [`scripts/layout_from.json`](scripts/layout_from.json) | which files take their spacing from a `dsbc` file | run the script (`--redo` after removing one) |

- **DSBC-origin e-texts.** BDRC's copies had lost line breaks and verse numbers. For the 367 files listed in
  [`scripts/dsbc_rebuild.json`](scripts/dsbc_rebuild.json) the text is rebuilt from the corresponding file of `dsbc`,
  under BDRC's file name and front matter; `rebuilt_from` names the file. What `dsbc` records about the text
  (`language`, `buddhist`, their notes, `author`, `content_note`, `script_note`) is copied with it. A file is listed only where the two
  texts match; those holding only part of a DSBC book, or with no clear match, keep BDRC's text.
- **Run-together e-texts.** Where BDRC's copy lost the spaces and line breaks of a text that `dsbc` has in the other
  script ([`scripts/layout_from.json`](scripts/layout_from.json)), they are restored from there
  ([`scripts/relayout.py`](scripts/relayout.py)); the letters stay BDRC's.
- **Transliterations** are made again from the formatted Devanāgarī files, with the transliterator of `dsbc` (keeping
  the nukta).
- **All other e-texts** are formatted in place, once: a file as converted from BDRC has `plain: true` in its front
  matter, and a formatted file does not.
  - Sections. BDRC records no order for the sections of an e-text, and the first conversion set them in the order of
    their headings as strings. They are put in the order of the text ([`scripts/sections.py`](scripts/sections.py)).
    Some sections ran on into those after them, so that passages stood twice: each such passage is printed once, under
    its own section. Headings with nothing under them, and lines the database printed where it had no text
    ("commentary", "Chapter Empty", "No English"), are left out.
  - Left out: page, folio and manuscript line numbers (the rules, some of them for single files, are at the top of the
    script).
  - Reference codes such as `// MMK_1.1 //` or a line label `Baudh1.1.1.6ab/` are reduced to the section or verse
    number, written once at its end. Citations of other passages are kept.
  - Notes printed in `__NOTES__` blocks are Markdown footnotes. A heading code such as `CIII_` becomes the chapter
    number, `III.`.
  - Where BDRC joined two lines after a danda with nothing between them, the line break of a verse, or a space, is
    restored. Character references such as `&#8216;` are decoded.
  - Numbers whose kind is not clear are kept.
  - Defects of the e-texts ([`scripts/repairs.py`](scripts/repairs.py)): characters left from legacy fonts or read in
    the wrong encoding, HTML line breaks, control characters, TeX and note codes (their notes become footnotes).
- **Tibetan-script extracts** are unproofread OCR: only layout and escaping are applied, one line of the source to a
  line (joined where a line ends in a tsheg), and the page references `<p2-725>` are left out.
- `source_url` and `source_edition` in the front matter repeat what it already records.
- Titles, editors, years and notes that need correcting, file by file, are in
  [`scripts/corrections.json`](scripts/corrections.json), applied on every run; `null` removes a field.
- [`scripts/readable.py`](scripts/readable.py) holds the Markdown rules shared with the other MEOBTIS source
  repositories.
