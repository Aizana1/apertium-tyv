#!/usr/bin/env python3
"""Annotate the gold standard (step 3a) without writing tags by hand.

  make    write a local HTML page: for every unit the analyses are described
          in plain Russian, the annotator ticks the right ones
  import  put the answers (JSON saved by the page) into the CSV

The options are the union of the analyses of the original (038f717) and the
current analyzer, unmarked, so that neither is favoured. Nothing is ticked in
advance. The page contains people's messages: write it OUTSIDE git, do not
publish it. It works offline and sends nothing anywhere.

  .venv/bin/python scripts/gold_page.py make ../apertium-tyv-data/gold_test400.csv \\
      --out ../apertium-tyv-data/gold_page.html
  .venv/bin/python scripts/gold_page.py import ../apertium-tyv-data/gold_test400.csv answers.json
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gold  # noqa: E402
import relax  # noqa: E402
import tyvcov  # noqa: E402

ROOT = relax.ROOT
BINS = [os.path.join(ROOT, '..', 'apertium-tyv-038f717', 'tyv.automorf.bin'),
        os.path.join(ROOT, 'tyv.automorf.bin')]

POS = {'n': 'существительное', 'adj': 'прилагательное', 'adv': 'наречие', 'num': 'числительное',
       'post': 'послелог', 'det': 'определитель (перед сущ.)', 'cnjcoo': 'союз', 'mod': 'частица',
       'emph': 'усилительная частица', 'abbr': 'сокращение', 'ij': 'междометие', 'qst': 'вопросительная частица',
       'v': 'глагол', 'vaux': 'вспомогательный глагол', 'prn': 'местоимение', 'np': 'имя собственное'}
FEAT = {
    'nom': 'именительный (без окончания)', 'gen': 'родительный (-ның)', 'dat': 'дательный (-га)',
    'acc': 'винительный (-ны)', 'loc': 'местный (-да)', 'abl': 'исходный (-дан)', 'all': 'направительный (-че)',
    'attr': 'определение перед другим сущ.', 'pl': 'мн. ч.', 'subst': 'в роли существительного',
    'advl': 'в роли наречия',
    'px1sg': '«мой»', 'px2sg': '«твой»', 'px3sp': '«его / её / их»', 'px1pl': '«наш»', 'px2pl': '«ваш»',
    'pers': 'личное', 'dem': 'указательное', 'itg': 'вопросительное', 'qnt': 'количественное', 'def': 'определённое',
    'ref': 'возвратное', 'ord': 'порядковое',
    'ant': 'личное имя', 'cog': 'фамилия', 'pat': 'отчество', 'top': 'географическое название',
    'm': 'мужское', 'f': 'женское', 'mf': 'муж. или жен.',
    'neg': 'отрицание', 'coop': 'совместный залог (-ыш-)', 'perf': 'завершённость (-ыпт-)',
    'evid': '«оказывается» (-дыр)',
    'aor': 'сказуемое, наст.-буд. время (-ар/-ыр)', 'past': 'сказуемое, прош. время (-ган)',
    'ifi': 'сказуемое, прош. время на -ды', 'imp': 'повеление', 'opt': 'желание (-гай)',
    'gpr_aor': 'определение перед сущ. (-ар/-ыр: «который делает»)',
    'gpr_past': 'определение перед сущ. (-ган: «который сделал»)',
    'ger_aor': 'название действия (-ар/-ыр: «делание, то, что делает»)',
    'ger_past': 'название действия (-ган: «то, что сделал»)',
    'ger_perf': 'название завершённого действия (-ыпкан)',
    'prc_aor': 'форма на -ар/-ыр при вспомогательном глаголе',
    'prc_perf': 'форма на -ып при вспомогательном глаголе (барып тур)',
    'prc_impf': 'форма на -а/-й при вспомогательном глаголе',
    'prc_cond': 'форма на -за при вспомогательном слове',
    'gna_perf': 'деепричастие на -ып: «сделав, …» + другое действие',
    'gna_past': 'деепричастие на -гаш: «сделав, после того как»',
    'gna_cond': 'условие на -за: «если»'}


def describe(a):
    """Plain Russian description of one analysis."""
    main, *cl = a.split('+')
    lemma, tags = main.split('<', 1)[0], re.findall(r'<([^>]+)>', main)
    out, pos = [], tags[0] if tags else ''
    head = POS.get(pos, pos)
    nums = {'sg': 'ед. ч.', 'pl': 'мн. ч.'}
    for k, t in enumerate(tags[1:], 1):
        if t in ('tv', 'iv', 'TD'):
            continue
        if t in ('p1', 'p2', 'p3'):
            out.append({'p1': '1-е лицо', 'p2': '2-е лицо', 'p3': '3-е лицо'}[t])
        elif t in nums:
            out.append(nums[t])
        elif t == 'nom' and pos in ('v', 'vaux'):
            continue
        else:
            out.append(FEAT.get(t, t))
    if pos == 'cop':  # separate -дыр after a noun
        out = [x for x in out if not x.startswith('сказуемое')]
        head = 'частица-связка «это … / является …»'
    s = f'{head}' + (': ' + ', '.join(out) if out else '')
    for c in cl:
        if c.startswith('э<cop>'):
            ev = ' («оказывается»)' if '<evid>' in c else ''
            who = {'p1': ', 1-е лицо', 'p2': ', 2-е лицо'}.get((re.findall(r'<(p\d)>', c) or [''])[0], '')
            pl = ', мн. ч.' if c.endswith('<pl>') else ''
            s += f' → СКАЗУЕМОЕ: «это … / является …»{ev}{who}{pl}'
        elif '<qst>' in c:
            s += ' + вопросительная частица'
        else:
            s += ' + ' + c
    return lemma, s


def make(a):
    _, rows, _ = tyvcov.read_csv(a.file)
    rx = relax.Relaxed(os.path.join(ROOT, 'tyv.automorf.hfst'), os.path.join(ROOT, '.deps', 'relax.hfst'))
    items = []
    for r in rows:
        w, it = r['surface'], r['intended_form'].strip()
        forms = [w] + ([it] if it else [])
        st, c, _ = rx.check(w)
        cand = list(c) if st == 'error' else [x for _, x in rx._whole(w)]
        if w.lower() in tyvcov.SEP_PARTICLES:
            cand.insert(0, '-' + w.lower())
        for x in cand[:4]:
            if x.lower() not in [y.lower() for y in forms]:
                forms.append(x)
        items.append({'id': r['gold_id'], 'w': w, 'ctx': r['context'], 'it': it, 'forms': forms, 'c': r['comment']})
    allf = sorted({x for it in items for x in it['forms']})
    an, multi = {x: [] for x in allf}, set()
    for b in BINS:
        for x, lus in zip(allf, gold.lt_proc(b, allf)):
            if len(lus) != 1:
                multi.add(x)
                continue
            for s in lus[0][1]:
                s = gold.norm_analysis(s)
                if not s.startswith('*') and s not in an[x]:
                    an[x].append(s)
    for it in items:
        w = it['w']
        # The spelling must be confirmed where an error is possible; elsewhere
        # the first pass of the annotator is kept.
        if it['it']:
            it['pre'] = it['it'] if an[it['it']] and len(it['it']) <= len(w) + 2 else None
        else:
            st = rx.check(w)[0]
            it['pre'] = None if st in ('error', 'unknown') or w.lower() in tyvcov.SEP_PARTICLES else w
    data = {'items': items, 'an': {x: [(s, *describe(s)) for s in v] for x, v in an.items()}}
    js = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
    with open(os.path.join(ROOT, 'scripts', 'gold_page.html'), encoding='utf-8') as f:
        page = f.read().replace('/*DATA*/null', js)
    if os.path.abspath(a.out).startswith(ROOT + os.sep):
        sys.exit('--out must be outside the git repository.')
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write(page)
    print(f"{len(items)} units, spelling to confirm: {sum(i['pre'] is None for i in items)} -> {a.out}")


def imp(a):
    fields, rows, delim = tyvcov.read_csv(a.file)
    with open(a.answers, encoding='utf-8') as f:
        ans = json.load(f)
    n, todo = 0, []
    for r in rows:
        x = ans.get(r['gold_id'])
        if not x or not x.get('done'):
            continue
        n += 1
        form = (x.get('form') or '').strip()
        r['intended_form'] = '' if form == r['surface'] else form
        r['gold_analyses'] = '*' if x.get('none') else '/'.join(x.get('an') or [])
        note = (x.get('note') or '').strip()
        if note and note not in r['comment']:
            r['comment'] = (r['comment'] + ' | ' if r['comment'] else '') + note
        if not r['gold_analyses']:
            todo.append((r['gold_id'], r['surface'], form, note))
    tyvcov.write_csv(a.file, fields, rows, delim)
    print(f'imported {n} rows; without analyses (tags to be written from the description): {len(todo)}')
    for t in todo:
        print('  ', *t, sep=' | ')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make')
    m.add_argument('file')
    m.add_argument('--out', required=True)
    i = sub.add_parser('import')
    i.add_argument('file')
    i.add_argument('answers')
    a = ap.parse_args()
    (make if a.cmd == 'make' else imp)(a)


if __name__ == '__main__':
    main()
