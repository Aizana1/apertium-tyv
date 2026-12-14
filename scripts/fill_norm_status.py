#!/usr/bin/env python3
"""Fill `norm_status = known` in an annotated list.

For every row with a `category` (except russian), the normative form is
`normative_form`, or `word` itself if `normative_form` is empty. If the
analyzer knows that form (whole word, or word + hyphenated clitics, as
lt-proc does), `norm_status` becomes `known`. Values written by the
annotator are never overwritten; contradictions (annotator wrote
lexicon_gap/morph_gap, but the analyzer knows the form) are listed.

Use the ORIGINAL analyzer (038f717), so `known` means "known before this
project", whatever happens to lexc later.

The file is rewritten in place with the same delimiter (',' or ';', as the
editor saved it); the previous version is kept as *.bak.

--from TODO: first copy `norm_status` from a todo file (made from this
file, matched by `rank`) into rows where it is still empty. Only
norm_status is taken from the todo file; fix everything else in the main
file. Rows where both files have different values are listed, not changed.

--todo OUT: after filling, write the rows still waiting for
lexicon_gap/morph_gap to OUT (for annotation).

Usage:
  .venv/bin/python scripts/fill_norm_status.py ../apertium-tyv-data/annotation_top500.csv \
      [--from ../apertium-tyv-data/annotation_top500_norm_todo.csv] \
      [--todo ../apertium-tyv-data/annotation_top500_norm_todo.csv]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tyvcov  # noqa: E402


TODO_FIELDS = ['rank', 'word', 'written_as', 'freq', 'category', 'normative_form',
               'norm_status', 'comment', 'example']
STATUSES = {'known', 'lexicon_gap', 'morph_gap'}


def labels(cat):
    return [x.strip() for x in cat.split('+') if x.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file')
    ap.add_argument('--analyzer', default='../apertium-tyv-038f717/tyv.automorf.hfst')
    ap.add_argument('--from', dest='src', help='todo file to take norm_status from (by rank)')
    ap.add_argument('--todo', help='write rows still waiting for lexicon_gap/morph_gap here')
    ap.add_argument('--dry-run', action='store_true', help='report only, do not write')
    a = ap.parse_args()

    fields, rows, delim = tyvcov.read_csv(a.file)
    key_col = 'rank' if 'rank' in fields else 'iaa_id'

    if a.src:
        _, src, _ = tyvcov.read_csv(a.src)
        by_key = {r[key_col].strip(): r for r in rows}
        taken = 0
        for s in src:
            v = s.get('norm_status', '').strip()
            r = by_key.get(s[key_col].strip())
            if not v:
                continue
            if r is None:
                print(f'  --from: {key_col} {s[key_col]} is not in the main file')
            elif r['word'] != s['word']:
                print(f'  --from: {key_col} {s[key_col]}: word "{s["word"]}" ≠ "{r["word"]}", skipped')
            elif v not in STATUSES:
                print(f'  --from: {key_col} {s[key_col]} "{s["word"]}": norm_status {v!r} is not in the list')
            elif not r['norm_status'].strip():
                r['norm_status'] = v
                taken += 1
            elif r['norm_status'].strip() != v:
                print(f'  --from: {key_col} {s[key_col]} "{s["word"]}": the main file has '
                      f'{r["norm_status"]}, todo has {v}; the main file is kept')
        print(f'norm_status taken from {a.src}: {taken}')

    an = tyvcov.Analyzer(a.analyzer)
    filled = conflicts = 0
    todo = []
    for r in rows:
        labs = labels(r['category'])
        # 'исключено из замера' = 'excluded from the measurement' (annotator's comment)
        if not labs or 'russian' in labs or 'исключено из замера' in r.get('comment', ''):
            continue
        forms = [x.strip() for x in (r['normative_form'] or r['word']).split('|') if x.strip()]
        # several variants '|': all must be known; a form of several words
        # ('чүве бе'): every word must be known
        is_known = bool(forms) and all(an.known(w) for x in forms for w in x.split())
        status = r['norm_status'].strip()
        if is_known and not status:
            r['norm_status'] = 'known'
            filled += 1
        elif is_known and status != 'known':
            conflicts += 1
            print(f'  {r[key_col]} {r["word"]}: annotated {status}, but the analyzer knows {forms}')
        elif not is_known and not status:
            todo.append(r)

    if not a.dry_run:
        tyvcov.write_csv(a.file, fields, rows, delim)
        if a.todo:
            tyvcov.write_csv(a.todo, TODO_FIELDS,
                             [{k: r.get(k, '') for k in TODO_FIELDS} for r in todo], delim)
    print(f'known filled in: {filled}; contradictions: {conflicts}; '
          f'waiting for lexicon_gap/morph_gap: {len(todo)}' + (' (dry run, file not written)' if a.dry_run else ''))


if __name__ == '__main__':
    main()
