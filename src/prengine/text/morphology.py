"""Sözcüğü kök ve eklere ayırır, vurgulu heceyi eklerden bulur."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr

_VOWELS = "aeıioöuüâîû"
_BACK = "aıouâû"
_MAX_SUFFIXES = 7
_HARDEN = {"b": "p", "c": "ç", "d": "t", "g": "k", "ğ": "k"}
_WIDEN = {"ı": "a", "u": "a", "i": "e", "ü": "e"}
_ORDER = {"yapim_ekleri": 1, "fiilimsi_ekleri": 2}
# kişi ekinden sonra hâl ya da iyelik gelmez
_CLOSED = {
    "kisi_zamir_1_tekil",
    "kisi_zamir_2_tekil",
    "kisi_zamir_1_cogul",
    "kisi_zamir_2_cogul",
    "gecmis_kisi",
    "gorulen_gecmis_1_tekil_birlesik",
    "gorulen_gecmis",
    "istek",
}
# kökü bilmeden de tanınan ekler
_SURE = {"bag_fiil_arak", "bag_fiil_inca", "bag_fiil_madan", "maksizin", "simdiki", "tezlik"}
_AFTER_CLOSED = {
    "bildirme_eki",
    "cogul_eki",
    "kop_sart",
    "kop_gecmis",
    "sart",
    "kisi_iyelik_1_cogul",
    "iyelik_2_tekil",
    "iyelik_2_cogul",
}
# yapa+ma+dı, yapa+mı+yor: yeterlik olumsuzunda -a yalnız bunlardan önce gelir
_AFTER_INABILITY = {"olumsuzluk_eki", "soru_eki_isim", "sifat_fiil_maz", "bag_fiil_madan"}
_NO_HARMONY = {"yor", "ken", "iken", "ki", "gil"}

_PERSON = {
    "kisi_zamir_1_tekil",
    "kisi_zamir_2_tekil",
    "kisi_zamir_1_cogul",
    "kisi_zamir_2_cogul",
}
_PAST = {"gorulen_gecmis", "gecmis_kisi", "gorulen_gecmis_1_tekil_birlesik"}
_TENSE = {
    "genis_zaman",
    "gelecek_zaman",
    "duyulan_gecmis",
    "gereklilik",
    "simdiki_zaman",
    "simdiki",
    "kop_duyulan",
    "sifat_fiil_maz",
}
_NOUN_SUFFIX = {
    "cogul_eki",
    "bulunma_hali",
    "ayrilma_hali",
    "isimden_isim_li",
    "isimden_isim_siz",
    "isimden_isim_ci",
    "isimden_isim_lik",
    "iyelik_1_tekil",
}
# "ile" ve bildirme ekinden sonra yalnız bunlar gelebilir
_AFTER_COPULA = _PERSON | {
    "kop_gecmis",
    "kop_duyulan",
    "kop_sart",
    "bildirme_eki",
    "cogul_eki",
}
_K_AFTER = {"gorulen_gecmis", "sart", "kop_gecmis", "kop_sart"}


@dataclass(frozen=True, slots=True)
class Suffix:
    form: str
    name: str
    stress: str
    order: float
    verbal: bool


@dataclass(frozen=True, slots=True)
class Segment:
    name: str
    stress: str
    start: int
    end: int
    verbal: bool


@dataclass(frozen=True, slots=True)
class Analysis:
    word: str
    root: str
    segments: tuple[Segment, ...]


def _rows(name: str) -> list[list[str]]:
    text = files("prengine.text").joinpath("data", name).read_text(encoding="utf-8")
    return [line.split("\t") for line in text.splitlines()[1:] if line.strip()]


@lru_cache(maxsize=1)
def _exceptions() -> dict[str, int | None]:
    return {r[0]: int(r[1]) - 1 if r[1] else None for r in _rows("exceptions.tsv")}


@lru_cache(maxsize=1)
def _nominals() -> frozenset[str]:
    return frozenset(r[0] for r in _rows("nominal_stems.tsv")) | frozenset(_exceptions())


@lru_cache(maxsize=1)
def _not_aorist() -> frozenset[str]:
    return frozenset(r[0] for r in _rows("not_aorist_r_stems.tsv"))


@lru_cache(maxsize=1)
def _roots() -> frozenset[str]:
    text = files("prengine.text").joinpath("data", "roots.txt").read_text(encoding="utf-8")
    return frozenset(text.split()) | _nominals()


@lru_cache(maxsize=1)
def _suffixes() -> dict[str, list[Suffix]]:
    # son harfe göre ayırınca her adımda birkaç ek denenir
    index: dict[str, list[Suffix]] = {}
    for form, name, kind, stress in (r + [""] * (4 - len(r)) for r in _rows("suffixes.tsv")):
        # olumsuzluk çatı eklerinden sonra, sıfat-fiilden önce gelir
        order = 1.5 if name == "olumsuzluk_eki" else _ORDER.get(kind, 3)
        index.setdefault(form[-1], []).append(
            Suffix(form, name, stress, order, kind.startswith(("fiil", "birlesik")))
        )
    return index


def _stems(stem: str, suffix: Suffix) -> list[str]:
    """Ek yüzünden değişmiş gövdenin olası asıl biçimleri."""
    found = [stem]
    if suffix.form[0] in _VOWELS and stem[-1] in _HARDEN:
        found.append(stem[:-1] + _HARDEN[stem[-1]])
    if suffix.name == "kucultme_eki":
        found.append(stem + "k")
    if suffix.form == "yor" and stem[-1] in _WIDEN:
        found.append(stem[:-1] + _WIDEN[stem[-1]])
    if stem in ("diy", "yiy"):
        found.append(stem[0] + "e")
    return found


def _harmony_ok(root: str, chain: list[Suffix]) -> bool:
    last = next((c for c in reversed(root) if c in _VOWELS), "")
    for suffix in chain:
        vowels = [c for c in suffix.form if c in _VOWELS]
        if not vowels:
            continue
        if last and suffix.form not in _NO_HARMONY and (vowels[0] in _BACK) != (last in _BACK):
            return False
        last = vowels[-1]
    return True


def _hides_verb(root: str, chain: list[Suffix]) -> bool:
    """olmadı, olma+dı değil ol+ma+dı'dır. olacağım da ol+acak+ım'dır."""
    if not chain:
        return False
    first = chain[0]
    if first.name.startswith("cati_") and root in _nominals():
        return True  # halat, hala+t değildir
    if first.form[:2] in ("yd", "ym", "ys"):
        return False
    if root[-2:] in ("ma", "me"):
        return root[:-2] in _roots() and first.verbal
    if root[-3:] in ("maz", "mez"):
        return root[:-3] in _roots() and first.verbal
    if root[-4:] in ("acak", "ecek"):
        verb = {"yiy": "ye", "diy": "de"}.get(root[:-4], root[:-4])
        found = verb in _roots() or verb[:-1] + _HARDEN.get(verb[-1:], "") in _roots()
        return found and (first.verbal or first.name in _PERSON or first.name.startswith("iyelik"))
    return False


def _guess_ok(stem: str, chain: list[Suffix]) -> bool:
    """Kökü bilinmeyen sözcükte yalnız başka anlama gelmeyen ek dizileri kabul edilir."""
    if len(stem) < 2 or not chain or not any(c in _VOWELS for c in stem):
        return False
    first = chain[0]
    second = chain[1] if len(chain) > 1 else None
    if first.name in _SURE or first.form in ("yla", "yle"):
        return True
    if second is not None and second.name == "vasita_hali":
        return first.name.startswith(("iyelik", "cogul"))
    if second is None:
        return False
    if first.name in ("duyulan_gecmis", "gelecek_zaman", "sifat_fiil_maz", "gereklilik"):
        return second.stress in ("copula", "before")
    return first.name == "olumsuzluk_eki" and second.verbal and len(second.form) > 1


def _search(stem: str, chain: list[Suffix], left: int, found: list, guess: bool = False) -> None:
    if left == 0:
        if guess:
            known = _guess_ok(stem, chain)
        else:
            known = stem in _roots() and not _hides_verb(stem, chain)
        if known and _harmony_ok(stem, chain):
            found.append((stem, tuple(chain)))
        return
    for suffix in _suffixes().get(stem[-1], ()):
        cut = len(stem) - len(suffix.form)
        if cut < 1 or not stem.endswith(suffix.form):
            continue
        if chain:
            following = chain[0]
            if suffix.order > following.order and following.form not in ("ken", "iken", "ki"):
                continue
            if suffix.name in _CLOSED and following.name not in _AFTER_CLOSED:
                continue
            # gelirmiş olur, "gelirmişti" olmaz: kabarmıştı kabar+mış+tı'dır
            if suffix.name == "genis_zaman" and len(chain) > 1:
                if following.name == "duyulan_gecmis" and chain[1].name in _PAST:
                    continue
            if suffix.name == "yetersizlik" and following.name not in _AFTER_INABILITY:
                continue
            if following.name == "kisi_iyelik_1_cogul" and suffix.name not in _K_AFTER:
                continue
        elif suffix.name == "yetersizlik" or (suffix.name == "kisi_iyelik_1_cogul" and left == 1):
            continue
        # ünlüden sonra "ile" -yla olur, "okula" okul+a'dır
        if suffix.form in ("la", "le") and stem[cut - 1] in _VOWELS:
            continue
        for candidate in _stems(stem[:cut], suffix):
            _search(candidate, [suffix, *chain], left - 1, found, guess)


def _is_negative(chain: tuple[Suffix, ...]) -> bool:
    pairs = zip(chain, chain[1:])
    return any(a.form in ("mı", "mi", "mu", "mü") and b.form == "yor" for a, b in pairs)


@lru_cache(maxsize=20000)
def analyze(word: str) -> Analysis | None:
    """En az ekle köke ulaşan çözümü verir, kök bulunamazsa None."""
    word = lower_tr(word).replace("'", "")
    if not word:
        return None
    # "anlamıyorum" hem anlam+ıyor hem anla+mı+yor olabilir, ikincisi doğru
    negative = any(part in word for part in ("mıyor", "miyor", "muyor", "müyor"))
    first = None
    for count in range(_MAX_SUFFIXES + 1):
        found: list = []
        _search(word, [], count, found)
        if found and first is None:
            first = found[0]
        if not negative and first:
            break
        match = next((f for f in found if _is_negative(f[1])), None)
        if match:
            first = match
            break
    if first is None and "yor" not in word:
        for count in range(1, 5):
            found = []
            _search(word, [], count, found, True)
            if found:
                first = max(found, key=lambda f: len(f[0]))
                break
    if first is None:
        return None
    root, chain = first
    end = len(word)
    segments = []
    for suffix in reversed(chain):
        start = end - len(suffix.form)
        segments.append(Segment(suffix.name, suffix.stress, start, end, suffix.verbal))
        end -= len(suffix.form)
    return Analysis(word, root, tuple(reversed(segments)))


def _looks_aorist(root: str) -> bool:
    """gelir, yazar: kök listesinde dursa da geniş zaman eki taşıyor."""
    if root in _not_aorist() or root in _nominals() or len(root) < 4:
        return False
    if root[-1] != "r" or root[-2] not in "aeıiuü":
        return False
    verb = root[:-2]
    return verb in _roots() or verb[:-1] + _HARDEN.get(verb[-1], verb[-1]) in _roots()


def _counts(analysis: Analysis, i: int) -> bool:
    """i numaralı ek bu sözcükte vurguyu etkiliyor mu?"""
    segment = analysis.segments[i]
    previous = analysis.segments[i - 1].name if i else ""
    following = [s.name for s in analysis.segments[i + 1 :]]
    name = segment.name

    if name in ("vasita_hali", "bildirme_eki", "isimden_isim_ce"):
        return all(f in _AFTER_COPULA for f in following)
    if name == "olumsuzluk_eki":
        # ardından fiil eki gelmiyorsa -ma ad yapar: çalışma, çalışmalar
        return bool(following) and analysis.segments[i + 1].verbal
    if name == "soru_eki_isim":
        # yalnız gitmiyor, yapmıyor gibi biçimlerde olumsuzluktur
        return bool(following) and following[0] == "simdiki_zaman"
    if name in _PERSON or segment.stress == "copula":
        if previous:
            after = _TENSE if name == "iyelik_1_tekil" else _TENSE | _NOUN_SUFFIX
            return previous in after
        if _looks_aorist(analysis.root):
            return True
        if name in _PERSON and analysis.word[segment.start] == "y":
            return True
        if analysis.root not in _nominals():
            return False
        # ünlüyle biten ad -ydı alır, "eskidi" ve "kurudu" fiildir
        after_consonant = analysis.root[-1] not in _VOWELS
        return name in _PERSON or (after_consonant and (name in _PAST or name == "sart"))
    return True


def _iyor_stress(word: str) -> int | None:
    """Kök tanınmasa da -yor vurguyu kendinden önceki heceye çeker."""
    at = word.rfind("yor")
    if at < 2 or word[at - 1] not in "ıiuü":
        return None
    # -mıyor olumsuzdur, vurgu bir hece daha geri gider
    end = at - 2 if word[at - 2] == "m" else at
    count = sum(c in _VOWELS for c in word[:end])
    return count - 1 if count else None


@lru_cache(maxsize=20000)
def suffix_stress(word: str) -> int | None:
    """Vurgulu hecenin baştan sırası (0'dan). Kök bulunamazsa None."""
    analysis = analyze(word)
    if analysis is None:
        return _iyor_stress(lower_tr(word).replace("'", ""))
    text = analysis.word

    def vowels_before(end: int) -> int:
        return sum(c in _VOWELS for c in text[:end])

    candidates = []
    fixed = _exceptions().get(analysis.root)
    if fixed is not None:
        candidates.append(fixed)
    for i, segment in enumerate(analysis.segments):
        if not segment.stress or not _counts(analysis, i):
            continue
        place = vowels_before(segment.start)
        candidates.append(place if segment.stress == "first" else place - 1)
    # birden çok aday varsa en soldaki kazanır
    candidates = [c for c in candidates if c >= 0]
    return min(candidates) if candidates else len(syllabify(text)) - 1
