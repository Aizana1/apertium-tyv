#!/usr/bin/env python3
"""Inter-annotator agreement on the 100 IAA rows (step 3).

Annotator A: annotation_top500.csv (rows with `iaa_sample` = I001…I100).
Annotator B: annotation_iaa100.csv (`iaa_id`).

Several categories are joined by '+' in the fixed order
hyphen_spacing, keyboard_error, typo, abbr_sms; the first is the main one.
Reported: observed agreement and Cohen's kappa
  - on the main category;
  - binary, for each category: is it among the row's labels;
  - on norm_status;
and agreement on normative_form where both chose keyboard_error or typo.
Rows where either annotator left `category` empty are excluded (counted).

Usage:
  .venv/bin/python scripts/iaa.py ../apertium-tyv-data/annotation_top500.csv \
      ../apertium-tyv-data/annotation_iaa100.csv [--show-disagreements]
"""
import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tyvcov  # noqa: E402

CATEGORIES = ['correct', 'keyboard_error', 'hyphen_spacing', 'typo', 'abbr_sms',
              'layout_hyphen', 'russian', 'proper_name']
PLUS_ORDER = ['hyphen_spacing', 'keyboard_error', 'typo', 'abbr_sms']


def labels(cat):
    return [x.strip() for x in cat.split('+') if x.strip()]


def check(labs):
    """Problems with a '+' label: unknown category, wrong order, a category
    that cannot be combined."""
    bad = [x for x in labs if x not in CATEGORIES]
    if bad:
        return f'unknown: {"+".join(bad)}'
    if len(labs) > 1:
        if any(x not in PLUS_ORDER for x in labs):
            return 'only ' + ', '.join(PLUS_ORDER) + ' combine with +'
        if labs != sorted(labs, key=PLUS_ORDER.index):
            return 'order must be ' + '+'.join(PLUS_ORDER)
    return ''


def kappa(a, b):
    n = len(a)
    if not n:
        return None, None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n / n
    return po, (1.0 if pe == 1 else (po - pe) / (1 - pe))


def fmt(po, k):
    return '–' if po is None else f'{100 * po:.1f} | {k:.3f}'


def read(path):
    return tyvcov.read_csv(path)[1]  # ',' or ';'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('a', help='annotation_top500.csv (first annotator)')
    ap.add_argument('b', help='annotation_iaa100.csv (second annotator)')
    ap.add_argument('--show-disagreements', action='store_true')
    a = ap.parse_args()

    A = {r['iaa_sample']: r for r in read(a.a) if r.get('iaa_sample')}
    B = {r['iaa_id']: r for r in read(a.b)}
    ids = sorted(set(A) & set(B))
    if set(A) ^ set(B):
        print(f'warning: ids only in one file: {sorted(set(A) ^ set(B))[:10]}')

    for name, rows, key in (('A', A, 'iaa_sample'), ('B', B, 'iaa_id')):
        for i in ids:
            p = check(labels(rows[i]['category']))
            if p:
                print(f'  {name} {i} «{rows[i]["word"]}» {rows[i]["category"]}: {p}')

    pairs = [(labels(A[i]['category']), labels(B[i]['category']), i) for i in ids]
    done = [(x, y, i) for x, y, i in pairs if x and y]
    print(f'rows: {len(ids)}; both annotated category: {len(done)}; '
          f'excluded (empty in A or B): {len(ids) - len(done)}')
    print('\n| what | rows | agreement % | kappa |\n|---|---:|---:|---|')
    po, k = kappa([x[0] for x, _, _ in done], [y[0] for _, y, _ in done])
    print(f'| category, main label | {len(done)} | {fmt(po, k)} |')
    for c in CATEGORIES:
        xa = [c in x for x, _, _ in done]
        xb = [c in y for _, y, _ in done]
        if any(xa) or any(xb):
            po, k = kappa(xa, xb)
            print(f'| category = {c} (binary; A {sum(xa)}, B {sum(xb)}) | {len(done)} | {fmt(po, k)} |')

    ns = [(A[i]['norm_status'].strip(), B[i]['norm_status'].strip(), i) for i in ids
          if 'russian' not in labels(A[i]['category']) + labels(B[i]['category'])]
    ns = [x for x in ns if x[0] and x[1]]
    po, k = kappa([x for x, _, _ in ns], [y for _, y, _ in ns])
    print(f'| norm_status (without russian) | {len(ns)} | {fmt(po, k)} |')

    nf = [(A[i]['normative_form'].strip().lower(), B[i]['normative_form'].strip().lower(), i)
          for x, y, i in done if {'keyboard_error', 'typo'} & set(x) & set(y)]
    if nf:
        same = sum(x == y for x, y, _ in nf)
        print(f'| normative_form (both keyboard_error/typo) | {len(nf)} | {100 * same / len(nf):.1f} | – |')

    if a.show_disagreements:
        print('\nDisagreements (main label):')
        for x, y, i in done:
            if x[0] != y[0]:
                print(f'  {i} «{A[i]["word"]}»: A {"+".join(x)} / B {"+".join(y)}')


if __name__ == '__main__':
    main()
