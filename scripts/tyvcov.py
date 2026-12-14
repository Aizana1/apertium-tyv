"""Shared helpers for corpus preparation and coverage measurement.

Cleaning, tokenisation, Tuvan analyzer lookup, "keyboard" restoration
(о/у/н -> ө/ү/ң) and Russian-word detection. Used by prepare_corpus.py
and coverage.py.
"""
import os
import re
from functools import lru_cache

import hfst

# ---------------------------------------------------------------- cleaning

_CLEAN = [
    (re.compile(r'@id\d+\s*\([^)]*\)'), ' '),        # @id123 (Имя)
    (re.compile(r'\*id\d+(?:\s*\([^)]*\))?'), ' '),   # *id123 (Имя)
    (re.compile(r'https?://\S+|www\.\S+'), ' '),
    (re.compile(r'\b(?:vk\.com|vk\.cc|t\.me|youtu\.be|ok\.ru)/\S*'), ' '),
    (re.compile(r'@[\w.]+'), ' '),                   # @-mentions
    (re.compile(r'#[\w@]+'), ' '),                   # hashtags (not running text)
]
_MENTION = re.compile(r'\[(id|club|public|event)\d+\|([^\]]*)\]')
# Invisible characters inside words: soft hyphen (newspaper layout in Шын
# posts: орду\xadзун\xadга), zero-width (non-)joiners/space, BOM,
# combining acute accent.
_INVISIBLE = re.compile('[\u00ad\u200b\u200c\u200d\u2060\ufeff\u0301]')


def clean(text):
    """Remove user mentions, links, @-mentions and hashtags.

    [id123|Имя] (a person) is removed; [club123|Name] (a community)
    keeps the community name.
    """
    text = _INVISIBLE.sub('', text)
    text = _MENTION.sub(lambda m: ' ' if m.group(1) == 'id' else m.group(2), text)
    for rx, repl in _CLEAN:
        text = rx.sub(repl, text)
    return re.sub(r'\s+', ' ', text).strip()


# ---------------------------------------------------------------- tokens

TYV_LETTERS = set('өүңӨҮҢ')
# Non-standard letters people use instead of ө ү ң
ALT_LETTERS = {'ӊ': 'ң', 'Ӊ': 'Ң', 'ҥ': 'ң', 'Ҥ': 'Ң',
               'ѳ': 'ө', 'Ѳ': 'Ө', 'ɵ': 'ө', 'Ɵ': 'Ө',
               'ұ': 'ү', 'Ұ': 'Ү'}
_L = r'[\u0400-\u04FF\u0275\u019Fa-zA-Z]'
# A number with a hyphenated affix (18-те, 1-ги, 2025-ке) is one token:
# the analyzer handles it (NUM-DIGIT in lexc).
TOKEN_RX = re.compile(rf'\d+(?:-{_L}+)+|{_L}+(?:-{_L}+)*')
_CYR = re.compile(r'[\u0400-\u04FF]')
_LAT = re.compile(r'[a-zA-Z]')
ABBR_AFFIX_RX = re.compile(r'^[А-ЯЁӨҮҢ]{2,}-?[а-яёөүң]+$')


INITIAL_RX = re.compile(r'(?<![\w.])[А-ЯЁӨҮҢ]\.')


def _is_initial(text, m):
    """One capital letter followed by a full stop: initials (Э.Б. Салзынмаа)."""
    tok = m.group(0)
    return len(tok) == 1 and tok.isupper() and text[m.end():m.end() + 1] == '.'


# Single letters and abbreviations of Russian words, excluded from the
# measurement (decision of the author, 2026-12-10; guidelines, rule 11):
# Russian one-letter words and abbreviations (г. = год/город, р. = рубль,
# кв. = квартира, д. = дом, м = метр, т.д., п/п, № 123н, 4б). Tuvan
# abbreviations (ш = шак, ч = чыл, х, др, тр) stay in the measurement.
EXCLUDED_TOKENS = {'и', 'в', 'я', 'у', 'о', 'к',
                   'с', 'р', 'т', 'г', 'кв', 'д', 'м', 'п', 'н', 'б'}


def iter_tokens(text, all_tokens=False):
    """Token matches: Cyrillic words (incl. ө ү ң and alternative letters)
    with internal hyphens, plus number+affix tokens (18-те). Tokens that mix
    Cyrillic and Latin are kept whole (counted as "mixed alphabet"). Pure
    Latin tokens and initials (С.К.) are skipped, and so are EXCLUDED_TOKENS
    unless all_tokens (used for language detection)."""
    for m in TOKEN_RX.finditer(text):
        tok = m.group(0)
        if _CYR.search(tok) and not _is_initial(text, m) and \
                (all_tokens or tok.lower() not in EXCLUDED_TOKENS):
            yield m


def tokenize(text, all_tokens=False):
    return [m.group(0) for m in iter_tokens(text, all_tokens)]


# ---------------------------------------------------------------- decorative fonts

# Letters people use instead of ө/ү/ң: keyboard errors, not decoration.
_SUBSTITUTES = set('ӊӉҥҤѳѲɵƟұҰγΥυθΘꝊꝋ')


def decorative_letters(text):
    """(number, share) of letters inside Cyrillic words that are neither
    Cyrillic, nor basic Latin, nor substitutes for ө/ү/ң: Coptic ⲧ, Greek ά,
    mathematical 𝖆 and other "fancy font" characters."""
    words = [w for w in text.split() if _CYR.search(w)]
    n = sum(1 for w in words for c in w
            if c.isalpha() and not '\u0400' <= c <= '\u04ff'
            and not 'a' <= c.lower() <= 'z' and c not in _SUBSTITUTES)
    return n, n / max(1, sum(len(w) for w in words))


def is_decorative(text):
    """Spam written in decorative fonts ("VK ЛУПА", "2022 чыл… ПАР" chains):
    excluded from the measurement as a whole (decision of the author,
    2026-12-10). The share condition keeps normal texts with one stylised
    heading."""
    n, share = decorative_letters(text)
    return n >= 15 and share >= 0.05


def find_token(text, tok):
    """Position of tok in text as a whole token (not inside a longer word)."""
    for m in iter_tokens(text):
        if m.group(0) == tok:
            return m.start()
    return -1


# ---------------------------------------------------------------- hyphen spacing

# "команда- зы", "ажы- тол": a hyphen glued to a word, then whitespace,
# then a lowercase word.
_BREAK_RX = re.compile(rf'({_L}+(?:-{_L}+)*)-\s+([а-яёөүңӊҥѳɵұ]{_L}*(?:-{_L}+)*)')

# Particles that the norm writes with a hyphen. Written separately
# ("кижи дыр", "ол ла") they are glued to the previous word and marked.
# Deliberately NOT glued (Iskhakov & Palmbakh 1961; decision of the author):
#   тур/түр  "-п тур" separately = present with the auxiliary (§444),
#            "-п-тур" = past narrative (§436): ambiguous, left to the
#            relaxed mode;
#   дээ/тээ  not a variant of -даа (-даа has one form, §502); probably the
#            stretched affirmative particle де (§499);
#   та (particle of uncertainty, written separately, §500), бе, де, аан,
#   ийин, ыйнаан, боор, деп; на/не (as variants of -ла/-ле: mostly Russian).
SEP_PARTICLES = ['дыр', 'дир', 'дур', 'дүр', 'тыр', 'тир',
                 'ла', 'ле', 'даа', 'таа']
NOT_GLUED = ['тур', 'түр', 'дээ', 'тээ', 'та', 'бе', 'де', 'аан', 'ийин',
             'ыйнаан', 'боор', 'деп', 'на', 'не']
assert not set(SEP_PARTICLES) & set(NOT_GLUED)
_PART_RX = re.compile(rf'({_L}+(?:-{_L}+)*)\s+({"|".join(SEP_PARTICLES)})(?![\w-])')

# Private-use marks left inside glued words until the end of the repair:
_M_HYPH = '\ue000'   # "X- Y"  -> "X-Y"  (hyphen_spacing)
_M_JOIN = '\ue001'   # "X- Y"  -> "XY"   (layout_hyphen)
_M_PART = '\ue002'   # "X ла"  -> "X-ла" (hyphen_spacing)
_MARKS = _M_HYPH + _M_JOIN + _M_PART
_LM = rf'[\u0400-\u04FF\u0275\u019Fa-zA-Z{_MARKS}]'
_TOKEN_M_RX = re.compile(rf'{_LM}+(?:-{_LM}+)*')


def _strip_marks(s):
    return s.translate({ord(c): None for c in _MARKS})


def fix_hyphen_spacing(text, known):
    """Glue "X- Y" and "X дыр/ла/ле/даа…" into one word, with a mark.

    "X- Y": XY known to the dictionary (Tuvan analyzer or pymorphy) -> XY,
    marked layout_hyphen (a line break inside a word: "команда- зы");
    otherwise X-Y, marked hyphen_spacing ("ажы- тол", "шагда- ла").
    "X particle" -> X-particle, marked hyphen_spacing.

    Returns (text, marks, stats); marks is a list of
    [glued token, original spelling, type].
    """
    from collections import Counter
    stats = Counter()

    def brk(m):
        x, y = m.group(1), m.group(2)
        if known(_strip_marks(x + y)):
            stats['layout_hyphen'] += 1
            return x + _M_JOIN + y
        stats['hyphen_space'] += 1
        return x + _M_HYPH + '-' + y

    def part(m):
        stats['particle_' + m.group(2)] += 1
        return m.group(1) + _M_PART + '-' + m.group(2)

    for _ in range(4):  # chains: "ажыл- ижи- биле", "кижи ла дыр"
        new = _PART_RX.sub(part, _BREAK_RX.sub(brk, text))
        if new == text:
            break
        text = new

    marks = []
    for m in _TOKEN_M_RX.finditer(text):
        tok = m.group(0)
        if not any(c in _MARKS for c in tok):
            continue
        orig = tok.replace(_M_HYPH + '-', '- ').replace(_M_JOIN, '- ').replace(_M_PART + '-', ' ')
        kind = 'hyphen_spacing' if (_M_HYPH in tok or _M_PART in tok) else 'layout_hyphen'
        marks.append([_strip_marks(tok), orig, kind])
    return _strip_marks(text), marks, stats


def is_mixed(tok):
    return bool(_LAT.search(tok))


def has_alt_letters(tok):
    return any(c in ALT_LETTERS for c in tok)


def has_tyv_letters(tok):
    return any(c in TYV_LETTERS or c in ALT_LETTERS for c in tok)


def normalize_alt(tok):
    return ''.join(ALT_LETTERS.get(c, c) for c in tok)


def case_variants(tok):
    """Like lt-proc dictionary case: Капитал -> капитал, КАПС -> Капс, капс."""
    out = [tok]
    low = tok.lower()
    if low != tok:
        out.append(low)
        cap = low[:1].upper() + low[1:]
        if cap != tok:
            out.append(cap)
    return out


# ---------------------------------------------------------------- analyzer

def _read(path):
    return hfst.HfstInputStream(path).read()


class Analyzer:
    """Strict analyzer + two relaxed "written -> normative surface" FSTs.

    ou:   о->ө, у->ү only
    full: о->ө, у->ү, н/нг->ң (upper bound: e.g. диин -> дииң "белка")
    """

    OU = ['о:ө', 'у:ү', 'О:Ө', 'У:Ү']
    N = ['н:ң', 'Н:Ң', '{нг}:ң', '{НГ}:Ң', '{Нг}:Ң']

    def __init__(self, path):
        self.path = path
        self.strict = _read(path)
        if self.strict.get_type() != hfst.ImplementationType.HFST_OL_TYPE:
            self.strict.convert(hfst.ImplementationType.HFST_OL_TYPE)
        std = _read(path)
        std.convert(hfst.ImplementationType.TROPICAL_OPENFST_TYPE)
        std.input_project()
        std.minimize()
        self._surface = std
        self.ou = self._relax(self.OU)
        self.full = self._relax(self.OU + self.N)

    def _relax(self, pairs):
        r = hfst.regex('[ ' + ' | '.join(pairs) + ' | ? ]*')
        r.compose(self._surface)
        r.minimize()
        r.convert(hfst.ImplementationType.HFST_OL_TYPE)
        return r

    @lru_cache(maxsize=None)
    def analyses(self, tok):
        out = []
        for v in case_variants(tok):
            out.extend(a for a, _ in self.strict.lookup(v))
        return tuple(dict.fromkeys(out))

    def known_whole(self, tok):
        return bool(self.analyses(tok))

    @staticmethod
    def _pieces(tok):
        """All ways to cut tok at hyphens: [('кижи', '-даа'), ...].

        The first piece has no hyphen; every later piece keeps its leading
        hyphen, because clitics are lexc entries of their own: -даа, -ла,
        -ле, -на, -не, -дыр/-дир/…, -биле. This is how lt-proc segments
        "кижи-даа" into ^кижи$ ^-даа/даа<mod>$.
        """
        parts = tok.split('-')
        n = len(parts)
        out = []

        def rec(i, acc):
            if i == n:
                out.append(tuple(acc))
                return
            for j in range(i + 1, n + 1):
                piece = '-'.join(parts[i:j])
                rec(j, acc + [piece if i == 0 else '-' + piece])
        if n <= 6:
            rec(0, [])
        return out

    @lru_cache(maxsize=None)
    def known(self, tok):
        """Covered as a whole word, or as word + hyphenated clitics."""
        if self.known_whole(tok):
            return True
        if '-' not in tok.strip('-'):
            return False
        return any(len(p) > 1 and all(self.known_whole(x) for x in p) for p in self._pieces(tok))

    @lru_cache(maxsize=None)
    def _restore_whole(self, which, tok):
        fst = self.ou if which == 'ou' else self.full
        out = set()
        for v in case_variants(tok):
            out.update(o for o, _ in fst.lookup(v))
        return out

    @lru_cache(maxsize=None)
    def _restore(self, which, tok):
        """Normative spellings of tok after о/у(/н) -> ө/ү(/ң), whole word or
        piece by piece (кижинин-даа -> кижиниң-даа)."""
        out = set(self._restore_whole(which, tok))
        if '-' in tok.strip('-'):
            for p in self._pieces(tok):
                if len(p) < 2:
                    continue
                options = []
                for x in p:
                    opts = {x} if self.known_whole(x) else self._restore_whole(which, x)
                    if not opts:
                        break
                    options.append(sorted(opts)[:5])
                else:
                    combos = ['']
                    for opts in options:
                        combos = [c + o for c in combos for o in opts][:20]
                    out.update(combos)
        out.discard(tok)
        for v in case_variants(tok):
            out.discard(v)
        return tuple(sorted(out))

    def restore_ou(self, tok):
        return self._restore('ou', tok)

    def restore_full(self, tok):
        return self._restore('full', tok)


# ---------------------------------------------------------------- Russian

# Short (< 4 letters) Russian function words. pymorphy3 is used only for
# words of 4+ letters or from this list, because it accepts many short
# Tuvan words (дыр, ла, та, мен) as Russian. Words also known to the
# Tuvan analyzer are treated as ambiguous (neither Russian nor Tuvan).
RU_FUNCTION_WORDS = set('''
и в во на не ни что с со по но как я ты мы вы они она оно к ко у о об из
за от до для же бы ли то так уже все всё еще ещё нет вот там тут где кто
мне мой моя мои мою меня его её ее их нас вас вам нам им был при без под
над про чем тем том сам эти это эта или ну да а ой ах эх ага ведь лишь
'''.split())


class RussianDetector:
    def __init__(self):
        import pymorphy3
        self.m = pymorphy3.MorphAnalyzer()

    @lru_cache(maxsize=None)
    def is_russian(self, tok):
        if has_tyv_letters(tok) or is_mixed(tok):
            return False
        low = tok.lower()
        if len(low) < 4 and low not in RU_FUNCTION_WORDS:
            return False
        return self.m.word_is_known(low)


# ---------------------------------------------------------------- classification

def token_class(tok, an, ru):
    """Return (is_ru, is_tyv_feature, covered) for one token.

    ru:  pymorphy-known (per length rule) and NOT known to the Tuvan analyzer
    tyv: (known to Tuvan analyzer and not pymorphy-known)
         or has ө/ү/ң (incl. alternative letters)
         or restorable by о/у/н -> ө/ү/ң
    Words known to both are ambiguous: neither ru nor tyv.
    """
    covered = an.known(tok)
    pym = ru.is_russian(tok)
    is_ru = pym and not covered
    if has_tyv_letters(tok):
        is_tyv = True
    elif covered:
        is_tyv = not pym
    else:
        is_tyv = (not pym) and bool(an.restore_full(tok))
    return is_ru, is_tyv, covered


# Words of their own that only look like a keyboard error (о/у/н instead of
# ө/ү/ң): no restoration is suggested for them (decision of the author).
NOT_KEYBOARD = {'анаа'}

CATEGORIES = ['mixed_alphabet', 'alt_letters', 'abbr_affix',
              'keyboard_ou', 'keyboard_n', 'other']


def uncovered_category(tok, an):
    """Category of a token the strict analyzer does not know, plus the
    suggested normative form(s) ('' if none)."""
    if is_mixed(tok):
        return 'mixed_alphabet', ''
    if has_alt_letters(tok):
        norm = normalize_alt(tok)
        return 'alt_letters', norm if an.known(norm) else ''
    if ABBR_AFFIX_RX.match(tok):
        return 'abbr_affix', ''
    if tok.lower() in NOT_KEYBOARD:
        return 'other', ''
    r = an.restore_ou(tok)
    if r:
        return 'keyboard_ou', '|'.join(r)
    r = an.restore_full(tok)
    if r:
        return 'keyboard_n', '|'.join(r)
    return 'other', ''


# ---------------------------------------------------------------- annotation CSV

def read_csv(path):
    """Read an annotation CSV saved by any editor: ',' or ';' as delimiter
    (Excel and Numbers with a Russian locale save ';'), with or without BOM.
    Returns (fieldnames, rows, delimiter)."""
    import csv
    with open(path, encoding='utf-8-sig', newline='') as f:
        header = f.readline()
        delim = ';' if header.count(';') > header.count(',') else ','
        f.seek(0)
        r = csv.DictReader(f, delimiter=delim)
        rows = list(r)
        fields = r.fieldnames
    bad = [i + 2 for i, row in enumerate(rows) if None in row or None in row.values()]
    if bad:
        raise SystemExit(f'{path}: wrong number of fields in lines {bad[:10]}')
    return fields, rows, delim


def write_csv(path, fields, rows, delim=','):
    """Write rows back with the same delimiter; the old file is kept as .bak."""
    import csv
    import shutil
    if os.path.exists(path):
        shutil.copyfile(path, path + '.bak')
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter=delim)
        w.writeheader()
        w.writerows(rows)
