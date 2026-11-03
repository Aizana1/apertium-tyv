#!/usr/bin/env python3
"""Frequency list of uncovered words (dev split) for manual annotation.

Words are grouped case-insensitively (Дыр + дыр); the most frequent
spelling is shown. For each word: automatic category, suggested normative
form, frequencies, one anonymised context and empty columns for the
annotator. Also prints how many coverage points the top-N words are worth.

The output contains contexts from people's messages: write it OUTSIDE git.

Usage:
  .venv/bin/python scripts/make_annotation_list.py --data ../apertium-tyv-data/corpus.jsonl \
      --analyzer tyv.automorf.hfst --top 1000 --out ../apertium-tyv-data/annotation_top1000.csv
"""
import argparse
import csv
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tyvcov  # noqa: E402

# Particles that the norm writes with a hyphen (дыр, ла, даа and their
# harmony variants). Only a suggestion for the annotator.
PARTICLES = set('дыр дир дур дүр тыр тир тур түр ла ле даа дээ таа тээ'.split())

ANNOTATION_CATEGORIES = 'lexicon_gap / morph_gap / keyboard_error / particle_spacing / other'

# Contexts are taken preferably from official posts (least personal)
SOURCE_PREF = {('OfficialMedia', 'post'): 0, ('CommunityMedia', 'post'): 1,
               ('OfficialMedia', 'comment'): 2, ('CommunityMedia', 'comment'): 3}

_EMAIL = re.compile(r'\S+@\S+')
_NUM = re.compile(r'\d[\d\s()+-]{4,}\d')


def anonymise(s):
    s = _EMAIL.sub('<email>', s)
    return _NUM.sub('<num>', s)


def context(text, tok, width=60):
    i = tyvcov.find_token(text, tok)
    if i < 0:
        return ''
    a, b = max(0, i - width), min(len(text), i + len(tok) + width)
    a = text.rfind(' ', 0, a) + 1 if a > 0 else 0
    b2 = text.find(' ', b)
    b = len(text) if b2 < 0 else b2
    s = text[a:i] + f'[{tok}]' + text[i + len(tok):b]
    return ('…' if a > 0 else '') + anonymise(s) + ('…' if b < len(text) else '')


def auto_category(tok, cat, is_ru):
    if tok.lower() in PARTICLES:
        return 'particle_spacing?'
    if is_ru:
        return 'russian?'
    if cat in ('keyboard_ou', 'keyboard_n', 'alt_letters'):
        return 'keyboard_error?'
    return cat


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True)
    ap.add_argument('--analyzer', default='tyv.automorf.hfst')
    ap.add_argument('--top', type=int, default=1000)
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=42)
    a = ap.parse_args()

    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    if os.path.abspath(a.out).startswith(repo + os.sep):
        sys.exit('Refusing to write contexts inside the git repository.')

    an = tyvcov.Analyzer(a.analyzer)
    ru = tyvcov.RussianDetector()

    total = Counter()                # slice -> tokens
    freq = defaultdict(Counter)      # key -> Counter(spelling)
    fcat = defaultdict(Counter)      # key -> Counter(category)
    fkind = defaultdict(Counter)     # key -> Counter(category kind slice)
    occ = defaultdict(list)          # key -> [(pref, text_id)]
    texts = {}
    with open(a.data, encoding='utf-8') as f:
        for line in f:
            t = json.loads(line)
            if t['lang'] != 'tyv' or t['split'] != 'dev':
                continue
            sl = f"{t['category']} {t['kind']}"
            pref = SOURCE_PREF[(t['category'], t['kind'])]
            for tok in tyvcov.tokenize(t['text']):
                total[sl] += 1
                total['all'] += 1
                if an.known(tok):
                    continue
                k = tok.lower()
                freq[k][tok] += 1
                fcat[k][t['category']] += 1
                fkind[k][sl] += 1
                occ[k].append((pref, t['id'], tok))
                texts[t['id']] = t['text']

    keys = sorted(freq, key=lambda k: (-sum(freq[k].values()), k))
    rng = random.Random(a.seed)

    # ---- annotation CSV
    rows = []
    for rank, k in enumerate(keys[:a.top], 1):
        spell = freq[k].most_common()
        tok = spell[0][0]
        n = sum(freq[k].values())
        cat, sug = tyvcov.uncovered_category(tok, an)
        best = min(p for p, _, _ in occ[k])
        _, tid, surf = rng.choice([o for o in occ[k] if o[0] == best])
        rows.append({
            'rank': rank, 'word': tok,
            'other_spellings': ', '.join(f'{s} ({c})' for s, c in spell[1:4]),
            'freq': n, 'freq_official': fcat[k]['OfficialMedia'],
            'freq_community': fcat[k]['CommunityMedia'],
            'pct_of_dev_tokens': f"{100 * n / total['all']:.3f}",
            'russian_word': 'yes' if ru.is_russian(tok) else '',
            'auto_category': auto_category(tok, cat, ru.is_russian(tok)), 'suggested_form': sug,
            'example': context(texts[tid], surf),
            'category': '', 'normative_form': '', 'comment': '',
        })
    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f'wrote {len(rows)} rows to {a.out}')
    print(f'category values: {ANNOTATION_CATEGORIES}\n')

    # ---- Zipf: coverage points if the top-N words were covered
    def gain(slice_, n, only=None):
        s = 0
        for k in keys[:n]:
            if only and not only(k):
                continue
            s += fkind[k][slice_] if slice_ != 'all' else sum(freq[k].values())
        return 100 * s / total[slice_]

    def lexical(k):
        tok = freq[k].most_common(1)[0][0]
        cat, _ = tyvcov.uncovered_category(tok, an)
        return (cat in ('other', 'abbr_affix', 'mixed_alphabet')
                and k not in PARTICLES and not ru.is_russian(tok))

    slices = ['all', 'CommunityMedia comment', 'OfficialMedia post']
    print('Прирост покрытия (п.п.), если покрыть топ-N непокрытых слов')
    print('| N | ' + ' | '.join(f'{s}: все' for s in slices) + ' | ' +
          ' | '.join(f'{s}: только other/abbr, без рус. и частиц' for s in slices) + ' |')
    print('|---' * (1 + 2 * len(slices)) + '|')
    for n in (10, 50, 100, 500, 1000, 5000):
        cells = [f'{gain(s, n):.1f}' for s in slices] + [f'{gain(s, n, lexical):.1f}' for s in slices]
        print(f'| {n} | ' + ' | '.join(cells) + ' |')
    print(f"\nВсего непокрыто на dev: {100 - 100 * sum(sum(c.values()) for c in freq.values()) / total['all']:.1f}% покрытие, "
          f'{len(keys):,} разных слов (без учёта регистра)')
    print('Распределение топ-{}: '.format(a.top) + str(Counter(r['auto_category'] for r in rows).most_common()))


if __name__ == '__main__':
    main()
