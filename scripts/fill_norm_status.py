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

The file is rewritten in place; the previous version is kept as *.bak.

Usage:
  .venv/bin/python scripts/fill_norm_status.py ../apertium-tyv-data/annotation_top500.csv \
      --analyzer ../apertium-tyv-038f717/tyv.automorf.hfst
"""
import argparse
import csv
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tyvcov  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file')
    ap.add_argument('--analyzer', default='../apertium-tyv-038f717/tyv.automorf.hfst')
    a = ap.parse_args()

    an = tyvcov.Analyzer(a.analyzer)
    with open(a.file, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = list(reader)

    filled = conflicts = todo = 0
    for r in rows:
        cat = r['category'].strip()
        if not cat or cat == 'russian':
            continue
        forms = [x.strip() for x in (r['normative_form'] or r['word']).split('|') if x.strip()]
        is_known = bool(forms) and all(an.known(x) for x in forms)
        status = r['norm_status'].strip()
        key = r.get('rank') or r.get('iaa_id')
        if is_known and not status:
            r['norm_status'] = 'known'
            filled += 1
        elif is_known and status != 'known':
            conflicts += 1
            print(f'  {key} {r["word"]}: размечено {status}, но анализатор знает {forms}')
        elif not is_known and not status:
            todo += 1

    shutil.copyfile(a.file, a.file + '.bak')
    with open(a.file, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f'known заполнено: {filled}; противоречий: {conflicts}; '
          f'ждут lexicon_gap/morph_gap: {todo}')


if __name__ == '__main__':
    main()
