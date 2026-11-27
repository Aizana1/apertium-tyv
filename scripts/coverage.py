#!/usr/bin/env python3
"""Measure analyzer coverage on the prepared corpus.

Coverage = share of tokens with at least one analysis (strict analyzer).
Also reported without Russian words, and the share of each category of
uncovered tokens (see tyvcov.uncovered_category).

Only Tuvan texts (lang == tyv) are measured. The test split is locked:
pass --allow-test only for the baseline and the final evaluation.

Usage:
  .venv/bin/python scripts/coverage.py --data ../apertium-tyv-data/corpus.jsonl \
      --split dev --analyzer tyv.automorf.hfst [--out report.md] [--unknown-out unk.tsv]
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tyvcov  # noqa: E402

CAT_SHORT = {'mixed_alphabet': 'mixed', 'alt_letters': 'alt', 'abbr_affix': 'abbr',
             'keyboard_ou': 'о/у', 'keyboard_n': 'н/нг*', 'other': 'other'}


class Acc:
    def __init__(self):
        self.texts = 0
        self.tok = self.cov = 0
        self.cov_parts = 0  # hyphenated token counted if all parts are known
        self.glued = 0      # tokens glued from "X- Y" / "X дыр" (hyphen_spacing)
        self.tok_noru = self.cov_noru = 0
        self.cat = Counter()

    def row(self, name):
        pct = lambda a, b: f'{100 * a / b:.1f}' if b else '–'
        cells = [name, f'{self.texts:,}', f'{self.tok:,}', pct(self.cov, self.tok),
                 pct(self.cov_noru, self.tok_noru), pct(self.cov_parts, self.tok),
                 pct(self.glued, self.tok)]
        cells += [pct(self.cat[c], self.tok) for c in tyvcov.CATEGORIES]
        return '| ' + ' | '.join(cells) + ' |'


def header(first):
    cols = [first, 'texts', 'tokens', 'cov %', 'cov без рус. %', 'cov по частям %', 'склеено %'] + \
           [CAT_SHORT[c] + ' %' for c in tyvcov.CATEGORIES]
    return '| ' + ' | '.join(cols) + ' |\n|' + '---|' * len(cols)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True)
    ap.add_argument('--split', choices=['dev', 'test', 'all'], default='dev')
    ap.add_argument('--allow-test', action='store_true')
    ap.add_argument('--analyzer', default='tyv.automorf.hfst')
    ap.add_argument('--category', help='only this category (OfficialMedia/CommunityMedia)')
    ap.add_argument('--kind', help='only post or comment')
    ap.add_argument('--out', help='write the markdown report here too')
    ap.add_argument('--unknown-out', help='TSV of uncovered tokens with frequencies')
    a = ap.parse_args()

    if a.split in ('test', 'all') and not a.allow_test:
        sys.exit('The test split is locked until step 7; add --allow-test if this is intended.')

    an = tyvcov.Analyzer(a.analyzer)
    ru = tyvcov.RussianDetector()

    total = Acc()
    by = {k: defaultdict(Acc) for k in ('category × kind', 'group', 'year')}
    unk = defaultdict(lambda: Counter())  # token -> Counter(category->count)

    with open(a.data, encoding='utf-8') as f:
        for line in f:
            t = json.loads(line)
            if t['lang'] != 'tyv':
                continue
            if a.split != 'all' and t['split'] != a.split:
                continue
            if a.category and t['category'] != a.category:
                continue
            if a.kind and t['kind'] != a.kind:
                continue
            accs = [total, by['category × kind'][f"{t['category']} {t['kind']}"],
                    by['group'][t['group']], by['year'][str(t['year'])]]
            for acc in accs:
                acc.texts += 1
            glued = Counter(g for g, _, kind in t.get('marks', []) if kind == 'hyphen_spacing')
            for tok in tyvcov.tokenize(t['text']):
                is_glued = glued[tok] > 0
                if is_glued:
                    glued[tok] -= 1
                covered = an.known(tok)
                is_ru = ru.is_russian(tok) and not covered
                cat = None if covered else tyvcov.uncovered_category(tok, an)[0]
                parts = covered or ('-' in tok and all(an.known(p) for p in tok.split('-')))
                for acc in accs:
                    acc.tok += 1
                    acc.cov += covered
                    acc.cov_parts += parts
                    acc.glued += is_glued
                    if not is_ru:
                        acc.tok_noru += 1
                        acc.cov_noru += covered
                    if cat:
                        acc.cat[cat] += 1
                if not covered:
                    unk[tok][t['category']] += 1

    lines = [f'# Coverage: split={a.split}, analyzer={a.analyzer}',
             '', f'Data: {a.data}' + (f', category={a.category}' if a.category else '') +
             (f', kind={a.kind}' if a.kind else ''), '',
             'Категории непокрытых токенов даны в % от всех токенов среза. '
             '«н/нг*» — верхняя оценка (бывают ложные совпадения, напр. диин→дииң). '
             '«склеено» — токены, склеенные из «X- Y» или «X дыр/ла/даа» (hyphen_spacing; ошибка написания, '
             'даже если склеенное слово покрыто). '
             '«cov по частям» — слово через дефис считается покрытым, если покрыта каждая часть '
             '(для сравнения с замером через lt-proc; основной показатель — cov).', '',
             header('срез'), total.row('**всего**')]
    for name, d in by.items():
        lines += ['', f'## По срезу: {name}', '', header(name)]
        keys = sorted(d, key=lambda k: (-d[k].tok, k)) if name == 'group' else sorted(d)
        lines += [d[k].row(k) for k in keys]
    report = '\n'.join(lines) + '\n'
    print(report)
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as f:
            f.write(report)

    if a.unknown_out:
        with open(a.unknown_out, 'w', encoding='utf-8') as f:
            f.write('token\tfreq\tfreq_official\tfreq_community\tcategory\tsuggested\n')
            for tok, c in sorted(unk.items(), key=lambda kv: (-sum(kv[1].values()), kv[0])):
                cat, sug = tyvcov.uncovered_category(tok, an)
                f.write(f"{tok}\t{sum(c.values())}\t{c['OfficialMedia']}\t{c['CommunityMedia']}\t{cat}\t{sug}\n")


if __name__ == '__main__':
    main()
