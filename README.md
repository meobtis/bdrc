# bdrc

Sanskrit e-texts from the [Buddhist Digital Resource Center](https://www.bdrc.io) (BDRC), converted to Markdown for the
[MEOBTIS](https://meobtis.github.io) index of Buddhist texts in Sanskrit.

BDRC publishes its e-texts as open data in the [OpenPecha-Data](https://github.com/Openpecha-Data) GitHub organisation,
one repository per e-text. All 9,804 repositories were scanned; the 785 whose text is predominantly Sanskrit in
Devanāgarī (90) or Roman transliteration (695) are converted here, with every volume of a text in one file. The text is
unchanged; each file's front matter gives the title, editor, publisher and year (where BDRC records them), the
original collection the e-text came from (GRETIL or DSBC, where stated), and the OpenPecha-Data repository it was
taken from (`bdrc_id`).

Some e-texts are the same text as one in GRETIL, DSBC or SARIT, which BDRC mirrors; they are kept as BDRC publishes them.
Sanskrit that BDRC holds as Tibetan-script transliteration inside Tibetan-language volumes is in `texts/tibetan-script/`:
for each of the 1,328 e-texts with at least 20 such lines, the Sanskrit lines (recognised by Sanskrit-only Tibetan letters
and vowel signs such as ཱ, ྀ, ཾ, ཊ, ཎ, ཥ) are extracted in order, with the Tibetan text omitted. These are OCR-derived and
unproofread, and a few of the largest files are mostly OCR noise.

Each of the 90 Devanāgarī e-texts also has an IAST transliteration in `texts/romanized/` (made with Aksharamukha 2.3;
the Devanāgarī file is the authoritative text; its front matter says `transliterated_from`).

Each file has `language` (`sa` unless BDRC's metadata says otherwise: some are the Tibetan (Wylie), English, Pāli or Gāndhārī layer of a critical edition, kept for completeness) and `buddhist: true` or `false`; the MEOBTIS index lists the Sanskrit Buddhist ones.

See [CATALOG.md](CATALOG.md) for the list.
