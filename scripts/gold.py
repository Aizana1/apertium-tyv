#!/usr/bin/env python3
"""Gold standard of analyses on the test split (step 3a).

  sample  draw N lexical units from Tuvan test texts and write a CSV for
          annotation with the analyses of the original analyzer (038f717)
  fill    after `intended_form` is filled: add the analyses of the intended
          form (candidates for `gold_analyses`)
  eval    precision / recall / F with eval/evaluate-morph.py

Units are lexical units (LUs) as lt-proc produces them from the author's
original text (before gluing "кижи дыр" -> "кижи-дыр"), like in eval/:
"кижи-даа" is two LUs, ^кижи$ and ^-даа/даа<mod>$; a separately written
"даа" is one LU of its own.

Gold for the strict analyzer: an LU the author misspelled (intended_form
differs from the surface) must be unknown, "*surface". Gold for the
relaxed analyzer: the analyses of intended_form (= gold_analyses).

The CSV contains contexts from people's messages: write it OUTSIDE git.

Usage:
  .venv/bin/python scripts/gold.py sample --data ../apertium-tyv-data/corpus.jsonl \
      --bin ../apertium-tyv-038f717/tyv.automorf.bin --out ../apertium-tyv-data/gold_test400.csv
  .venv/bin/python scripts/gold.py fill ../apertium-tyv-data/gold_test400.csv \
      --bin ../apertium-tyv-038f717/tyv.automorf.bin
  .venv/bin/python scripts/gold.py eval ../apertium-tyv-data/gold_test400.csv \
      --bin ../apertium-tyv-038f717/tyv.automorf.bin [--mode strict|relaxed] [--relax]

--mode chooses the reference, --relax the analyzer: with --relax a unit the
strict analyzer does not know gets the analyses of its corrections from
scripts/relax.py (a separately written particle: those of "-даа"). "Found" is
the share of units with at least one reference analysis in the output; P is
low by construction, the reference keeps only the analyses right in context.
"""
import argparse
import csv
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tyvcov  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
EVAL = os.path.join(REPO, 'eval', 'evaluate-morph.py')

_SPECIAL = set('\\[]^$/<>@{}')
_LU_RX = re.compile(r'\^((?:\\.|[^$\\])*)\$')
_SLASH_RX = re.compile(r'(?<!\\)/')
_CYR = re.compile(r'[\u0400-\u04FF]')


def escape(s):
    return ''.join('\\' + c if c in _SPECIAL else c for c in s)


def unescape(s):
    return re.sub(r'\\(.)', r'\1', s)


# Tags renamed in step 3b (commit 6acc4a2). The original analyzer 038f717
# still prints the old names; map them so it is not penalised for names.
_OLD_TAGS = [
    (re.compile(r'<ppi>'), '<perf><ifi>'),
    (re.compile(r'<resu>'), '<emph>'),
    (re.compile(r'<perf>(?=<p[123]>)'), '<perf><aor>'),   # -ыптар
]


def norm_analysis(a):
    """Compare tags regardless of escaping (\\<des\\> vs <des>) and of the
    step-3b renames (ppi -> perf+ifi, resu -> emph, -ыптар perf -> perf+aor)."""
    a = a.replace('\\<', '<').replace('\\>', '>')
    for rx, new in _OLD_TAGS:
        a = rx.sub(new, a)
    return a


def lt_proc(bin_path, chunks):
    """Analyze texts with lt-proc -w (null-flush). Returns, per chunk, a list
    of (surface, [analyses]) LUs; unknown words have ['*surface']."""
    data = ''.join(escape(c.replace('\0', ' ')) + '\0' for c in chunks)
    out = subprocess.run(['lt-proc', '-w', '-z', bin_path], input=data.encode('utf-8'),
                         capture_output=True, check=True).stdout.decode('utf-8')
    res = []
    for part in out.split('\0')[:len(chunks)]:
        lus = []
        for m in _LU_RX.finditer(part):
            fields = _SLASH_RX.split(m.group(1))
            lus.append((unescape(fields[0]), fields[1:]))
        res.append(lus)
    return res


def original_text(t):
    """Undo the gluing of "X- Y" / "X дыр" using the stored marks."""
    marks = defaultdict(list)
    for g, orig, kind in t.get('marks', []):
        marks[g].append(orig)
    text, out, pos = t['text'], [], 0
    for m in tyvcov.iter_tokens(text):
        tok = m.group(0)
        if marks[tok]:
            out.append(text[pos:m.start()])
            out.append(marks[tok].pop(0))
            pos = m.end()
    out.append(text[pos:])
    return ''.join(out)


def context(text, start, surface, width=60):
    a, b = max(0, start - width), min(len(text), start + len(surface) + width)
    a = text.rfind(' ', 0, a) + 1 if a > 0 else 0
    b2 = text.find(' ', b)
    b = len(text) if b2 < 0 else b2
    s = text[a:start] + f'[{surface}]' + text[start + len(surface):b]
    s = re.sub(r'\S+@\S+', '<email>', s)
    s = re.sub(r'\d[\d\s()+-]{4,}\d', '<num>', s)
    return ('…' if a > 0 else '') + s + ('…' if b < len(text) else '')


# ---------------------------------------------------------------- sample

def cmd_sample(a):
    for p in (a.out,):
        if os.path.abspath(p).startswith(REPO + os.sep):
            sys.exit('Refusing to write contexts inside the git repository.')
    if os.path.exists(a.out) and not a.force:
        sys.exit(f'{a.out} exists (maybe already annotated); use --force to overwrite.')

    texts = []
    with open(a.data, encoding='utf-8') as f:
        for line in f:
            t = json.loads(line)
            if t['lang'] == 'tyv' and t['split'] == 'test':
                texts.append((t, original_text(t)))
    print(f'test texts: {len(texts)}', file=sys.stderr)
    analysed = lt_proc(a.bin, [orig for _, orig in texts])

    # all lexical units with Cyrillic surface, located in the original text
    units = defaultdict(list)  # stratum -> [(text index, start, surface, analyses)]
    for i, ((t, orig), lus) in enumerate(zip(texts, analysed)):
        cursor = 0
        for surface, an in lus:
            start = orig.find(surface, cursor)
            if start < 0:
                continue
            cursor = start + len(surface)
            if _CYR.search(surface) and surface.lower() not in tyvcov.EXCLUDED_TOKENS:
                units[(t['category'], t['kind'])].append((i, start, surface, an))

    total = sum(len(v) for v in units.values())
    # proportional allocation, largest remainder
    quota = {k: a.n * len(v) / total for k, v in units.items()}
    alloc = {k: int(q) for k, q in quota.items()}
    for k in sorted(quota, key=lambda k: -(quota[k] - alloc[k]))[:a.n - sum(alloc.values())]:
        alloc[k] += 1
    rng = random.Random(a.seed)
    chosen = []
    for k in sorted(units):
        for u in rng.sample(units[k], alloc[k]):
            chosen.append((k, u))
    rng.shuffle(chosen)

    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=[
            'gold_id', 'category', 'kind', 'text_id', 'surface', 'context',
            'analyses_038f717', 'intended_form', 'intended_analyses_038f717',
            'gold_analyses', 'comment'])
        w.writeheader()
        for n, ((cat, kind), (i, start, surface, an)) in enumerate(chosen, 1):
            t, orig = texts[i]
            w.writerow({'gold_id': f'G{n:03d}', 'category': cat, 'kind': kind, 'text_id': t['id'],
                        'surface': surface, 'context': context(orig, start, surface),
                        'analyses_038f717': '/'.join(an),
                        'intended_form': '', 'intended_analyses_038f717': '',
                        'gold_analyses': '', 'comment': ''})
    print(f'units in test: {total}; strata: ' +
          ', '.join(f'{k[0]} {k[1]}: {alloc[k]} of {len(v)}' for k, v in sorted(units.items())))
    print(f'wrote {len(chosen)} rows to {a.out}')


# ---------------------------------------------------------------- fill

def read_rows(path):
    fields, rows, _ = tyvcov.read_csv(path)  # ',' or ';'
    return fields, rows


def cmd_fill(a):
    fields, rows, delim = tyvcov.read_csv(a.file)
    todo = [r for r in rows if r['intended_form'].strip()]
    res = lt_proc(a.bin, [r['intended_form'].strip() for r in todo])
    n = 0
    for r, lus in zip(todo, res):
        if len(lus) == 1:
            r['intended_analyses_038f717'] = '/'.join(lus[0][1])
        else:
            r['intended_analyses_038f717'] = ' + '.join(f'^{s}/' + '/'.join(an) + '$' for s, an in lus)
            print(f"  {r['gold_id']}: «{r['intended_form']}» = {len(lus)} единиц lt-proc, проверь")
        n += 1
    tyvcov.write_csv(a.file, fields, rows, delim)  # keeps .bak and the delimiter
    print(f'filled intended_analyses_038f717 for {n} rows')


# ---------------------------------------------------------------- eval

def is_error(r):
    intended = r['intended_form'].strip()
    return bool(intended) and intended.lower() != r['surface'].lower()


def ref_analyses(r, mode):
    surface = r['surface']
    if mode == 'strict' and is_error(r):
        return ['*' + surface]
    gold = [x.strip() for x in r['gold_analyses'].split('/') if x.strip()]
    return ['*' + surface if x == '*' else norm_analysis(x) for x in gold]


def run_eval(pairs, tmp):
    tst_p, ref_p = os.path.join(tmp, 'tst.txt'), os.path.join(tmp, 'ref.txt')
    with open(tst_p, 'w', encoding='utf-8') as ft, open(ref_p, 'w', encoding='utf-8') as fr:
        for surface, tst, ref in pairs:
            ft.write('^' + surface + '/' + '/'.join(tst) + '$\n')
            fr.write('^' + surface + '/' + '/'.join(ref) + '$\n')
    out = subprocess.run([sys.executable, EVAL, tst_p, ref_p], capture_output=True, text=True, check=True)
    p, r, f = (float(x) for x in out.stderr.strip().split('\t'))
    return p, r, f


def relaxed_analyses(bin_path, rows, strict):
    """Analyses with the relaxed mode + its verdict on every unit."""
    import relax
    rx = relax.Relaxed(os.path.join(REPO, 'tyv.automorf.hfst'), os.path.join(REPO, '.deps', 'relax.hfst'))
    out, verdict = [], []
    for r, tst in zip(rows, strict):
        w = r['surface']
        st, corr, _ = rx.check(w)
        if w.lower() in tyvcov.SEP_PARTICLES:
            st, corr = 'error', ('-' + w.lower(),)
        an = []
        for lus in lt_proc(bin_path, list(corr)) if corr else []:
            if len(lus) == 1:
                an += [x for x in map(norm_analysis, lus[0][1]) if x not in an and not x.startswith('*')]
        out.append(an if st == 'error' and an else tst)
        verdict.append((st, corr))
    return out, verdict


def cmd_eval(a):
    _, rows = read_rows(a.file)
    rows = [r for r in rows if r['gold_analyses'].strip()]
    if not rows:
        sys.exit('no annotated rows (gold_analyses is empty everywhere)')
    res = lt_proc(a.bin, [r['surface'] for r in rows])
    pairs = {'all': [], 'correctly written': [], 'misspelled': []}
    out = [[norm_analysis(x) for x in lus[0][1]] if len(lus) == 1 else ['*' + r['surface']]
           for r, lus in zip(rows, res)]
    if a.relax:
        out, verdict = relaxed_analyses(a.bin, rows, out)
    for r, tst in zip(rows, out):
        item = (r['surface'], tst, ref_analyses(r, a.mode))
        pairs['all'].append(item)
        pairs['misspelled' if is_error(r) else 'correctly written'].append(item)
    print(f'mode={a.mode}, analyzer={a.bin}{" + relaxed mode" if a.relax else ""}, annotated units: {len(rows)}')
    print('| subset | units | found | P | R | F |\n|---|---:|---:|---:|---:|---:|')
    with tempfile.TemporaryDirectory() as tmp:
        for name, items in pairs.items():
            if not items:
                continue
            found = 100 * sum(bool(set(t) & set(g)) for _, t, g in items) / len(items)
            try:
                p, r, f = run_eval(items, tmp)
                print(f'| {name} | {len(items)} | {found:.1f} | {p:.1f} | {r:.1f} | {f:.1f} |')
            except (subprocess.CalledProcessError, ValueError, ZeroDivisionError):
                print(f'| {name} | {len(items)} | {found:.1f} | – | – | – |')
    if a.relax:
        c = Counter()
        for r, (st, corr) in zip(rows, verdict):
            it = r['intended_form'].strip().lower()
            if not is_error(r):
                c['correct units, false alarm' if st == 'error' else 'correct units, no alarm'] += 1
            elif st != 'error':
                c['misspelled, missed'] += 1
            else:
                low = [x.lower() for x in corr]
                c['misspelled, first correction right' if low[0] == it else
                  'misspelled, right one listed' if it in low else 'misspelled, wrong correction'] += 1
            if a.verbose and is_error(r) != (st == 'error'):
                print('  ', r['gold_id'], r['surface'], '->', r['intended_form'] or '(correct)', '| relaxed:', st, *corr)
        for k, n in sorted(c.items()):
            print(f'{k}: {n}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('sample')
    s.add_argument('--data', required=True)
    s.add_argument('--bin', required=True, help='lt-proc analyzer (tyv.automorf.bin of 038f717)')
    s.add_argument('--n', type=int, default=400)
    s.add_argument('--seed', type=int, default=42)
    s.add_argument('--out', required=True)
    s.add_argument('--force', action='store_true')
    f = sub.add_parser('fill')
    f.add_argument('file')
    f.add_argument('--bin', required=True)
    e = sub.add_parser('eval')
    e.add_argument('file')
    e.add_argument('--bin', required=True)
    e.add_argument('--mode', choices=['strict', 'relaxed'], default='strict')
    e.add_argument('--relax', action='store_true', help='analyse with the relaxed mode')
    e.add_argument('--verbose', action='store_true')
    a = ap.parse_args()
    {'sample': cmd_sample, 'fill': cmd_fill, 'eval': cmd_eval}[a.cmd](a)


if __name__ == '__main__':
    main()
