# Annotation guidelines

Translated from Russian; the annotators worked with the Russian version (commit 97ed19d).

There are two annotation tasks:
- **Part 1.** Uncovered words: `annotation_top500.csv` and `annotation_iaa100.csv` (step 3).
- **Part 2.** Gold standard of analyses: `gold_test400.csv` (step 3a).

All files are kept outside git, in `../apertium-tyv-data/`. They contain contexts from people's messages and are not for publication.

**Main principle of the project.** Misspellings never enter the normative analyzer. The normative (strict) analyzer must not analyse an error; errors are recognised by a separate relaxed mode.

---

# Part 1. Uncovered words

The 500 most frequent words of dev that the strict analyzer (build 038f717) does not analyse. A word counts as analysed if it is analysed as a whole or as a word + hyphenated clitics (кижи + -даа), as lt-proc does.

One row is one word, ignoring case. If the tokenizer glued the word from "X дыр/ла/даа" or "X- Y", it has a row of its own, and the original spelling is shown in `written_as`.

## What to fill in

| column | what to write |
|---|---|
| `category` | what is the matter with the **spelling**: one category from the list below |
| `normative_form` | the normative spelling, if it differs from `word`. If there are several normative variants, separate them with `\|` |
| `norm_status` | does the analyzer know the **normative form**: known / lexicon_gap / morph_gap. `known` is set automatically (see below); only lexicon_gap or morph_gap is written by hand |
| `comment` | everything else: a second error, a doubt, "colloquial", "Dir/LR variant?" |

The columns `hint` and `suggested_form` are the script's hints. They can be wrong; the annotator always decides. `iaa_sample` marks the 100 rows for the second annotator.

The two columns are independent: `category` says what the writer did, `norm_status` says what has to be done with the analyzer. For example, "чуве": category = keyboard_error, normative_form = чүве, norm_status = known (the analyzer knows "чүве"). "корунерем": keyboard_error, көрүңерем, morph_gap (the analyzer does not know the polite imperative -ңерем).

### category — the spelling

| value | when | normative_form | examples from the file |
|---|---|---|---|
| `correct` | the spelling is normative | empty | Экии, телеграм-канал, көөр |
| `keyboard_error` | о/у/н/нг for ө/ү/ң, or ӊ/ҥ/ѳ/ɵ/ұ | the corrected word | чуве → чүве, мээн → мээң, коруп → көрүп |
| `hyphen_spacing` | a particle (дыр/дир/дур/дүр/тыр/тир, ла/ле, даа/таа) or a second part is written separately or as "hyphen + space", while the norm is a hyphen | the hyphenated word | чуу-даа (written "чуу даа"; also keyboard_error → чүү-даа), a separate ла or Ле |
| `typo` | a missing, extra, transposed or wrong letter that is not a matter of о/у/н | the corrected word | чуртап (→ чурттап?), Чапанчыын (→ чаптанчыын?)|
| `abbr_sms` | an official abbreviation or a chat abbreviation; single letters | the full form, if clear | ТР-ниң, ТШО, др (дыр?)  |
| `layout_hyphen` | the word was broken by a line break and the gluing failed | the whole word | none in the top 500; in the corpus: тракторис-теп, чуг-ле |
| `russian` | a Russian word without Tuvan affixes | empty | спасибо, вообще, заявление |
| `proper_name` | first name, surname, place name, title | the right spelling, if different | Барыын-Хемчик, Мөңгүн-Тайга, Чаяна |

**Several errors in one word.** Join the categories with `+` in a fixed order: `hyphen_spacing`, `keyboard_error`, `typo`, `abbr_sms`. The first label is the main one. Example: "чуу даа" → чүү-даа: `hyphen_spacing+keyboard_error`. `normative_form` holds the fully corrected word. Only these four categories are combined with `+`; `correct`, `russian`, `proper_name` and `layout_hyphen` stand alone. A misspelled proper name is `proper_name`, with the right spelling in `normative_form`. `scripts/iaa.py` checks the order and prints the rows that break it.

**What the tokenizer does not glue** (after the grammar of Iskhakov & Palmbakh 1961): `тур/түр` ("-п тур" written separately is the present tense with an auxiliary verb, § 444; "-п-тур" with a hyphen is the past narrative, § 436: ambiguous, handled in the relaxed mode; list: `scripts/list_aux_tur.py`); `дээ/тээ` (not a variant of -даа, § 502; probably a lengthened particle де, § 499); `та` (§ 500, written separately), `бе`, `де`, `аан`, `ийин`, `ыйнаан`, `боор`, `деп`; `на/не` (usually Russian words). Such words stay as separate rows, and the annotator sets the category.

The script does not suggest "аңаа" for "анаа": the latter is a word of its own.

### norm_status — status of the normative form

| value | when |
|---|---|
| `known` | the analyzer knows the normative form. **Do not write it by hand**: `scripts/fill_norm_status.py` sets it |
| `lexicon_gap` | the stem is not in the lexicon: the word has to be added to the lexc (step 4). This includes established loanwords and proper names that are missing |
| `morph_gap` | the stem is there, but this form is not generated: a contracted form, a missing affix, a missing clitic (step 5). If the form is an acceptable variant that should not be generated, add "Dir/LR variant" to the comment |

For `russian`, norm_status is not filled in.

How the automatic filling works: the script takes `normative_form` (or `word`, if it is empty; if there are several variants separated by `|`, all of them must be known) and runs it through the **original** analyzer 038f717. If the form is known, it sets `known`. It does not overwrite the annotator's values but prints a list of contradictions, for example "annotated morph_gap, but the analyzer knows it". The previous version of the file is kept as `.bak`.

```
.venv/bin/python scripts/fill_norm_status.py ../apertium-tyv-data/annotation_top500.csv
```

Order of work: fill in `category` and `normative_form` → run the script → for rows where norm_status is still empty choose lexicon_gap or morph_gap.

## Difficult cases

1. **Several possible corrections** (ангы → аңгы | аңы). Choose by the context of the example. If the example does not decide, give both variants separated by `|` and write "ambiguous" in the comment.
2. **A space after a hyphen typed by the writer** ("ажы- тол", "эш- оорунун"). The tokenizer glued this into "ажы-тол". The category is `hyphen_spacing` (plus other errors with `+`). `layout_hyphen` is only for real breaks inside a word (usually in posts of "Шын").
3. **A particle after a punctuation mark or at the beginning of a sentence** ("кижи, ла"; "Ле…"). There is nothing to glue it to, so the row with the separate particle remains. The category is `hyphen_spacing` if the norm requires a hyphen; normative_form is `-ла`.
4. **A Russian word with a Tuvan affix** ("выборга", "контрактка"). An established loanword is `correct` + lexicon_gap. A one-off code switch is `russian`, with "Tuvan affix" in the comment. [where the border lies was left to be decided]
5. **Colloquial and contracted forms** (коор, шей, кандаай, таанда). If the form is normative or acceptable: `correct` + morph_gap ("Dir/LR variant" in the comment if it should not be generated). If it is not normative: `typo` with the normative form. [decided word by word]
6. **Paired words and reduplication with a hyphen** (аңгы-аңгы, ажы-төлдүг, эрес-кежээ). The spelling is `correct`. If both parts are in the lexicon and the combination follows a productive pattern: morph_gap; if it is a lexicalised combination: lexicon_gap.
7. **A capitalised word that is not a name** (Ада-чурт, Республиканын). The category depends on the word, not on the case: Ада-чурт is `correct`, Республиканын is `keyboard_error`.
8. **Interjections and onomatopoeia** (Ии, Иии, ахаха). A normative interjection is `correct` + lexicon_gap.
9. **The context is ambiguous** (one spelling, different words). Annotate the most frequent use; write "ambiguous" and the other readings in the comment.
10. **If you cannot decide**, leave `category` empty and describe the doubt in the comment.
11. **Abbreviations and single letters** (author's decision, 2026-12-10). It depends on which word is abbreviated:
    - a **Tuvan** word: `abbr_sms`: ш = шак, ч = чыл, ТР = Тыва Республика, др = дыр; the full form goes to `normative_form` if it is unambiguous;
    - a **Russian** word: `russian`: г. (год 'year', город 'city'), с., р. (рубль 'rouble'), кв. (квартира 'flat'), м (метр 'metre'), т.д.; norm_status is not filled in;
    - if it is **unclear** what is abbreviated, or one spelling abbreviates different words: `abbr_sms` and "unclear" in the comment (with the known readings).
    If a row covers different uses, annotate the most frequent one (rule 9) and list the others in the comment.
    **Excluded from the measurement** (author's decision, 2026-12-10): Russian single letters and abbreviations — и, в, я, у, о, к, с, р, т, г, кв, д, м, п, н, б (`EXCLUDED_TOKENS` in `scripts/tyvcov.py`). Their rows in the top 500 are annotated `russian` with the comment «исключено из замера» ('excluded from the measurement'). Tuvan abbreviations (ш, ч, х, др, тр) and the unclear "ы" stay: `abbr_sms` + `lexicon_gap`.
12. **Decorative fonts** (author's decision, 2026-12-10). Texts typed in stylised characters (the chain messages "VK ЛУПА", "2022 чыл… ПАР": ⲧάⲗάkы, 𝖆, ᗩ) are excluded from the measurement as a whole (`is_decorative` in `scripts/tyvcov.py`: at least 15 such letters inside Cyrillic words and at least 5 % of the letters). Substitutes for ө/ү/ң (γ, θ, ɵ, ꝋ, ӊ, ұ) do not count as decoration: they are keyboard errors for the relaxed mode.

13. **Past narrative in -ып-тыр** (author's decision, 2026-12-11). According to the grammar of Iskhakov & Palmbakh (§ 436) it is written with a hyphen: берип-тир, барып-тыр, көрүп-түр, албайн-дыр. In the posts of official media in the corpus (without comments) there are 52 cases with a hyphen and 0 solid ones. Therefore:
    - solid (бериптир, апарыптыр, чоруптур) and separate (апарып тыр, берип - тир) → `hyphen_spacing`, `normative_form` with a hyphen;
    - if the variant of the particle breaks vowel harmony (бериптыр → берип-тир) → `hyphen_spacing+typo`, comment "harmony".
    - Not to be confused with a separate "-п тур" (present tense, § 444), which is normative and is not annotated as an error.

## Inter-annotator agreement (IAA)

- 100 random rows of the top 500 are marked in the column `iaa_sample` (I001…I100).
- The second annotator receives `annotation_iaa100.csv`: iaa_id, word, written_as, other_spellings, example and empty category, normative_form, norm_status, comment. There are no hints, frequencies or answers of the first annotator; the order of the rows is random.
- Both annotate by these guidelines and do not discuss particular words until they have finished. `fill_norm_status.py` can be run on the second annotator's file too.
- `scripts/iaa.py` computes the share of matches and Cohen's kappa
  - for the **main** label of `category` (the first one, before `+`);
  - **binary for each category**: is it among the labels of the row (for `hyphen_spacing+keyboard_error` the answer is "yes" both for hyphen_spacing and for keyboard_error);
  - for `norm_status`;
  - for rows where both chose keyboard_error or typo: the match of `normative_form`.
- Rows where one annotator left `category` empty do not enter kappa (their number is printed). Disagreements are discussed, and the guidelines are corrected if necessary.

```
.venv/bin/python scripts/iaa.py ../apertium-tyv-data/annotation_top500.csv ../apertium-tyv-data/annotation_iaa100.csv
```

---

# Part 2. Gold standard of analyses (step 3a)

400 random units from **test**. A unit is what lt-proc takes as a word in the writer's original text (before gluing): "кижи-даа" is two units (`кижи` and `-даа`), and a separately written "даа" is one. The sample is proportional to the number of units in category × kind: media posts 153, community posts 130, community comments 110, media comments 7.

In practice the units were annotated on a local HTML page (`scripts/gold_page.py`), which describes every analysis in plain words, so that no tags have to be typed. The first 151 units (the order is random) were annotated.

## Columns

| column | what it is |
|---|---|
| `surface` | the unit as written (marked with `[brackets]` in the context) |
| `analyses_038f717` | all analyses of the original analyzer separated by `/`; `*word` means that the analyzer does not know it |
| `intended_form` | **fill in:** what the writer meant (the normative spelling of this unit). Leave it empty if the spelling is correct |
| `intended_analyses_038f717` | filled in by `gold.py fill`: the analyses of intended_form by the original analyzer, candidates for gold_analyses |
| `gold_analyses` | **fill in:** the analyses that are right in this context, separated by `/` |
| `comment` | doubts, remarks |

## How to choose gold_analyses

- Write **all** analyses that are right in this context, separated by `/`. If the context does not resolve an ambiguity (for example `<nom>` and `<nom>+э<cop>…`), keep both.
- You can copy from `analyses_038f717` (or from `intended_analyses_038f717`) and delete what is wrong. If the right analysis is not among those offered, write it yourself in the same tag format (`lemma<tag><tag>`).
- If the unit has no Tuvan analysis (a Russian word, Latin script, nonsense), write `*`.
- The tags `\<des\>` and `<des>` are treated as the same; the backslash can be left out.

## Misspelled tokens

`gold_analyses` **always describes what the writer meant**: the analyses of intended_form. The script derives two references from it.

| | written correctly (intended_form empty) | misspelled (intended_form filled in) |
|---|---|---|
| reference for the **strict** analyzer | gold_analyses | "unknown" (`*surface`), whatever gold_analyses says |
| reference for the **relaxed** analyzer | gold_analyses | gold_analyses, i.e. the analyses of intended_form |

Examples:
- **чуве** in "амыр чуве диин": intended_form = `чүве`; gold_analyses = the analyses of "чүве" in this context (chosen from intended_analyses_038f717). The strict analyzer is right if it printed `*чуве`.
- **ле** in "Чер ле олбес": the particle is written separately. intended_form = `-ле`; gold_analyses = `ла<mod>`. The strict analyzer is right if it printed `*ле`.
- **даа** in "кижи даа": intended_form = `-даа`; gold_analyses = `даа<mod>`. The original analyzer takes a separate "даа" for a noun (`даа<n><nom>`…), and in the strict mode these analyses are **wrong**: the error coincides with a real word.
- **Дуват** (a surname that is not in the lexicon): written correctly, intended_form empty; gold_analyses = the analysis it should have, for example `Дуват<np><cog><mf><nom>`. This lowers the recall of the strict analyzer, as it should.

If the error concerns not only the spelling but also the word boundary (for example two words written as one), describe it in the comment and write gold_analyses for what lt-proc took as the unit. (One such case occurred, "киребээр" for "кире бээр": two words cannot be given as one analysis, so its gold_analyses is `*`.)

## How it is computed

```
.venv/bin/python scripts/gold.py fill ../apertium-tyv-data/gold_test400.csv --bin ../apertium-tyv-038f717/tyv.automorf.bin
.venv/bin/python scripts/gold.py eval ../apertium-tyv-data/gold_test400.csv --bin ../apertium-tyv-038f717/tyv.automorf.bin --mode strict
```

`eval` writes files in the format of eval/ (`^word/analysis/analysis$`) and calls `eval/evaluate-morph.py` **itself**, so P/R/F is computed in the same way as the original P 95.03 / R 97.93 / F 96.46. Its rules:
- an analysis in the output that is in the reference is correct; one that is not is incorrect; an output `*word` counts as neither;
- an analysis of the reference that is not in the output is missing;
- P = correct / (correct + incorrect), R = correct / (correct + missing);
- reference `*word` with output `*word` counts as a correct answer.

The figures are printed for all units and separately for correctly written and misspelled ones. The baseline P/R/F is computed on the build 038f717 (`../apertium-tyv-038f717/`, a separate git worktree); in step 7 the same file is evaluated with the final analyzer, and the relaxed mode with `--mode relaxed --relax`.
