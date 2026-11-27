"""Shared helpers for corpus preparation and coverage measurement.

Cleaning, tokenisation, Tuvan analyzer lookup, "keyboard" restoration
(о/у/н -> ө/ү/ң) and Russian-word detection. Used by prepare_corpus.py
and coverage.py.
"""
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


def iter_tokens(text):
    """Token matches: Cyrillic words (incl. ө ү ң and alternative letters)
    with internal hyphens, plus number+affix tokens (18-те). Tokens that mix
    Cyrillic and Latin are kept whole (counted as "mixed alphabet"). Pure
    Latin tokens and initials (С.К.) are skipped."""
    for m in TOKEN_RX.finditer(text):
        if _CYR.search(m.group(0)) and not _is_initial(text, m):
            yield m


def tokenize(text):
    return [m.group(0) for m in iter_tokens(text)]


def find_token(text, tok):
    """Position of tok in text as a whole token (not inside a longer word)."""
    for m in iter_tokens(text):
        if m.group(0) == tok:
            return m.start()
    return -1


# ---------------------------------------------------------------- layout hyphens

# "команда- зы", "Эртем- чырыдыышкын": a hyphen glued to a word, then
# whitespace (a line break in the original layout), then a lowercase word.
_BREAK_RX = re.compile(rf'({_L}+(?:-{_L}+)*)-\s+([а-яёөүңӊҥѳɵұ]{_L}*(?:-{_L}+)*)')


def dehyphenate(text, known):
    """Repair layout line breaks "X- Y".

    known(word) -> bool says whether a word is in the dictionary (Tuvan
    analyzer or Russian pymorphy). XY known -> XY; X-Y known -> X-Y;
    neither -> X-Y, and the token is reported as a layout_hyphen candidate.
    Returns (text, Counter of decisions, list of fallback tokens).
    """
    from collections import Counter
    stats = Counter()
    fallback = []

    def fix(m):
        x, y = m.group(1), m.group(2)
        if known(x + y):
            stats['joined'] += 1
            return x + y
        stats['hyphen_known' if known(x + '-' + y) else 'hyphen_fallback'] += 1
        if not known(x + '-' + y):
            fallback.append(x + '-' + y)
        return x + '-' + y

    for _ in range(3):  # chains: "ажыл- ижи- биле"
        new = _BREAK_RX.sub(fix, text)
        if new == text:
            break
        text = new
    return text, stats, fallback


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

    def known(self, tok):
        return bool(self.analyses(tok))

    @lru_cache(maxsize=None)
    def _restore(self, which, tok):
        fst = self.ou if which == 'ou' else self.full
        out = set()
        for v in case_variants(tok):
            out.update(o for o, _ in fst.lookup(v))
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
    r = an.restore_ou(tok)
    if r:
        return 'keyboard_ou', '|'.join(r)
    r = an.restore_full(tok)
    if r:
        return 'keyboard_n', '|'.join(r)
    return 'other', ''
