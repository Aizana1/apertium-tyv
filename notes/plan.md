# Project plan

Extending apertium-tyv to social-media texts. Branch `social-media-coverage`. After each step the work stops for review. Linguistic decisions are made by the project author, a native speaker of Tuvan.

Main principle: the normative analyzer and generator stay strict; errors are recognised only by a separate relaxed mode.

| # | Step | Status |
|---|---|---|
| 1 | Environment, build, `make test`, `eval/`, `notes/baseline.md` | done |
| 2 | Data preparation, dev/test split, measurement script, baseline measurement | done |
| 3 | Top-500 list for manual annotation, guidelines, IAA sample | done: top 500 and IAA (kappa 0.806) |
| 3a | Gold standard of analyses (400 units from test) | done: 151 annotated (`scripts/gold_page.py`) |
| 3b | Declaring 13 undeclared tags | done |
| 4 | Lexicon (lexicon_gap, proper_name) | batches 1 and 2 done (reviewed by the author); the remaining lexicon_gap words are not done |
| 5 | Morphology (morph_gap: contracted forms, -ңерем, particles, postpositions) | partly done (reviewed by the author): cases of abbreviations, көөр/бээр, -ңерем, эккеп; `<pres>` and `<gna_when>` (тур мен, турда), кээп, апкан; the rest is not done |
| 6 | Relaxed mode `tyv-morph-relax` + gluing of particles | done: `make relax`, `scripts/relax.py` |
| 7 | Evaluation on test | done: `notes/results.md` |

## 1. Environment — done

See `notes/baseline.md`. eval: P 95.03 / R 97.93 / F 96.46. `make test`: all 21 corpora pass after the expected files were updated for the new tool versions (de74732).

## 2. Data and measurement — done

See `notes/coverage_baseline.md`. Scripts `scripts/prepare_corpus.py`, `scripts/coverage.py`. Baseline coverage (038f717), **frozen on 2026-11-27**: dev 79.2 %, test 78.8 % ("X- Y" and "X дыр/ла/ле/даа" are glued and marked, hyphenated clitics are analysed as in lt-proc). Second freeze after the decisions on particles: дээ/тээ, тур/түр, та and others are not glued; "анаа" is not counted as a keyboard error. Third freeze on 2026-12-10: texts in decorative fonts and Russian single letters are excluded; dev 79.5 %, test 79.1 %. The test split is locked until step 7 (except for step 3a, see below).

## 3. List for annotation — done

`scripts/make_annotation_list.py` → `../apertium-tyv-data/annotation_top500.csv` and `annotation_iaa100.csv`. Two columns are annotated: `category` (what is the matter with the spelling) and `norm_status` (known / lexicon_gap / morph_gap; known is set by `scripts/fill_norm_status.py`). Rules: `notes/annotation_guidelines.md`, part 1. After the annotation: inter-annotator agreement (`scripts/iaa.py`: share of matches and Cohen's kappa for the main label of category, binary for each category, and for norm_status).

Result (2026-12-14, 100 rows, all 100 filled in by both annotators): main label — agreement 87.0 %, Cohen's kappa 0.806. Binary: keyboard_error 0.940; russian 0.922; correct 0.769; typo 0.421; abbr_sms 0.374 (the last two have few examples: 6 and 3, 3 and 7). normative_form agrees in 89.8 % of 49 rows. Agreement on norm_status was not computed: the second annotator did not fill in this column. The mistyped label `hypen_spacing` (I080) was corrected only in a temporary copy. The author's labels are taken in their current state, after the edits of 11–14 December; with the labels of 10 December: 86.0 %, kappa 0.790.

## 3a. Gold standard of analyses — done (151 units)

Aim: to measure not only coverage but also the precision and recall of analyses on social-media texts, for the strict and the relaxed analyzer.

- `scripts/gold.py sample` → `../apertium-tyv-data/gold_test400.csv`: 400 lt-proc units from the original (unglued) test text, proportional to category × kind, seed 42. For each unit: the context and all analyses of the original analyzer 038f717 (`../apertium-tyv-038f717/`, a separate git worktree).
- The author fills in `intended_form` (what the writer meant to write) and `gold_analyses` (the right analyses, separated by `/`). `gold.py fill` adds the analyses of intended_form as candidates.
- `gold.py eval --mode strict`: the reference for a misspelled unit is "unknown" (`*surface`); `--mode relaxed`: the reference is the analyses of intended_form. P/R/F is computed by `eval/evaluate-morph.py` itself, so the figures are comparable with eval/. They are given for all units and separately for correctly written and misspelled ones.
- The baseline P/R/F is the build 038f717; in step 7 the same file is evaluated with the final strict analyzer and the relaxed mode. If the final analyzer gives a new analysis that is not in the reference, the author checks it.
- Words from this sample are not added to the lexc on its basis (only if they occur independently in the dev annotation).

Annotation rules: `notes/annotation_guidelines.md`, part 2.

## 3b. Declaring 13 tags — done

Tags used in the lexc but not declared in Multichar_Symbols (`des`, `ger_perf`, `gna_lim`, `gna_mod`, `gna_unac`, `gpr_like`, `gpr_perf`, `perf`, `pol`, `ppi`, `resu`, `unac`, `unk`; list and line numbers in `notes/baseline.md`). Because of this lt-proc printed them escaped (`\<des\>`).

1. The author decides on the names and meanings of the tags (keep them or rename them to standard Apertium tags).
2. **Separate commit**: declaring the tags in Multichar_Symbols (and renaming, if decided), with no other lexc changes.
3. `make`, `make test` (update expected only for entries whose escaping or tag names changed, checking that the set of analyses is the same), `eval/` not worse than the baseline.
4. To be done before step 4, so that new lexc entries use the right tags from the start.

Outcome (commit 6acc4a2): 11 tags declared, `resu` → `<emph>`, `ppi` → `<perf><ifi>`, `perf` in -ыптар → `<perf><aor>`. `des`, `unac`, `gna_unac`, `gna_lim`, `gna_mod`, `gpr_like`, `gpr_perf`, `pol`, `ger_perf`, `perf`, `unk` are declared under their old names. Meanings: `notes/baseline.md`, "Meanings of the tags".

## 4. Lexicon — batches 1 and 2 done

Only lexicon_gap (and proper_name, in separate batches). In addition (from the comments in the annotation): "үен" is a word of its own with the same meaning as үен-даян (row 210 of the top 500). Words are taken by frequency, in batches of 20–50. Each word gets a continuation class on the model of similar words in the lexc, and its generated paradigm is checked. New entries are marked `! added: social-media`. After every batch: `make`, `make test`, `eval/` (not worse than the baseline), commit.

## 5. Morphology — partly done

Contracted forms (көөр, бээр…), the polite imperative -ңерем, particles after pronouns (ол-ла, бир-ле), hyphenated postpositions (талазы-биле) and other morph_gap words from the annotation. First an explanation of where and how this is implemented in lexc/twol, and a proposal for the change. Acceptable variants are marked `Dir/LR`. Every fix gets regression tests in `test/` and `test/tests.json`.

Generator (author's decision, 2026-12-14): the aorist of көр-, бер- is generated only contracted (көөр, бээр, бээрге), the -ып form of ал-, эккел- only as ап, эккеп. The analyzer still accepts көрер, берер, алып. Technically: the verb lines are split into `Dir/LR` and `Dir/RL` (lexicons V-…-NOAOR, V-…-CONTR). Also аптар, апкаш instead of алыптар, алыпкаш (the analyzer accepts both), and эккелиңер instead of "эккээңер" (an error, removed from the analyzer too). Later кээп, апкан, апты, эккептер were contracted as well (see below).

### morph_gap: "турда", "олурда" (done on 2026-12-14, author's decisions)

**What was wrong** (analyzer 9186f76). "турда" = тур- 'be, stand' + 'when, while' ("бичии турда" 'when [one] was little', "11.00 шак турда" 'at 11 o'clock'). The analyzer gave only `тур<n><loc>` ('in the tour'). Coverage does not show this: the word counts as known, but its analysis is wrong. "олурда" was not known at all (rank 442 in the top 500, labelled morph_gap by the author).

**Frequency in dev** (original text before gluing, including forms with -ла/-даа; "media" = OfficialMedia posts). Analyzer 9186f76; 038f717 gives the same analyses.

| Stem | -да | 1 sg | 2 sg | 3 | 1 pl | 2 pl | Total | Analysis before the fix |
|---|---|---|---|---|---|---|---|---|
| тур | турда 2074 (media 518) | турумда 240 | туруңда 9 | турунда 19 | турувуста 140 | туруңарда 8 | 2490 | only `тур<n>` — **wrong** |
| олур | олурда 165 (media 38) | олурумда 56 | олуруңда 2 | олурунда 1 | олурувуста 21 | — | 245 | **unknown** |
| чор | чорда 361 (media 95) | чорумда 65 | чоруңда 3 | чорунда 3 | чорувуста 35 | чоруңарда 3 | 470 | `чор<v><iv><ger_aor><loc>`, `<vaux>` — the right verb |
| чыдыр | чыдырда 224 (media 29) | чыдырымда 74 | — | чыдырында 1 | чыдырывыста 9 | — | 308 | `чыт<v><iv><ger_aor><loc>` — the right verb, but no `<vaux>` |

Another 8 forms with keyboard substitutions (ӊ for ң, "турында") are not in the table.

- "турда" is preceded by a converb in -п in 1459 cases out of 2074 (70 %), by one in -байн in 68, and by something else (noun, adjective, time, other verb forms) in 547.
- The meaning 'in the tour' was not found in dev: 0 in a random sample of 45 contexts and 0 among the cases with an ordinal number or a word such as "финал", "төнчү" nearby (3 matches, all verbal). The 2074 contexts were not all read.
- Full forms are rare: турарда 8, олурарда 5, чыдарда 7, but чоруурда 66. The analyzer knows them (`<ger_aor><loc>`), like -р + да of other verbs (алырда, кылырда, кирерде).

**Grammar** (Iskhakov & Palmbakh 1961, *Grammatika tuvinskogo iazyka*). By origin the form is a participle in the locative:
- § 421, p. 359: тур, чор, олур are the truncated old future participle: тур < турур, чор < чорур, олур < олурур. § 422, p. 360: чыт- has the form чыдыр, without truncation.
- § 358, item 2, p. 309: the future participle in the locative expresses simultaneity in subordinate clauses (хуваарда 'when they divide').
- Examples with the form itself: "ажып чыдырда" (§ 396, p. 331), "көрүп бар чыдырда" (p. 375).
- No separate description of "турда", "олурда" was found. The conclusion "truncated participle + locative" combines § 421 and § 358. The search was done on an automatically recognised scan, so a mention could have been missed; § 358, 396, 421 were checked against the scan, § 422 and the example on p. 375 only against the recognised text.

**Cause in the lexc** (before the fix). чор- has a second entry `чор:чо%{р%}`, which gives the truncated form, and чыт- has `V-IV` (чыдыр). тур- and олур- had only `V-IV-AR` / `VAUX-AR` (турар, олурар); the truncated form existed only as `тур<vaux><aor>` (`Dir/LR`, FIXME).

**Another gap with the same cause:** "олур мен / сен / бис / силер" (626 in dev): "олур" was analysed only as an imperative, the present tense (§ 421) was missing. "тур мен" had `<vaux><aor>` but no `<v><iv><aor>`.

**Author's decisions and what was done:**
- **Tense.** The simple present of тур-, чор-, олур-, чыт- (§ 421–422, 444) is a tense of its own, not a contraction of -ар. Tag `<pres>`, as in apertium-kaz for жатыр, тұр, отыр, жүр; for both `<v><iv>` and `<vaux>`. The 3rd-person variants туру, чору, олуру (§ 421) are analysed only.
- **-да 'when, while'** is a temporal converb, `<gna_when>` (tag name from apertium-tur); the person is marked by a possessive affix: турумда `<gna_when><px1sg>`.
- **The generator** gives турда, олурда, чорда, чыдырда. The long турарда, олурарда, чыдарда, чоруурда are analysed only.
- **Contracted forms** in the generator: кээп (also as `<vaux>`), апкан, апты, эккептер; the full келип, алыпкан, алыпты, эккээптер are analysed only. The `<perf>` forms of кел- (кээптер) were left alone: there are no data.
- **чор and чыдыр are no longer participles** (no `<gpr_aor>`, `<ger_aor>`): § 422 says that чыдыр has lost its participial qualities; § 425: the participles are formed from чору- (чоруур, чораан), and the participle of чыт- is чыдар.
- **Difference from the authors of apertium-tyv:** in `test/verbs-morph-gold.txt` the reference for "чор" is `чор<v><iv><aor><p3><sg>`, here it is `<pres>`. Grounds: § 421 gives the paradigm of the simple present "мен чор мен … ол чор // ол чору", and § 425 assigns the participle in -ур to the stem чору-. The gold answer was not changed; in `test/verbs-gen-input.txt` the input `<aor>` was replaced with `<pres>`.

**Result** (dev, compared with 9186f76): +22 types / +351 tokens, −9 types / −19 tokens.

**Lost forms, candidates for the relaxed mode** (0 in media posts; accepted by the author): чоруннар 10 (a misspelling of чоруңар; the earlier analysis was false), чорум 2, чорумга 1, чорже 1, чорул 1, чорун 1, чыдырга 1, чыдырларда 1, чыдырымга 1.

**Open questions:**
1. "турда" = `тур<n><loc>` ('in the tour') is kept as a second analysis; a CG rule (`.rlx`) should choose by context — to be done later.
2. Postponed: contracting the other `<perf>` forms of эккел- (эккепти, эккепкен, эккепкеш instead of эккээпти, эккээпкен, эккээпкеш), as for ал-, with the full forms as `Dir/LR`. All have 0 occurrences in the corpus, so this is not urgent.

**Effect on the evaluation.** The author noticed "турда" while annotating the gold standard (test), but the grounds for the fix are independent: the dev frequencies and "олурда" labelled morph_gap in the top 500.

## 6. Relaxed mode — done

Material: `scripts/list_aux_tur.py` → `../apertium-tyv-data/aux_tur_dev.csv` — all "-п тур/түр" and "-байн тур/түр" written separately in dev (879 pairs, 7,164 cases; -п тур 6,804, -байн тур 360), with the frequency of the same pair written with a hyphen, the analyses and contexts. "-п тур" written separately is the present tense (§ 444), "-п-тур" is the past narrative (§ 436); for back rounded stems they differ only in the hyphen.

Plan: a separate twol/regex file for the substitutions о→ө, у→ү, н/нг→ң, ӊ/ҥ→ң, ѳ/ɵ→ө, ұ→ү; a Makefile target and a mode `tyv-morph-relax`. A script: normative analysis / error + correct form(s) + type / unknown. A step that glues particles written without a hyphen and marks the error. The normative analyzer does not change.

Past narrative -ып-тыр (author's decision, 2026-12-11; rule 13 of the guidelines). The norm is a hyphen; the analyzer 038f717 analyses "берип-тир" as берип + -тир (`э<cop><aor><evid>`), and "апарып-тыр" too. **But the strict analyzer 038f717 also accepts the solid "бериптир", "барыптыр", "айтырыптыр"** (`<perf><aor><p3><sg>`: the derivation `%<perf%>:%>%{i%}п%{y%}т V-COMMON` in LEXICON V-DER, lexc line 754, + the ordinary aorist -ыр; not to be confused with lines 623–624, where -ыптар is the future perfective "көрүптер"). In step 6 solid forms go to the relaxed mode (marked hyphen_spacing, corrected with a hyphen), and "-ып тыр" written separately is glued and marked. Solid forms are not added to the strict analyzer (for example "апарыптыр" is not analysed, and stays so). Whether to remove the solid `<perf><aor>` from the strict analyzer is a separate decision of the author.

Generator and the derivation `<perf>` (author's decision, 2026-12-11; the commit after 7f54c4b). The V-DER line is split: the copy marked `! Dir/LR` goes to `V-COMMON` (the analyzer is unchanged, dev coverage is byte-identical), the copy marked `! Dir/RL` goes to `V-COMMON-PERFDER`, which lacks three forms that coincide with normative ones: `<perf><aor>` -ыптыр (norm -ыптар, "көрүптер": in posts of official media -ыптар/-иптер 907, -ыптыр 0), `<perf><ifi>` -ывытты (norm -ыпты, "көрүптү": -ывытты 0 in prose, but 5 in poems in posts — чорувуттум 2, илгивиттим 2, челзивиттим 1; the generator no longer produces them, the analyzer still knows чорувуттум — author's decision), `<perf><gna_perf>` -ыптып (norm -ыпкаш: 515 against 9). The generator lost exactly 52 analyses for көр/бар/чор/чору; the other -ывут- forms are kept, including the living imperative `<perf><imp><p2><sg>` (чорувут, салывыт, беривит — 43 in official media including the comments under posts, 336 in comments; in posts only: чорувут 2, салывыт 2, беривит 1). Open points:
1. The derivation `<perf>` seems to apply to itself: `<perf><perf>…` ("көрүптүпкен", `<perf><perf><ger_perf>`), because V-COMMON leads to V-FINITE-REGULAR_NEGATIVE and V-NONFINITE-REGULAR_NEGATIVE-COMMON, which contain `<perf><aor>`, `<perf><ifi>`, `<perf><ger_perf>`, `<perf><gna_perf>`. From one stem the generator gives about 608 thousand analyses with `<perf>` — overgeneration to be checked (in the analyzer too).
2. The tag of "барыпкаш", `<perf><gna_perf>` (line `%<perf%>%<gna_perf%>:%>%{i%}п%>%{g%}%{A%}ш`, FIXME: check in V-NONFINITE-REGULAR_NEGATIVE-COMMON), is doubtful: the converb -ып is not -гаш, and `<gna_perf>` is also the tag of the plain -ып (`%<gna_perf%>:%>%{i%}п`). The decision on the tag is the author's.

Spellings of the particle "диин" (author's decisions, 2026-12-11): "дийин" is an acceptable variant (`! Dir/LR` in the lexc, the generator gives only "диин"); "диинь" and "дийн" are errors, not variants: they are not added to the strict analyzer, and the relaxed mode corrects them to "диин" (type typo). In posts of official media: "дийин" 8 against 12 "диин" (the variant is confirmed), genuine "дийн" 1 (2 more are artefacts of layout and soft hyphens), "диинь" 1, and that one as a quoted example of an error.

Implementation (2026-12-14). `dev/relax.regex` holds the letter substitutions, each with weight 1; `make relax` builds `tyv.automorf-relax.hfst` (strict analyses with weight 0 + relaxed ones with the tag `<err_orth>`), mode `tyv-morph-relax` = `hfst-proc -w -l 1`: if there is a strict analysis, only that is printed. It is not part of the ordinary `make`. For every word `scripts/relax.py` gives norm / error + correction + type / russian / unknown; it glues particles, turns solid -ып-тыр into the hyphenated form, and takes typos from the closed list `dev/typos.tsv`. "-п тур" written separately is not marked.

Check on the top 500 (the same list that was used for looking at errors, so the estimate is optimistic): of 243 keyboard_error rows with a form given by the author, the first correction is right in 226, the right one is listed in 1, the correction is wrong in 3, and none is proposed in 13 (the form is not in the lexc yet, or the word is taken for Russian). The weak point is short words: "ан" → "аң", "кан" → "каң", "кор" → "көр", "ден" → "дең".

Not done: `<perf><perf>`, the tag of "барыпкаш", the twol error in четтиг-.

## 7. Evaluation on test — done

Results: `notes/results.md` (2026-12-14, lexc fc22025). 151 of the 400 units were annotated. A planned manual check of 300 random corrections was not done; the gold annotation is used instead.

Measured: normative coverage before and after; the share of words the relaxed mode recognises as errors; P/R/F on the gold standard 3a before (038f717) and after; regression (`make test`, `eval/`).
