# Baseline coverage on the VK data — frozen

Analyzer: build 038f717 (when this was measured, only tests had changed on the branch; `tyv.automorf.bin` is byte-identical to the build of 038f717 in `../apertium-tyv-038f717/`). The data are kept outside the repository, in `../apertium-tyv-data/` (not committed).

**Frozen on 2026-12-10** (third freeze: texts in decorative fonts and Russian single letters are excluded, see "History of the freezes"). `corpus.jsonl` and `prepare_stats.json` are read-only; `prepare_corpus.py` refuses to overwrite the corpus without `--force`. Checksum:

```
sha256(corpus.jsonl) = a1d6bcd65369a8fdba59d76a1d31265751b018c3087005177a0ca48dbe5276a5
```

All later measurements (steps 4–7) use this corpus: only the analyzer changes.

## Summary

| | dev | test |
|---|---:|---:|
| **all** | **79.5** | **79.1** |
| community comments | 70.6 | 70.5 |
| community posts | 73.8 | 74.0 |
| comments in official media | 74.5 | 74.2 |
| posts of official media | 90.4 | 90.0 |

An earlier measurement (before the project, with a different method): all 79.3, community comments 69.8, posts of official media 90.0. Before the third freeze (with texts in decorative fonts and Russian single letters): dev 79.2, test 78.8.

## How to reproduce

```
python3 -m venv .venv && .venv/bin/pip install pymorphy3
echo /usr/local/lib/python3.14/site-packages > .venv/lib/python3.14/site-packages/usr_local.pth   # hfst module from Apertium nightly
RAW=/path/to/tuvan-vk-corpus/raw
.venv/bin/python scripts/prepare_corpus.py --csv $RAW/official_media_posts.csv \
    --csv $RAW/community_media_posts.csv --analyzer tyv.automorf.hfst --out ../apertium-tyv-data   # the corpus is frozen: only with --force
.venv/bin/python scripts/coverage.py --data ../apertium-tyv-data/corpus.jsonl --split dev \
    --analyzer tyv.automorf.hfst --out report.md --unknown-out unknown.tsv
```

`coverage.py` takes any build of the analyzer (`--analyzer`) and the filters `--category`, `--kind`. The `test` split is locked: the script refuses to count it without `--allow-test`.

## Data preparation

- Source: `tuvan-vk-corpus/raw/` (the copies in `tuvan-lang-in-vk-posts/dataset/raw/` are byte-identical).
- The column `type` separates posts and comments. Deduplication by (group, post_id) and (group, comment_id): 3 posts and 11 comments removed.
- Cleaning: `[id…|Name]`, `@id… (Name)`, `*id…`, @-mentions, links and hashtags are removed; for `[club…|Title]` the name of the community is kept. Invisible characters are removed: the soft hyphen U+00AD (in posts of "Шын" it stands inside words: "орду­зун­га"), zero-width characters, BOM, the stress mark U+0301. A soft hyphen before a space counts as a space: it often simply follows a word ("сураглыг­ архитектор").
- **Gluing with a mark** (`tyvcov.fix_hyphen_spacing`), always:
  - "X- Y" (the hyphen is attached to a word, then a space and a word in lower case): if a dictionary (the Tuvan analyzer or pymorphy) knows XY → XY marked `layout_hyphen` ("команда- зы" → командазы); otherwise X-Y marked `hyphen_spacing` ("ажы- тол" → ажы-тол, "шагда- ла" → шагда-ла);
  - "X particle", where the particle is one of `дыр дир дур дүр тыр тир ла ле даа таа`, → X-particle marked `hyphen_spacing` ("кижи дыр" → кижи-дыр). Not glued (author's decision after the grammar of Iskhakov & Palmbakh 1961; `NOT_GLUED` in `scripts/tyvcov.py`): тур/түр (§ 444 / § 436, ambiguous), дээ/тээ (not a variant of -даа, § 502), та (§ 500), бе, де, аан, ийин, ыйнаан, боор, деп; на/не as a variant of -ла/-ле (usually Russian words). Chains are glued as a whole ("кижи ла дыр" → кижи-ла-дыр).
  - The marks (glued word, original spelling, type) are stored in `corpus.jsonl` in the field `marks`.
  - Glued: "даа" 14,730, "дыр" 9,482, "ла" 5,586, "дир" 4,820, "ле" 3,313, "дур" 1,259, "таа" 570, "тыр" 518, "тир" 371, "дүр" 18; "X- Y" → X-Y 4,867; "X- Y" → XY 585.
- **Initials** (one capital letter with a full stop: "А.Б. Фамилия") are skipped by the tokenizer: 7,706 cases.
- Texts without a single Cyrillic token are dropped: 8,572 posts, 71,031 comments.
- 54,125 posts and 149,850 comments remain.

### Language identification

A token is
- **Russian**: pymorphy3 `word_is_known`, only for words of 4 or more letters or from a list of function words (`RU_FUNCTION_WORDS` in `scripts/tyvcov.py`), provided the Tuvan analyzer does **not** know the word;
- **evidence for Tuvan**: the Tuvan analyzer knows the word and pymorphy does not; or it contains ө/ү/ң (including ӊ/ҥ/ѳ/ɵ/ұ); or it can be restored by the substitution о/у/н/нг→ө/ү/ң;
- a word known to both (кижи, мен, школа, база) is **ambiguous** and counts for neither side (pymorphy knows "кижи").

A text is Tuvan if it has more Tuvan evidence than Russian words, or if it has no Russian words at all. About 8 thousand short texts became Tuvan only by the second rule (Экии, but also "лол", "Жиза"); in a tie the text goes to Russian ("Чараш тыр. Молодцы."). The effect on coverage is small.

The language was determined **once, with the baseline analyzer**, and stored in `corpus.jsonl`.

### Split

Tuvan texts only. 80/20, stratified by category, **by thread** (a post together with its comments), stable: the threads of each category are ordered by `sha1(seed:group:post_id)`, and the first 20 % go to test.

| category | kind | dev | test | Russian (not measured) |
|---|---|---:|---:|---:|
| CommunityMedia | comment | 63,599 | 16,012 | 63,752 |
| CommunityMedia | post | 12,433 | 3,139 | 26,415 |
| OfficialMedia | comment | 3,788 | 991 | 1,708 |
| OfficialMedia | post | 5,708 | 1,416 | 5,014 |

## Method of measurement

- Tokens: Cyrillic (with ө ү ң ӊ ҥ ѳ ɵ ұ) with internal hyphens; a number with a hyphenated affix (18-те, 1-ги) is one token; tokens with Latin letters inside are kept whole (category mixed); purely Latin tokens and initials are dropped.
- Case is handled as in lt-proc: "Слово" is also looked up as "слово", "СЛОВО" as "слово" and "Слово".
- **cov**: the share of tokens that the analyzer analyses **as a whole or as a word + hyphenated clitics**. The clitics -даа/-таа, -ла/-ле/-на/-не, -дыр/-дир/-тыр/-тир/-дур/-дүр, -биле are separate lexc entries beginning with a hyphen; lt-proc splits "кижи-даа" into ^кижи$ and ^-даа/даа<mod>$. The script tries the cuts at hyphens: the first part without a hyphen, the others with one, and all must be analysed.
- **cov without Russian**: the same without Russian words.
- **cov by parts**: all parts of a hyphenated word are known **without** the hyphen (Мөңгүн + Тайга). For comparison only.
- **glued**: the share of tokens marked hyphen_spacing. These are spelling errors even if the glued word is covered: 72 % of them are covered, so coverage does not show them.
- Categories of uncovered tokens (in % of all tokens of the slice): mixed → alt (ӊ/ҥ/ѳ/ɵ/ұ) → abbr (РФ-тиң) → о/у → н/нг* (an upper bound) → other. The restoration of о/у/н also works by parts: "чуу-даа" → чүү-даа, "кижинин-даа" → кижиниң-даа.

## How the baseline measurement changed (dev, always analyzer 038f717)

| variant | all | community comments | media posts |
|---|---:|---:|---:|
| A. particles not glued, whole words | 77.1 | 68.6 | 87.8 |
| B. not glued, clitics analysed | 78.8 | 69.4 | 90.4 |
| **C. glued + clitics analysed (frozen)** | **79.2** | **70.2** | **90.4** |

Analysing clitics gives +1.7 pp: the correctly written ол-ла, бир-ле, талазы-биле, эң-не had wrongly counted as uncovered. Gluing the particles gives another +0.4: "кижи дыр" was 1 covered token of 2 and became 1 of 1 (but with an error mark).

Coverage of glued tokens by type (dev): "X даа" 70.7 %, "X дыр" 80.2 %, "X ла" 80.5 %, "X дир" 67.0 %, "X ле" 72.0 %, "X- Y" 41.5 %. "дээ" is no longer glued (34 cases before, coverage 0 %).

Early versions (before 2026-11-27): 85.8 → 87.2 (soft hyphens) → 87.4 (number + affix) → 87.8 (gluing of "X- Y", initials, stable split) on media posts; then B and C.

## Results: dev (C)

| slice | texts | tokens | cov % | cov without Russian % | cov by parts % | glued % | mixed % | alt % | abbr % | о/у % | н/нг* % | other % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **all** | 85,459 | 3,409,507 | **79.5** | 81.8 | 80.7 | 1.0 | 0.1 | 0.3 | 0.2 | 3.5 | 2.7 | 13.8 |
| CommunityMedia comment | 63,555 | 920,641 | **70.6** | 73.7 | 71.1 | 2.5 | 0.0 | 0.0 | 0.0 | 6.5 | 4.3 | 18.5 |
| CommunityMedia post | 12,432 | 1,088,966 | 73.8 | 76.9 | 74.8 | 0.9 | 0.1 | 0.6 | 0.0 | 5.0 | 4.4 | 16.1 |
| OfficialMedia comment | 3,766 | 61,676 | 74.5 | 76.3 | 75.4 | 2.4 | 0.0 | 0.0 | 0.0 | 6.5 | 4.0 | 14.9 |
| OfficialMedia post | 5,706 | 1,338,224 | **90.4** | 91.4 | 92.3 | 0.0 | 0.0 | 0.3 | 0.3 | 0.1 | 0.1 | 8.8 |

Slices by group and year: `../apertium-tyv-data/coverage_dev_baseline.md`.

## Results: test (C; not to be opened before step 7)

Recomputed with the same analyzer whenever the text preparation changed, the last time at the freeze. After that the test split was opened only for the gold standard (step 3a) and in step 7.

| slice | texts | tokens | cov % | cov without Russian % | cov by parts % | glued % | mixed % | alt % | abbr % | о/у % | н/нг* % | other % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **all** | 21,543 | 834,350 | **79.1** | 81.4 | 80.3 | 1.0 | 0.0 | 0.4 | 0.2 | 3.6 | 2.7 | 14.0 |
| CommunityMedia comment | 15,999 | 229,875 | **70.5** | 73.5 | 70.9 | 2.5 | 0.0 | 0.0 | 0.0 | 6.6 | 4.3 | 18.5 |
| CommunityMedia post | 3,140 | 272,231 | 74.0 | 77.0 | 75.0 | 0.9 | 0.1 | 0.7 | 0.0 | 5.0 | 4.3 | 15.9 |
| OfficialMedia comment | 986 | 14,544 | 74.2 | 76.0 | 75.1 | 2.7 | 0.0 | 0.0 | 0.0 | 6.9 | 4.0 | 14.8 |
| OfficialMedia post | 1,418 | 317,700 | **90.0** | 90.9 | 91.9 | 0.0 | 0.0 | 0.6 | 0.4 | 0.1 | 0.1 | 8.9 |

## Step 3: list for manual annotation

```
.venv/bin/python scripts/make_annotation_list.py --data ../apertium-tyv-data/corpus.jsonl \
    --top 500 --iaa 100 --out ../apertium-tyv-data/annotation_top500.csv \
    --iaa-out ../apertium-tyv-data/annotation_iaa100.csv
```

- The top 500 uncovered words of dev, ignoring case; glued words have rows of their own with the original spelling in `written_as`.
- Two columns are annotated: `category` (correct, keyboard_error, hyphen_spacing, typo, abbr_sms, layout_hyphen, russian, proper_name) and `norm_status` (known / lexicon_gap / morph_gap; known is set automatically by `scripts/fill_norm_status.py` with the analyzer 038f717). Rules: `notes/annotation_guidelines.md`.
- Hints in the top 500: keyboard_error? 230, correct? 151, russian? 57, abbr_sms? 22, proper_name? 22, hyphen_spacing? 5 (separate ла/ле), hyphen_spacing?+keyboard_error? 4 (чуу даа, чуве дир, чуну даа, анаа ла), keyboard_error?|russian? 5, proper_name?+keyboard_error? 4.
- 100 rows for the second annotator: `iaa_sample` and `annotation_iaa100.csv` (without hints and frequencies).
- The context is taken from media posts where possible; mentions, links and hashtags are removed, long numbers → `<num>`, e-mail → `<email>`. Names of people in the text remain. The files are not for publication.

### Zipf's law (dev, C)

The gain in coverage, in pp, if all words of the top N become covered. "Lexicon" = rows with the hints correct?, proper_name?, abbr_sms?, typo?: an upper bound of what the lexicon and morphology can give.

| N | all texts: all words | community comments: all words | media posts: all words | all texts: lexicon | community comments: lexicon | media posts: lexicon |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 1.2 | 2.3 | 0.0 | 0.3 | 0.4 | 0.0 |
| 50 | 2.8 | 4.9 | 0.3 | 0.8 | 1.3 | 0.2 |
| 100 | 3.7 | 6.4 | 0.5 | 1.1 | 1.7 | 0.4 |
| 500 | 6.7 | 10.8 | 1.4 | 2.3 | 3.3 | 1.3 |
| 1000 | 8.2 | 13.0 | 2.0 | 3.1 | 4.3 | 1.8 |
| 5000 | 12.1 | 18.3 | 4.0 | 5.5 | 7.0 | 3.6 |

dev has 149,111 different uncovered words (before the third freeze; the top 500 was not rebuilt after it). ("Lexicon" rose by 0.1–0.2 pp: "анаа" now has the hint correct? instead of keyboard_error?.)

## Step 3a: gold standard

`scripts/gold.py sample` → `../apertium-tyv-data/gold_test400.csv`: 400 lt-proc units from the original (unglued) test text, proportional to category × kind (media posts 154, community posts 130, community comments 109, media comments 7; test has 867,241 units without the excluded letters and the texts in decorative fonts). The analyses are those of lt-proc with the build 038f717. The original analyzer does not know 73 of the 400 units; on average there are 2.8 analyses per unit. The sample was rebuilt at the third freeze (before the annotation). Rules of annotation and of computing P/R/F: `notes/annotation_guidelines.md`, part 2.

## History of the freezes

1. First freeze on 2026-11-27, sha256 `6c7cef70…`. Copy: `../apertium-tyv-data/superseded/2026-11-27_before_dee_not_glued/`.
2. Author's decisions (after the grammar of Iskhakov & Palmbakh 1961), before the annotation began:
   - дээ/тээ are no longer glued (there were 34 + 2 cases); та, бе, де, аан, ийин, ыйнаан, боор, на/не and тур/түр had not been glued before either (checked);
   - "аңаа" is not suggested for "анаа" (`NOT_KEYBOARD` in `scripts/tyvcov.py`): it is a word of its own. Coverage does not change, the category of uncovered words does: н/нг* 2.8 → 2.6 % on dev;
   - soft hyphens U+00AD were already removed in `clean()` before tokenization. A soft hyphen before a space (2,930 cases in the raw data) stands between whole words and gives the right word boundary after removal; nothing has to be changed.
3. Recount: 36 texts changed. One comment became Russian, its thread left the Tuvan part, and the 20 % border moved by one thread: 11 texts of one thread went from test to dev. Coverage: dev 79.2, test 78.8, unchanged.
4. Second freeze on 2026-11-27, sha256 `57860859…`. The annotation lists were rebuilt (the same 500 words, 484 of the 500 rows with the same iaa labels in the same places), and gold_test400 too.
5. Third freeze on 2026-12-10, sha256 `a1d6bcd6…` (author's decisions after the annotation of the top 500, rules 11–12 of the guidelines). Copy of the previous state: `../apertium-tyv-data/superseded/2026-12-10_before_decorative_exclusion/`.
   - **Decorative fonts**: texts with at least 15 stylised letters inside Cyrillic words (Coptic ⲧ, Greek ά, mathematical 𝖆 etc.; substitutes for ө/ү/ң do not count) that make up at least 5 % of the letters get `lang = decorative` and enter neither dev/test nor the gold standard. These are 85 texts (84 comments, 1 post): the chain messages "VK ЛУПА" and "2022 чыл… ПАР". The threshold was checked by hand: below it there are ordinary texts with "ë", stress marks, Tibetan quotations; one post with a stylised title ("АΒА ДЭЭРΓΕ") stays because of the condition on the share.
   - **Russian single letters** и, в, я, у, о, к, с, р, т, г, кв, д, м, п, н, б (`EXCLUDED_TOKENS`) do not count as tokens of the measurement; the language of a text is determined from all tokens, as before. The Tuvan abbreviations ш, ч, х, др, тр stay.
   - Result: dev 79.2 → **79.5** (tokens 3,423,172 → 3,409,507), test 78.8 → **79.1**. The largest change is in the comments of official media (72.9 → 74.5 on dev), where the spam had gone. Because of the dropped texts the 20 % border moved: 15 texts went from dev to test. gold_test400 was rebuilt before the annotation (3 units of 400 coincide; 73 unknown to the original analyzer, 2.8 analyses on average). The top 500 was not rebuilt: in the annotated file the rows of the excluded letters are marked «исключено из замера» ('excluded from the measurement').
