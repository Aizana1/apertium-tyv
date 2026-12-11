#!/usr/bin/env python3
"""Compare dev coverage of the current analyzer with a saved reference.

Run before every commit that touches the lexc; paste the printed summary
line into the commit message.

The reference is the unknown-token TSV of coverage.py (split dev) for the
last committed lexc, kept outside git with the data:
  ../apertium-tyv-data/cov_ref/unknown_dev.tsv   (+ .commit, the git hash)

  .venv/bin/python scripts/cov_compare.py            # compare
  .venv/bin/python scripts/cov_compare.py --update   # after the commit:
                                                    # current -> reference

Output: "dev coverage: byte-identical to <hash>" or a summary of token
types that became covered / uncovered, with token counts; lost types are
listed (they are what needs explaining).
"""
import argparse
import csv
import filecmp
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, '..', 'apertium-tyv-data')
REF = os.path.join(DATA, 'cov_ref', 'unknown_dev.tsv')


def read(path):
    with open(path, encoding='utf-8') as f:
        return {r['token']: int(r['freq']) for r in csv.DictReader(f, delimiter='\t')}


def git_head():
    return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--analyzer', default=os.path.join(ROOT, 'tyv.automorf.hfst'))
    ap.add_argument('--update', action='store_true',
                    help='save the current result as the new reference')
    ap.add_argument('--show', type=int, default=30, help='list up to N changed types')
    a = ap.parse_args()

    tmp = tempfile.mkdtemp()
    cur = os.path.join(tmp, 'unknown_dev.tsv')
    subprocess.run([sys.executable, os.path.join(HERE, 'coverage.py'),
                    '--data', os.path.join(DATA, 'corpus.jsonl'), '--split', 'dev',
                    '--analyzer', a.analyzer, '--unknown-out', cur,
                    '--out', os.path.join(tmp, 'report.md')],
                   check=True, stdout=subprocess.DEVNULL)

    if a.update:
        os.makedirs(os.path.dirname(REF), exist_ok=True)
        shutil.copyfile(cur, REF)
        with open(REF + '.commit', 'w') as f:
            f.write(git_head() + '\n')
        print(f'reference updated: {REF} ({git_head()})')
        return 0

    if not os.path.exists(REF):
        print(f'no reference {REF}; run with --update on a clean build first', file=sys.stderr)
        return 2
    ref_commit = open(REF + '.commit').read().strip()
    if filecmp.cmp(REF, cur, shallow=False):
        print(f'dev coverage: byte-identical to {ref_commit}')
        return 0

    old, new = read(REF), read(cur)
    gained = {t: c for t, c in old.items() if t not in new}
    lost = {t: c for t, c in new.items() if t not in old}
    print(f'dev coverage vs {ref_commit}: '
          f'+{len(gained)} types / +{sum(gained.values())} tokens covered, '
          f'-{len(lost)} types / -{sum(lost.values())} tokens lost')
    for name, d in (('covered now', gained), ('LOST', lost)):
        if d:
            items = sorted(d.items(), key=lambda x: -x[1])
            print(f'  {name}: ' + ', '.join(f'{t} {c}' for t, c in items[:a.show])
                  + (' …' if len(items) > a.show else ''))
    if not gained and not lost:
        print('  same token set; frequencies/categories differ')
    return 1 if lost else 0


if __name__ == '__main__':
    sys.exit(main())
