# Baseline

Measured on 2026-11-03. Repository version: `038f717` (upstream master), branch `social-media-coverage`.

## Environment

- MacBook M2 (arm64), 8 GB, macOS (Darwin 25.5)
- Apertium nightly (`install-nightly.sh`): apertium 3.9.12, lttoolbox 3.8.4, HFST 3.17.3, CG-3 1.7.0.13898, apertium-regtest 0.9.2
- Homebrew: automake, libtool
- `gawk` is not installed yet (see "Problems on the Mac")

## Build

`./autogen.sh && make`: no errors. Time about 3.5 min, peak memory about 1.2 GB.

| File | Size |
|---|---:|
| tyv.automorf.hfst | 617 KB |
| tyv.automorf.bin | 139 KB |
| tyv.autogen.hfst | 1.9 MB |
| tyv.autogen.bin | 424 KB |

## eval/ (morphological analysis, 1060 words)

Command (eval/Makefile refers to a non-existent `src.1500.txt`, so it is run by hand):

```
cd eval
lt-proc -w ../tyv.automorf.bin < src.1023.txt > tst.txt
python3 evaluate-morph.py tst.txt ref.1023.txt
```

| Precision | Recall | F-score |
|---:|---:|---:|
| 95.03 | 97.93 | 96.46 |

This matches the result known before (P 95.0, R 97.9, F 96.5).

### eval after step 3b (commit 6acc4a2) — the new reference point

| Precision | Recall | F-score |
|---:|---:|---:|
| 96.29 | 99.22 | 97.73 |

The rise from 95.03 / 97.93 / 96.46 comes from the removed escaping, not from linguistic changes: the analyses did not change (lt-proc output compared before and after), but 18 words with undeclared tags used to come out as `ада<v><tv>\<perf\><p3><sg>` and did not match the reference. The references `eval/ref.*.txt` were renamed in the same way (ppi → perf+ifi, resu → emph, perf of -ыптар → perf+aor). Later steps are compared with these figures.

### Counts in posts of official media (without comments)

Earlier figures "in official media" included the comments under posts. The figures below are for posts only (`category == OfficialMedia`, `kind == post`, all splits), with soft hyphens (U+00AD) removed. There is the author's count and a control count (tokenizer `tyvcov.tokenize`, regular expressions on word endings); differences of a few units come from tokenization. The notes use the author's figures.

| form | author | control |
|---|---:|---:|
| -п-тыр with a hyphen / solid | 52 / 0 | 52 / 0 (solid "-тыптыр" is тывыл + aorist, not -ып-) |
| -ыптар/-иптер | 907 | 900 |
| -ыпкаш | 515 | 513 |
| -ыптып (without "тыптып") | 9 | 9 |
| -даа / -дээ after front vowels | 4109 / 0 | 4126 / 0 |
| четтиг- / четтии- | 112 / 0 | 112 / 0 |
| ийин | 515 | 513 |
| диин / дийин / дийн / диинь | 12 / 8 / 1 / 1 | 9 / 8 / 1 / 1 |
| -ывытты (poems) | — | 5 |

### Known twol error

The generator gives "четтииптир/четтииптер" for `четтик<v><iv><perf><aor><p3><sg>`, while the gold file (`test/verbs-gen-generator-gold.txt`) and official media have "четтигиптер" (posts of official media, without comments: "четтиг-" 112, "четтии-" 0). The voicing к → г before a vowel does not apply, and к is dropped instead. This is an error in twol, not in the tags. Not fixed yet.

## make test (apertium-regtest)

Total: **1875/2602 (72.06 %) match the gold**. `make test` fails because of two corpora, `verbs` and `twol`. The other 19 corpora: 100 % pass.

| Corpus | Pass | Match the gold |
|---|---:|---:|
| abbreviations | 6/6 | 0/6 |
| abbreviations-gen | 7/7 | 0/7 |
| cases | 282/282 | 192/282 |
| cases-gen | 306/306 | 306/306 |
| chaa | 9/9 | 4/9 |
| chaa-gen | 14/14 | 14/14 |
| clitics | 7/7 | 3/7 |
| clitics-gen | 7/7 | 5/7 |
| clusters | 58/58 | 31/58 |
| clusters-gen | 61/61 | 53/61 |
| mz | 44/44 | 20/44 |
| mz-gen | 48/48 | 41/48 |
| numerals | 89/89 | 39/89 |
| numerals-gen | 89/89 | 70/89 |
| possessives | 522/522 | 272/522 |
| possessives-gen | 522/522 | 488/522 |
| st | 137/137 | 90/137 |
| st-gen | 137/137 | 116/137 |
| **verbs** | **115/128** | 15/115 |
| verbs-gen | 128/128 | 116/128 |
| **twol** | **0/1** | — |

"Pass" = the output matches the saved expected output; "gold" = it matches the reference annotation.

### Why verbs and twol fail: tool versions, not the data

**verbs (13 differences).** All 13 concern the tag `<prc_aor>` of forms in -ар/-ер (эртер, кирер, ажылдаар, каар…). In the expected file (saved in 2021) the tag is escaped, `\<prc_aor\>`, and stands at the end of the list. The current build prints the ordinary tag `<prc_aor>` in a different order. The set of analyses is the same. The tag is declared in Multichar_Symbols in the usual way (`%<prc_aor%>`, lexc line 98), so the new output is more correct. The old expected file recorded the behaviour of an old lttoolbox/HFST version.

The same effect is seen with other tags, see "Open questions".

**Fixed** in a separate commit ("update for new tool versions"): these 13 entries were replaced in `test/verbs-morph-expected.txt`. A comparison script checked that, with the escaping removed, the set of analyses in each entry is the same.

**twol (0/1).** These are pair tests from the `!@` comments in the twol file. The result is the same as in expected: **71/82 pairs pass** (11 failed before as well). Only the output format differs:
1. the new version of `hfst-pair-test` breaks the line after the identifier;
2. `wc -l` on macOS (BSD) pads with spaces: "71/ 82" instead of "71/82" in `test/run-twol-pairtests.sh`.

**Fixed** in the same commit: in `test/run-twol-pairtests.sh` the output of `wc` now goes through `tr -d ' '`. apertium-regtest does not treat the line break as a change, so expected was not changed. The 11 old pair-test failures stay visible: the output has 11 FAILED lines and "71/82 passed".

After the fix `make test` passes completely (see "make test after the fix").

## Problems on the Mac

1. **gawk is not installed.** The script `/usr/local/bin/apertium` calls `gawk` and prints "gawk: command not found". Analyses are printed all the same, but using `apertium -d . tyv-morph` this way is not reliable. Solution: `brew install gawk`. Until then `lt-proc`/`hfst-lookup` are used directly.
2. **automake/libtool** have to be installed separately (`brew install automake libtool`). Homebrew calls libtoolize `glibtoolize`; autogen.sh copes with that.
3. **PKG_CONFIG_PATH / ACLOCAL_PATH** are not written to the profile by the installer and have to be added to `~/.zprofile` by hand.

## Open questions

### Undeclared tags in the lexc (`\<des\>` and others) — solved in step 3b

In the output of `lt-proc` the tag `<des>` (desiderative -ксА, "чоруксаар") is escaped: `чор<v><iv>\<des\><gpr_aor>`. In `hfst-lookup` it looks normal.

Cause: the tag is used in the lexc (line 753, `%<des%>:%>%{i%}кс%{A%} V-COMMON ; ! FIXME: check`) but not declared in `Multichar_Symbols`. hfst-lexc builds an undeclared `%<des%>` as five separate symbols `< d e s >`, and on conversion to the lttoolbox format they are escaped as ordinary text, not as a tag. Most probably `<prc_aor>` used to be the same and was declared later (see commit 771110d "fixing undefined tag"), hence the old expected file in verbs.

A script found 13 such tags (used after the first LEXICON but not declared before it):

| Tag | Lexc lines |
|---|---|
| des | 753 |
| ger_perf | 647 |
| gna_lim | 661 |
| gna_mod | 655 |
| gna_unac | 658 |
| gpr_like | 643 |
| gpr_perf | 698, 713 |
| perf | 623, 624, 647, 660, 754 |
| pol | 332 |
| ppi | 628 |
| resu | 626 |
| unac | 620 |
| unk | 13587 |

It was already visible in the tests: `теп<v><tv><imp><p2><sg>+ам\<pol\>` (possessives), `доос<v><tv>\<unac\><p3><sg>` (verbs).

Why it matters: (1) the analyzer prints "tags" that are not tags, and later modules (CG, a spell checker) do not recognise them; (2) the generator does not accept `<des>` as a tag in its input.

Solution (commit 6acc4a2): the tags were declared in `Multichar_Symbols` with short comments, after the author had confirmed the names and meanings; `resu` and `ppi` were replaced with standard tags.

### Meanings of the tags (step 3b)

The forms are what the original analyzer 038f717 generates and analyses (mostly for the verb көр- 'see'). "Author" = the meaning was confirmed by the project author; "reconstruction" = derived from the affixes in the lexc.

| Tag | Affix in the lexc | Form in 038f717 | Meaning | Source |
|---|---|---|---|---|
| des | -ыкса (derivation) | көрүксеп (`<des><gna_perf>`) | desiderative, 'want to' | reconstruction |
| perf | -ыптар (finite) | көрүптер, барыптар `<perf><p3><sg>` | **future perfective**: көрүптер 'will take a look', барыптар 'will go (and come back)'. The same `perf` inside the solid -ыптыр (`<perf><aor>`, бериптир) is the past narrative, whose normative spelling has a hyphen, "берип-тир" (§ 436, author's decision 2026-12-11); the solid form is a hyphen_spacing error, see plan.md, step 6 | author, 2026-12-11 |
| perf + ger_perf | -ып-кан | көрүпкен `<perf><ger_perf>` | completed action | author, 2026-12-11 |
| ppi | -ыпты / -үптү | көрүптү `<ppi><p3><sg>` | past perfective, 'what did [someone] do?': көрүптү = 'took a look' (a single completed action), as opposed to көрдү = 'saw' (`<ifi>`). False analyses in dev: "Азия диптиң", "айыыл-халапты" are nouns (author, 2026-12-11) | author, 2026-12-10 |
| resu → **emph** | -чык/-жык | көржүк, баржык (мен) `<resu>` | on a **verb** with a personal ending: emphatic, 'but … did' (Russian «же»): "баржык мен" = 'but I did go (there)'. **Author's decision (2026-12-10): rename `resu` → `<emph>`** (already declared in the lexc, "Emphatic", used for the particles моң, ышкажыл). On **nouns** -жык/-жик is a diminutive; that is another affix and has nothing to do with this tag | author, 2026-12-10 |
| unac | -галак | көргелек `<unac><p3><sg>` | 'has not done yet' | reconstruction |
| gna_unac | -галакта | көргелекте `<gna_unac>` | 'while not yet, before' | reconstruction |
| gna_lim | -гыже | "көргиже" is not analysed | 'until, as long as' | reconstruction |
| gna_mod | -гы дег | болгу дег, алгы дег (a form with a space) | likelihood of an action, or an inner wish to do it, said softly and indirectly | author, 2026-12-11 |
| gpr_like | -ганзыг | көргензиг, дээнзиг `<gpr_like>` | wish, in a more dreamy tone | author, 2026-12-11 |
| gpr_perf | -ыпкы дег | кылыпкы дег, шыдапкы дег (a form with a space) | 'such that can / is worth doing' (the author's clarification of 2026-12-11; recorded earlier as 'as if') | author, 2026-12-11 |
| pol | +ам after the imperative | көрем `<imp><p2><sg>+ам<pol>` | **soft imperative**: "ажылдап көрем" = 'come on, do some work', not an order. It was attached only to the 2nd person singular ("көрүңерем" was not analysed; added in step 5) and gives many false analyses (эртем, Тывам, адам, кожам) | author, 2026-12-11 |
| unk | `<np><unk>` | — | proper noun of unknown type (technical) | reconstruction |

Comparison with the standard Apertium tags (wiki "List of symbols", rev. 2025-02-21; "Turkic lexicon", rev. 2018-06-14):
- in the general Apertium list with the same meaning: `perf` (Perfective), `pol` (Polite), `ger_perf` (Perfect gerund), `gpr_perf` (Perfect verbal adjective);
- neither in the general list nor in the Turkic recommendations: emphatic, desiderative, 'not yet', 'while not yet', 'as if', diminutive, proper noun of unknown type. There are no standard tags for them, so they stay as tyv tags, declared in Multichar_Symbols with a comment;
- the tyv lexc itself already declares `<emph>` ("Emphatic"), used for the particles моң, ышкажыл.

## make test after the fix

`make test`: **All tests pass**, exit 0. All 21 corpora: 100 % pass (verbs 128/128, twol 1/1). The match with the gold did not change: 1875/2602 (72.06 %). This is the reference point for steps 4–6: pass must stay at 100 %, and the match with the gold must not fall.
