# Results (step 7)

Final evaluation, 2026-12-14. Before: upstream `038f717`. After: `fc22025`. The lexc was frozen before the test split was evaluated. VK texts in Tuvan; the test split is 20 % of the texts.

## Summary

| Measure (test split) | Before | After |
|---|---:|---:|
| Coverage, all texts, % | 79.1 | 80.2 |
| Coverage, posts of official media, % | 90.0 | 90.9 |
| Tokens recognised as misspelled by the relaxed mode, % | – | 7.4 |
| Tokens with no analysis, no correction and not Russian, % | – | 10.3 |
| Gold standard: units with the right analysis in the output, % | 86.8 | 89.4 |
| Gold standard: P / R / F, % | 32.2 / 86.5 / 46.9 | 32.0 / 89.0 / 47.1 |
| Upstream `eval/`: P / R / F, % | 95.03 / 97.93 / 96.46 | 96.29 / 99.22 / 97.73 |

## Coverage by source (test, 834,350 tokens)

| Slice | Tokens | Before, % | After, % | Normative, % | Recognised errors, % | Russian, % | Unknown, % |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 834,350 | 79.1 | 80.2 | 79.5 | 7.4 | 2.8 | 10.3 |
| CommunityMedia comments | 229,875 | 70.5 | 71.9 | 70.1 | 12.6 | 4.1 | 13.2 |
| CommunityMedia posts | 272,231 | 74.0 | 75.0 | 74.4 | 10.7 | 3.8 | 11.1 |
| OfficialMedia comments | 14,544 | 74.2 | 75.2 | 73.3 | 12.8 | 2.3 | 11.6 |
| OfficialMedia posts | 317,700 | 90.0 | 90.9 | 90.9 | 0.6 | 1.0 | 7.5 |

"Before" and "After" count every word the strict analyzer knows. "Normative" leaves out known words with a spacing error (*кижи дыр* for *кижи-дыр*), which are counted as errors. On dev (3,409,507 tokens): 79.5 → 80.6 %, recognised errors 7.2 %, unknown 10.2 %.

| Error type (test) | Tokens | Share, % |
|---|---:|---:|
| keyboard error (о, у, н for ө, ү, ң) | 54,229 | 87.7 |
| particle written separately | 6,159 | 10.0 |
| both | 1,201 | 1.9 |
| typo from the closed list | 232 | 0.4 |

## Gold standard (151 random test units, annotated by the author)

Strict analyzer; the expected answer for a misspelled unit is "unknown".

| Subset | Units | Found before, % | Found after, % | P / R / F before | P / R / F after |
|---|---:|---:|---:|---:|---:|
| All | 151 | 86.8 | 89.4 | 32.2 / 86.5 / 46.9 | 32.0 / 89.0 / 47.1 |
| Correctly written | 128 | 89.8 | 93.0 | 30.8 / 89.4 / 45.8 | 30.7 / 92.4 / 46.0 |
| Misspelled | 23 | 69.6 | 69.6 | 48.5 / 69.6 / 57.1 | 48.5 / 69.6 / 57.1 |

Precision is low by construction: the analyzer returns every possible analysis, the gold standard keeps only those right in the context. "Found" and recall are the informative figures here.

Relaxed mode; the expected answer for a misspelled unit is the analysis of the intended form.

| Analyzer | Found, all, % | Found, misspelled, % | P / R / F, all |
|---|---:|---:|---:|
| Strict, after | 79.5 | 4.3 | 29.6 / 78.8 / 43.0 |
| Relaxed mode | 86.8 | 52.2 | 30.4 / 86.5 / 45.0 |

Detection of errors: 11 of the 23 misspelled units were detected, all 11 with the right first correction; 12 were missed; no false alarms on the 128 correct units. Seven of the 12 missed are spellings that coincide with another word the analyzer knows (*хой* for *хөй*, *эн* for *эң*).

## Limitations

- The gold standard is small (151 units, 23 misspelled) and has one annotator; the figures for misspelled units are rough. The annotator chose from the analyses of both analyzers or described the word when none fitted.
- The missing form *турда* was noticed while the gold standard was annotated. It was added on the basis of dev frequencies and of *олурда* in the dev annotation; without this unit "found" is 87.3 → 89.3 %.
- Agreement of two annotators on error categories (100 words): 87.0 %, kappa 0.806. It was not measured for analyses.
- Corrections were not checked by hand on a separate random sample; the only check on test is the 23 units above.
- Words that coincide with other words need context, which the relaxed mode does not use.
- Not done: about 90 of the 500 most frequent unknown words; a CG rule choosing between *турда* "when" and *тур* "tour"; repeated `<perf><perf>`; contracted эккепти, эккепкен (see `plan.md`).

## Reproduce

```
make && make relax
.venv/bin/python scripts/final_eval.py --data ../apertium-tyv-data/corpus.jsonl --split test --allow-test
.venv/bin/python scripts/gold.py eval ../apertium-tyv-data/gold_test400.csv --bin tyv.automorf.bin
.venv/bin/python scripts/gold.py eval ../apertium-tyv-data/gold_test400.csv --bin tyv.automorf.bin --mode relaxed --relax
```

The corpus and the annotation files contain people's messages and are not in the repository.
