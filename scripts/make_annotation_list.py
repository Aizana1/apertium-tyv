#!/usr/bin/env python3
"""Frequency list of uncovered words (dev split) for manual annotation.

Words are grouped case-insensitively (Дыр + дыр); the most frequent
spelling is shown. Words that were glued by the tokenizer ("кижи дыр" ->
"кижи-дыр", "ажы- тол" -> "ажы-тол") get rows of their own, with the
original spelling in `written_as`.

Two annotation dimensions (see notes/annotation_guidelines.md):
  category     what is wrong with the spelling (correct, keyboard_error, ...)
  norm_status  whether the analyzer knows the normative form
               (known / lexicon_gap / morph_gap); `known` is filled
               automatically by scripts/fill_norm_status.py

A random sample of rows is marked for a second annotator (IAA) and written
to a separate file without hints, frequencies and answers.

The output contains contexts from people's messages: write it OUTSIDE git.

Usage:
  .venv/bin/python scripts/make_annotation_list.py --data ../apertium-tyv-data/corpus.jsonl \
      --analyzer tyv.automorf.hfst --top 500 --iaa 100 \
      --out ../apertium-tyv-data/annotation_top500.csv \
      --iaa-out ../apertium-tyv-data/annotation_iaa100.csv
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

CATEGORIES = ['correct', 'keyboard_error', 'hyphen_spacing', 'typo', 'abbr_sms',
              'layout_hyphen', 'russian', 'proper_name']
NORM_STATUS = ['known', 'lexicon_gap', 'morph_gap']

VOWELS = set('аеёиоуыэюяөүАЕЁИОУЫЭЮЯӨҮ')
# pymorphy3 grammemes for names, surnames, patronymics, place names
NAME_TAGS = {'Name', 'Surn', 'Patr', 'Geox'}

# Contexts are taken preferably from official posts (least personal)
SOURCE_PREF = {('OfficialMedia', 'post'): 0, ('CommunityMedia', 'post'): 1,
               ('OfficialMedia', 'comment'): 2, ('CommunityMedia', 'comment'): 3}

_EMAIL = re.compile(r'\S+@\S+')
_NUM = re.compile(r'\d[\d\s()+-]{4,}\d')
_SENT_END = set('.!?…:\n')
_SKIP_BACK = set(' \t«»"“”„()—–-\'')


def anonymise(s):
    s = _EMAIL.sub('<email>', s)
    return _NUM.sub('<num>', s)


def sentence_initial(text, start):
    i = start - 1
    while i >= 0 and text[i] in _SKIP_BACK:
        i -= 1
    return i < 0 or text[i] in _SENT_END


def context(text, start, tok, shown, width=60):
    """Window around text[start:start+len(tok)], the word shown as [shown]."""
    i = start
    a, b = max(0, i - width), min(len(text), i + len(tok) + width)
    a = text.rfind(' ', 0, a) + 1 if a > 0 else 0
    b2 = text.find(' ', b)
    b = len(text) if b2 < 0 else b2
    s = text[a:i] + f'[{shown}]' + text[i + len(tok):b]
    return ('…' if a > 0 else '') + anonymise(s) + ('…' if b < len(text) else '')


class WordStats:
    def __init__(self):
        self.spell = Counter()
        self.written = Counter()       # original spelling of glued tokens
        self.cat = Counter()           # OfficialMedia / CommunityMedia
        self.slice = Counter()         # "category kind"
        self.noninitial = 0
        self.noninitial_cap = 0
        self.occ = []                  # (source preference, text id, start, surface, shown)

    @property
    def n(self):
        return sum(self.spell.values())


def hint(tok, w, glued, an, ru):
    """Spelling-category hint (with '?'). Several hints joined by '+'."""
    low = tok.lower()
    cat, _ = tyvcov.uncovered_category(tok, an)
    keyboard = cat in ('keyboard_ou', 'keyboard_n', 'alt_letters')
    if glued == 'layout_hyphen':
        return 'layout_hyphen?'
    if glued == 'hyphen_spacing':
        return 'hyphen_spacing?+keyboard_error?' if keyboard else 'hyphen_spacing?'
    if low in tyvcov.SEP_PARTICLES:  # a particle left alone (after a comma, at the start)
        return 'hyphen_spacing?'
    if low in tyvcov.RU_FUNCTION_WORDS:
        return 'russian?'
    if cat == 'abbr_affix' or (len(tok) >= 2 and tok.replace('-', '').isupper()) \
            or not any(c in VOWELS for c in low):
        return 'abbr_sms?'
    russian = ru.is_russian(tok)
    capitalised = tok[:1].isupper()
    if (w.noninitial >= 5 and w.noninitial_cap >= 0.8 * w.noninitial) or \
            (capitalised and russian and NAME_TAGS & set(ru.m.parse(low)[0].tag.grammemes)):
        return 'proper_name?'  # a misspelled name: proper_name + normative_form
    if keyboard and russian:
        return 'keyboard_error?|russian?'
    if keyboard:
        return 'keyboard_error?'
    if russian:
        return 'russian?'
    if cat == 'mixed_alphabet':
        return 'typo?'
    return 'correct?'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True)
    ap.add_argument('--analyzer', default='tyv.automorf.hfst')
    ap.add_argument('--top', type=int, default=500)
    ap.add_argument('--iaa', type=int, default=100, help='rows sampled for a second annotator')
    ap.add_argument('--out', required=True)
    ap.add_argument('--iaa-out', required=True)
    ap.add_argument('--seed', type=int, default=42)
    a = ap.parse_args()

    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    for p in (a.out, a.iaa_out):
        if os.path.abspath(p).startswith(repo + os.sep):
            sys.exit('Refusing to write contexts inside the git repository.')

    an = tyvcov.Analyzer(a.analyzer)
    ru = tyvcov.RussianDetector()

    total = Counter()
    words = defaultdict(WordStats)   # (lowercase word, glued kind or '') -> stats
    texts = {}
    with open(a.data, encoding='utf-8') as f:
        for line in f:
            t = json.loads(line)
            if t['lang'] != 'tyv' or t['split'] != 'dev':
                continue
            sl = f"{t['category']} {t['kind']}"
            pref = SOURCE_PREF[(t['category'], t['kind'])]
            marks = defaultdict(list)
            for g, orig, kind in t.get('marks', []):
                marks[g].append((orig, kind))
            text = t['text']
            for m in tyvcov.iter_tokens(text):
                tok = m.group(0)
                total[sl] += 1
                total['all'] += 1
                orig, kind = marks[tok].pop(0) if marks[tok] else (tok, '')
                if an.known(tok):
                    continue
                w = words[(tok.lower(), kind)]
                w.spell[tok] += 1
                if kind:
                    w.written[orig] += 1
                w.cat[t['category']] += 1
                w.slice[sl] += 1
                if not sentence_initial(text, m.start()):
                    w.noninitial += 1
                    w.noninitial_cap += tok[:1].isupper()
                w.occ.append((pref, t['id'], m.start(), tok, orig))
                texts[t['id']] = text

    keys = sorted(words, key=lambda k: (-words[k].n, k))
    rng = random.Random(a.seed)

    # ---- main annotation file
    rows = []
    for rank, k in enumerate(keys[:a.top], 1):
        w = words[k]
        spell = w.spell.most_common()
        tok = spell[0][0]
        _, sug = tyvcov.uncovered_category(tok, an)
        if k[1] == 'hyphen_spacing' and not sug:
            sug = tok  # the glued form itself is the normative spelling candidate
        best = min(o[0] for o in w.occ)
        _, tid, start, surf, shown = rng.choice([o for o in w.occ if o[0] == best])
        rows.append({
            'rank': rank, 'word': tok,
            'written_as': ', '.join(f'{s} ({c})' for s, c in w.written.most_common(3)),
            'other_spellings': ', '.join(f'{s} ({c})' for s, c in spell[1:4]),
            'freq': w.n, 'freq_official': w.cat['OfficialMedia'],
            'freq_community': w.cat['CommunityMedia'],
            'pct_of_dev_tokens': f"{100 * w.n / total['all']:.3f}",
            'hint': hint(tok, w, k[1], an, ru), 'suggested_form': sug,
            'example': context(texts[tid], start, surf, shown),
            'iaa_sample': '',
            'category': '', 'normative_form': '', 'norm_status': '', 'comment': '',
        })

    # ---- IAA sample: random rows, shuffled order, no hints, no answers
    iaa_rng = random.Random(a.seed + 1)
    sample = iaa_rng.sample(range(len(rows)), min(a.iaa, len(rows)))
    for n, i in enumerate(sample, 1):
        rows[i]['iaa_sample'] = f'I{n:03d}'

    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(a.iaa_out, 'w', encoding='utf-8-sig', newline='') as f:
        fields = ['iaa_id', 'word', 'written_as', 'other_spellings', 'example',
                  'category', 'normative_form', 'norm_status', 'comment']
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for i in sample:
            r = rows[i]
            written = ', '.join(s.rsplit(' (', 1)[0] for s in r['written_as'].split(', ')) if r['written_as'] else ''
            w.writerow({'iaa_id': r['iaa_sample'], 'word': r['word'], 'written_as': written,
                        'other_spellings': ', '.join(s.rsplit(' (', 1)[0] for s in r['other_spellings'].split(', ')) if r['other_spellings'] else '',
                        'example': r['example'],
                        'category': '', 'normative_form': '', 'norm_status': '', 'comment': ''})
    print(f'wrote {len(rows)} rows to {a.out}')
    print(f'wrote {len(sample)} rows to {a.iaa_out}')
    print('category: ' + ', '.join(CATEGORIES))
    print('norm_status: ' + ', '.join(NORM_STATUS))
    print('hints in top-{}: {}\n'.format(a.top, Counter(r['hint'] for r in rows).most_common()))

    # ---- Zipf: coverage points if the top-N words were covered
    hints = {}

    def lexical(k):
        if k not in hints:
            w = words[k]
            hints[k] = hint(w.spell.most_common(1)[0][0], w, k[1], an, ru)
        return hints[k] in ('correct?', 'proper_name?', 'abbr_sms?', 'typo?')

    def gain(slice_, n, only=None):
        s = 0
        for k in keys[:n]:
            if only and not only(k):
                continue
            s += words[k].n if slice_ == 'all' else words[k].slice[slice_]
        return 100 * s / total[slice_]

    slices = ['all', 'CommunityMedia comment', 'OfficialMedia post']
    print('Gain in coverage (pp) if the top N uncovered words become covered')
    print('| N | ' + ' | '.join(f'{s}: all words' for s in slices) + ' | ' +
          ' | '.join(f'{s}: correct?/proper/abbr/typo' for s in slices) + ' |')
    print('|---' * (1 + 2 * len(slices)) + '|')
    for n in (10, 50, 100, 500, 1000, 5000):
        cells = [f'{gain(s, n):.1f}' for s in slices] + [f'{gain(s, n, lexical):.1f}' for s in slices]
        print(f'| {n} | ' + ' | '.join(cells) + ' |')
    uncovered = sum(w.n for w in words.values())
    print(f"\nCoverage on dev: {100 - 100 * uncovered / total['all']:.1f}%, "
          f'{len(keys):,} different uncovered words (ignoring case)')


if __name__ == '__main__':
    main()
