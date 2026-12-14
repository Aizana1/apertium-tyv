#!/usr/bin/env python3
"""Step 7: coverage before/after and the relaxed mode on one split.

Prints an English markdown table per slice: normative coverage of the
original analyzer (038f717) and of the current one, the share of tokens the
relaxed mode recognises as errors, as Russian, and the share left unknown.
--sample writes N random corrections for a manual check of precision
(contexts are people's messages: the file must be outside git).

  .venv/bin/python scripts/final_eval.py --data ../apertium-tyv-data/corpus.jsonl --split dev \\
      --sample 300 --sample-out ../apertium-tyv-data/relax_sample300_dev.csv
The test split is locked: --allow-test only for the final evaluation.
"""
import argparse
import csv
import json
import os
import random
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import relax  # noqa: E402
import tyvcov  # noqa: E402

ROOT = relax.ROOT


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True)
    ap.add_argument('--split', choices=['dev', 'test'], default='dev')
    ap.add_argument('--allow-test', action='store_true')
    ap.add_argument('--before', default=os.path.join(ROOT, '..', 'apertium-tyv-038f717', 'tyv.automorf.hfst'))
    ap.add_argument('--after', default=os.path.join(ROOT, 'tyv.automorf.hfst'))
    ap.add_argument('--relax', default=os.path.join(ROOT, '.deps', 'relax.hfst'))
    ap.add_argument('--sample', type=int, default=0)
    ap.add_argument('--sample-out')
    ap.add_argument('--seed', type=int, default=42)
    a = ap.parse_args()
    if a.split == 'test' and not a.allow_test:
        sys.exit('The test split is locked until step 7; add --allow-test if this is intended.')
    if a.sample and (not a.sample_out or os.path.abspath(a.sample_out).startswith(ROOT + os.sep)):
        sys.exit('--sample-out must be a file outside the git repository.')

    old = tyvcov.Analyzer(a.before)
    rx = relax.Relaxed(a.after, a.relax)
    acc, types, errors = defaultdict(Counter), Counter(), []
    with open(a.data, encoding='utf-8') as f:
        for line in f:
            t = json.loads(line)
            if t['lang'] != 'tyv' or t['split'] != a.split:
                continue
            glued = Counter(g for g, _, k in t.get('marks', []) if k == 'hyphen_spacing')
            toks = [(m.start(), m.group(0)) for m in tyvcov.iter_tokens(t['text'])]
            for pos, tok in toks:
                st, corr, ty = rx.check(tok)
                if glued[tok] > 0:
                    glued[tok] -= 1
                    if st in ('norm', 'error'):
                        st, corr = 'error', corr or (tok,)
                        ty = tuple(x for x in relax.ORDER if x in ty or x == 'hyphen_spacing')
                for key in ('All', f"{t['category']} {t['kind']}s"):
                    c = acc[key]
                    c['tokens'] += 1
                    c['before'] += old.known(tok)
                    c['after'] += rx.an.known(tok)
                    c[st] += 1
                if st == 'error':
                    types['+'.join(ty)] += 1
                    if a.sample:
                        ctx = t['text'][max(0, pos - 50):pos] + '[' + tok + ']' + t['text'][pos + len(tok):pos + len(tok) + 50]
                        errors.append((tok, '|'.join(corr), '+'.join(ty), ctx))

    print(f'Split: {a.split}\n')
    print('| Slice | Tokens | Coverage before, % | Coverage after, % | Normative, % | Recognised errors, % | Russian, % | Unknown, % |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for key, c in sorted(acc.items(), key=lambda kv: (kv[0] != 'All', kv[0])):
        n = c['tokens']
        print(f'| {key} | {n:,} | ' + ' | '.join(f'{100 * c[k] / n:.1f}' for k in
              ('before', 'after', 'norm', 'error', 'russian', 'unknown')) + ' |')
    print('\n| Error type | Tokens | Share of recognised errors, % |\n|---|---:|---:|')
    n = sum(types.values())
    for k, v in types.most_common():
        print(f'| {k} | {v:,} | {100 * v / n:.1f} |')

    if a.sample:
        rows = random.Random(a.seed).sample(errors, min(a.sample, len(errors)))
        with open(a.sample_out, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f)
            w.writerow(['id', 'word', 'correction', 'type', 'context', 'ok', 'comment'])
            for i, r in enumerate(rows, 1):
                w.writerow([f'R{i:03d}', *r, '', ''])
        print(f'\nsample: {len(rows)} of {len(errors)} -> {a.sample_out}')


if __name__ == '__main__':
    main()
