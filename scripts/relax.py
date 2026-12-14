#!/usr/bin/env python3
"""Relaxed mode (step 6): for every word of a text say whether it is
normative, an error (+ correction and type), Russian, or unknown.

Errors recognised:
  hyphen_spacing  a particle written separately ("кижи дыр"), "X- Y", and
                  solid -ып-тыр (бериптир -> берип-тир, guidelines rule 13)
  keyboard_error  о у н/нг for ө ү ң, look-alike letters (dev/relax.regex)
  typo            the closed list dev/typos.tsv, plus --typos FILE
Types are joined with '+' in the order of the annotation guidelines.
"-п тур" written separately is not marked: it is ambiguous (§444 / §436).

The strict analyzer is not changed: a word it knows is normative, except
solid -ып-тыр, which it accepts through V-DER <perf> + aorist.

  make relax    # builds .deps/relax.hfst
  echo "Бо чуве дыр" | .venv/bin/python scripts/relax.py
  .venv/bin/python scripts/relax.py --eval ../apertium-tyv-data/annotation_top500.csv
"""
import argparse
import os
import re
import sys
from functools import lru_cache

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hfst  # noqa: E402
import tyvcov  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
ORDER = ['hyphen_spacing', 'keyboard_error', 'typo']
# solid -ып-тыр: бериптир, көрүптүр мен, чоруптурлар
SOLID = re.compile(r'^(.+[ыиуү]п)(т[ыиуү]р(?:л[ае]р)?)$', re.I)


def read_typos(path):
    out = {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.strip() and not line.startswith('#'):
                a, b = line.rstrip('\n').split('\t')[:2]
                out[a.lower()] = b
    return out


class Relaxed:
    def __init__(self, analyzer, relax, typos=()):
        self.an = tyvcov.Analyzer(analyzer)
        self.ru = tyvcov.RussianDetector()
        r = tyvcov._read(relax)
        r.compose(self.an._surface)
        r.minimize()
        r.convert(hfst.ImplementationType.HFST_OLW_TYPE)
        self.fst = r
        self.typos = {}
        for p in (os.path.join(ROOT, 'dev', 'typos.tsv'), *typos):
            self.typos.update(read_typos(p))

    @lru_cache(maxsize=None)
    def _whole(self, tok):
        """[(cost, normative form)] with the fewest letter changes."""
        best = {}
        for v in tyvcov.case_variants(tok):
            for form, w in self.fst.lookup(v):
                best[form] = min(w, best.get(form, 1e9))
        if not best:
            return ()
        m = min(best.values())
        return tuple(sorted((w, f) for f, w in best.items() if w == m))

    @lru_cache(maxsize=None)
    def keyboard(self, tok):
        """Corrections of tok, whole or piece by piece (кижинин-даа)."""
        if tok.lower() in tyvcov.NOT_KEYBOARD:
            return ()
        found = list(self._whole(tok))
        if not found and '-' in tok.strip('-'):
            for p in self.an._pieces(tok):
                if len(p) < 2:
                    continue
                combos = [(0, '')]
                for x in p:
                    opts = ((0, x),) if self.an.known_whole(x) else self._whole(x)
                    combos = [(c + w, s + f) for c, s in combos for w, f in opts][:20]
                found += [c for c in combos if c[0] > 0]
        if not found:
            return ()
        m = min(w for w, _ in found)
        return tuple(dict.fromkeys(f for w, f in found if w == m))

    @lru_cache(maxsize=None)
    def check(self, tok):
        """(status, corrections, types) of one token, spacing aside."""
        an = self.an
        if tok.lower() in self.typos:
            return 'error', (self.typos[tok.lower()],), ('typo',)
        m = SOLID.match(tok)
        known = an.known(tok)
        if m and (not known or all('<perf>' in a for a in an.analyses(tok))):
            stem, tyr = m.groups()
            if an.known(stem + '-' + tyr):
                return 'error', (stem + '-' + tyr,), ('hyphen_spacing',)
            if not known:
                # коруптур -> көрүп-түр: the particle follows the new stem vowel
                k = tuple(f + '-' + tyr[0] + f[-2].lower() + tyr[2:] for f in self.keyboard(stem)
                          if f[-2].lower() in 'ыиуү')
                if k:
                    return 'error', k, ('hyphen_spacing', 'keyboard_error')
        if known:
            return 'norm', (), ()
        if self.ru.is_russian(tok):
            return 'russian', (), ()
        k = self.keyboard(tok)
        if k:
            return 'error', k, ('keyboard_error',)
        return 'unknown', (), ()

    def text(self, text):
        """Yield (written, status, corrections, types) for a raw text."""
        glued, marks, _ = tyvcov.fix_hyphen_spacing(text, lambda w: self.an.known(w) or self.ru.is_russian(w))
        left = {}
        for g, orig, kind in marks:
            left.setdefault(g, []).append((orig, kind))
        for tok in tyvcov.tokenize(glued):
            st, corr, types = self.check(tok)
            if left.get(tok):
                orig, kind = left[tok].pop(0)
                if kind == 'hyphen_spacing' and st in ('norm', 'error'):
                    corr = corr or (tok,)
                    types = [t for t in ORDER if t in types or t == 'hyphen_spacing']
                    st = 'error'
                yield orig, st, corr, types
            else:
                yield tok, st, corr, types


def evaluate(rx, path):
    """Agreement with the author's labels in annotation_top500.csv."""
    _, rows, _ = tyvcov.read_csv(path)
    from collections import Counter
    conf, right, wrong = Counter(), Counter(), []
    for r in rows:
        gold = r['category'].split('+')
        st, corr, types = rx.check(r['word'])
        conf[('error: ' + '+'.join(types) if st == 'error' else st, gold[0])] += int(1)
        if 'keyboard_error' in gold and r['normative_form']:
            norm = {x.strip().lower() for x in r['normative_form'].split('|')}
            got = [c.lower() for c in corr]
            k = ('first' if got and got[0] in norm else 'listed' if norm & set(got)
                 else 'wrong' if got else 'none')
            right[k] += 1
            if k != 'first':
                wrong.append((r['word'], r['normative_form'], '|'.join(got) or st))
    for (a, b), n in sorted(conf.items(), key=lambda x: (x[0][1], -x[1])):
        print(f'{b:16} -> {a:24} {n}')
    print('keyboard errors, correction:', dict(right))
    for w in wrong:
        print('  ', *w)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--analyzer', default=os.path.join(ROOT, 'tyv.automorf.hfst'))
    ap.add_argument('--relax', default=os.path.join(ROOT, '.deps', 'relax.hfst'))
    ap.add_argument('--typos', action='append', default=[], help='extra TSV: form, normative form')
    ap.add_argument('--eval', metavar='CSV', help='compare with annotation_top500.csv')
    a = ap.parse_args()
    rx = Relaxed(a.analyzer, a.relax, a.typos)
    if a.eval:
        return evaluate(rx, a.eval)
    for line in sys.stdin:
        for w, st, corr, types in rx.text(line.rstrip('\n')):
            print(w, st, '|'.join(corr), '+'.join(types), sep='\t')


if __name__ == '__main__':
    main()
