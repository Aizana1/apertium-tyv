#!/usr/bin/env python3
"""List "-п тур/түр" and "-байн тур/түр" written separately, with contexts.

The tokenizer does not glue тур/түр: "-п тур" written separately is the
present tense with the auxiliary verb (Iskhakov & Palmbakh 1961, §444), while
"-п-тур/-түр" with a hyphen is the past narrative (§436). For back rounded
stems they differ only in the hyphen, so a separately written "тур" is
ambiguous. This list is material for the relaxed mode (step 6).

Works on the author's original text (before any gluing), dev split only
(test stays closed). One row per (converb, particle) pair, lowercased, with
the frequency of the same pair written with a hyphen, the analyses of the
analyzer for both spellings, and up to --examples contexts.

The CSV contains contexts from people's messages: write it OUTSIDE git.

Usage:
  .venv/bin/python scripts/list_aux_tur.py --data ../apertium-tyv-data/corpus.jsonl \
      --bin ../apertium-tyv-038f717/tyv.automorf.bin --out ../apertium-tyv-data/aux_tur_dev.csv
"""
import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gold  # noqa: E402

AUX = ('тур', 'түр')
# "-п тур" (converb in -п / -ып / -ип / -уп / -үп) and "-байн тур"
# (negative converb -байн / -бейн / -пайн / -пейн)
_CONV_RX = re.compile(r'(?:п|[бп][ае]йн)$')
_SEP_RX = re.compile(r'(?<![\w-])([а-яёөүңӊҥѳɵұ]+)[ \t]+(тур|түр)(?![\w-])', re.I)
_HYPH_RX = re.compile(r'(?<![\w-])([а-яёөүңӊҥѳɵұ]+)-(тур|түр)(?![\w-])', re.I)


def pattern(conv):
    return '-байн тур' if re.search(r'[бп][ае]йн$', conv) else '-п тур'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True)
    ap.add_argument('--bin', required=True)
    ap.add_argument('--split', default='dev', choices=['dev'])
    ap.add_argument('--examples', type=int, default=3)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    if os.path.abspath(a.out).startswith(gold.REPO + os.sep):
        sys.exit('Refusing to write contexts inside the git repository.')

    sep, hyph = Counter(), Counter()
    by_kind = defaultdict(Counter)
    ex = defaultdict(list)
    with open(a.data, encoding='utf-8') as f:
        for line in f:
            t = json.loads(line)
            if t['lang'] != 'tyv' or t['split'] != a.split:
                continue
            orig = gold.original_text(t)
            for m in _SEP_RX.finditer(orig):
                conv, aux = m.group(1).lower(), m.group(2).lower()
                if not _CONV_RX.search(conv):
                    continue
                key = (conv, aux)
                sep[key] += 1
                by_kind[key][f"{t['category']} {t['kind']}"] += 1
                if len(ex[key]) < a.examples:
                    ex[key].append(gold.context(orig, m.start(), m.group(0)))
            for m in _HYPH_RX.finditer(orig):
                conv, aux = m.group(1).lower(), m.group(2).lower()
                if _CONV_RX.search(conv):
                    hyph[(conv, aux)] += 1

    keys = sorted(sep, key=lambda k: (-sep[k], k))
    an = gold.lt_proc(a.bin, [f'{c}-{x}' for c, x in keys] + [f'{c} {x}' for c, x in keys])
    n = len(keys)
    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=[
            'rank', 'pattern', 'written', 'freq_separate', 'freq_hyphen', 'by_source',
            'analyses_hyphen_038f717', 'analyses_separate_038f717', 'examples',
            'reading', 'comment'])
        w.writeheader()
        for i, (conv, aux) in enumerate(keys):
            glued = an[i]
            separate = an[n + i]
            w.writerow({
                'rank': i + 1, 'pattern': pattern(conv), 'written': f'{conv} {aux}',
                'freq_separate': sep[(conv, aux)], 'freq_hyphen': hyph[(conv, aux)],
                'by_source': ', '.join(f'{k}: {v}' for k, v in by_kind[(conv, aux)].most_common()),
                'analyses_hyphen_038f717': ' + '.join('/'.join(x) for _, x in glued),
                'analyses_separate_038f717': ' + '.join('/'.join(x) for _, x in separate),
                'examples': ' ‖ '.join(ex[(conv, aux)]),
                'reading': '', 'comment': ''})

    tot = Counter()
    for (conv, aux), v in sep.items():
        tot[pattern(conv)] += v
    print(f'{a.split}: {sum(sep.values())} occurrences, {n} distinct pairs '
          f'({", ".join(f"{k}: {v}" for k, v in tot.items())}); '
          f'same pairs written with a hyphen: {sum(hyph[k] for k in sep)}')
    print(f'wrote {n} rows to {a.out}')


if __name__ == '__main__':
    main()
