#!/usr/bin/env python3
"""Prepare the VK corpus: deduplicate, clean, detect language, split.

Reads the two raw CSVs, writes <out>/corpus.jsonl (one cleaned text per
line, with language label and dev/test split) and <out>/prepare_stats.json.

The output contains people's messages: write it OUTSIDE the git repository.

Language labels depend on the analyzer, so they are computed once with the
baseline analyzer and stored; later measurements reuse the same texts.

"X- Y" and particles written separately ("кижи дыр") are glued into one
word and marked (tyvcov.fix_hyphen_spacing); the decision XY vs X-Y uses
the baseline analyzer and pymorphy. The repaired text and the marks are
stored, so later analyzer versions see exactly the same tokens.

The corpus is frozen once written: the script refuses to overwrite an
existing corpus.jsonl without --force.

Split: Tuvan texts only, 80/20 dev/test, by thread (a post together with
its comments, so copy-pasted replies do not leak between dev and test),
stratified by category, by a seeded hash of the thread key (stable when
a few texts change).

Usage:
  .venv/bin/python scripts/prepare_corpus.py \
      --csv RAW/official_media_posts.csv --csv RAW/community_media_posts.csv \
      --analyzer tyv.automorf.hfst --out ../apertium-tyv-data
"""
import argparse
import csv
import json
import os
import hashlib
import subprocess
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tyvcov  # noqa: E402


def git_rev():
    try:
        return subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], text=True).strip()
    except Exception:
        return 'unknown'


def read_rows(paths):
    csv.field_size_limit(10**9)
    for p in paths:
        with open(p, encoding='utf-8-sig', newline='') as f:
            yield from csv.DictReader(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--csv', action='append', required=True)
    ap.add_argument('--analyzer', default='tyv.automorf.hfst')
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--test-frac', type=float, default=0.2)
    ap.add_argument('--force', action='store_true', help='overwrite a frozen corpus.jsonl')
    a = ap.parse_args()

    out = os.path.abspath(a.out)
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    if out == repo or out.startswith(repo + os.sep):
        sys.exit('Refusing to write corpus data inside the git repository: ' + out)
    os.makedirs(out, exist_ok=True)
    if os.path.exists(os.path.join(out, 'corpus.jsonl')) and not a.force:
        sys.exit('corpus.jsonl exists and the baseline is frozen; use --force only on purpose.')

    print('loading analyzer', a.analyzer, file=sys.stderr)
    an = tyvcov.Analyzer(a.analyzer)
    ru = tyvcov.RussianDetector()

    def known(w):
        return an.known(w) or (not tyvcov.has_tyv_letters(w) and ru.m.word_is_known(w.lower()))

    stats = Counter()
    seen = set()
    texts = []
    for row in read_rows(a.csv):
        kind = row['type']
        stats[f'rows_{kind}'] += 1
        key_id = row['post_id'] if kind == 'post' else row['comment_id']
        key = (row['group'], kind, key_id)
        if key in seen:
            stats[f'dup_{kind}'] += 1
            continue
        seen.add(key)
        raw = row['post_text'] if kind == 'post' else row['comment_text']
        text = tyvcov.clean(raw or '')
        text, marks, hs = tyvcov.fix_hyphen_spacing(text, known)
        stats.update({f'glue_{k}': v for k, v in hs.items()})
        stats['initials_skipped'] += len(tyvcov.INITIAL_RX.findall(text))
        all_toks = tyvcov.tokenize(text, all_tokens=True)
        if not all_toks:
            stats[f'no_tokens_{kind}'] += 1
            continue
        toks = tyvcov.tokenize(text)  # measured tokens (without EXCLUDED_TOKENS)
        stats['excluded_tokens'] += len(all_toks) - len(toks)
        n_ru = n_tyv = 0
        for t in all_toks:
            is_ru, is_tyv, _ = tyvcov.token_class(t, an, ru)
            n_ru += is_ru
            n_tyv += is_tyv
        lang = 'tyv' if (n_tyv > n_ru or n_ru == 0) else 'ru'
        if tyvcov.is_decorative(text):
            lang = 'decorative'  # not measured, not in dev/test
            stats[f'decorative_{kind}'] += 1
        year = row['post_year'] if kind == 'post' else row['comment_year']
        texts.append({
            'id': f"{row['group']}_{kind}_{key_id}",
            'category': row['category'], 'group': row['group'], 'kind': kind,
            'post_id': row['post_id'], 'year': int(float(year)) if year else None,
            'lang': lang, 'n_tok': len(toks), 'n_ru': n_ru, 'n_tyv': n_tyv,
            'split': None, 'marks': marks, 'text': text,
        })
        stats[f'kept_{kind}'] += 1
        if len(texts) % 20000 == 0:
            print(f'  {len(texts)} texts', file=sys.stderr)

    # split Tuvan texts by thread, stratified by category
    threads = defaultdict(set)
    for t in texts:
        if t['lang'] == 'tyv':
            threads[t['category']].add((t['group'], t['post_id']))
    # Stable split: threads ordered by a seeded hash of their key, the first
    # test_frac of each category go to test. Adding or removing a few texts
    # moves only the threads near the cut-off, not the whole split.
    def h(th):
        return hashlib.sha1(f'{a.seed}:{th[0]}:{th[1]}'.encode()).hexdigest()

    test_threads = set()
    for cat in sorted(threads):
        th = sorted(threads[cat], key=h)
        test_threads.update(th[:round(len(th) * a.test_frac)])
    for t in texts:
        if t['lang'] == 'tyv':
            t['split'] = 'test' if (t['group'], t['post_id']) in test_threads else 'dev'

    with open(os.path.join(out, 'corpus.jsonl'), 'w', encoding='utf-8') as f:
        for t in texts:
            f.write(json.dumps(t, ensure_ascii=False) + '\n')

    table = Counter((t['category'], t['kind'], t['lang'], t['split']) for t in texts)
    summary = {
        'analyzer': a.analyzer, 'repo_commit': git_rev(), 'seed': a.seed,
        'test_frac': a.test_frac, 'counts': dict(stats),
        'by_category_kind_lang_split': {'|'.join(map(str, k)): v for k, v in sorted(table.items(), key=str)},
    }
    with open(os.path.join(out, 'prepare_stats.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
