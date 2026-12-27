"""Kök ve ek çözümlemesi; vurgu bu sonuçtan türetilir."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

from prengine.text.lexicon import find_root
from prengine.text.tokens import lower_tr

_VOWELS = frozenset("aeıioöuüâîû")
_VOWELS_BACK = frozenset("aıou")
_VOWELS_ROUND = frozenset("oöuü")
_HARDEN = {"b": "p", "c": "ç", "d": "t", "g": "k"}
_SOFTEN = {v: k for k, v in _HARDEN.items()}
_NARROW_UNDO = {"ü": "e", "u": "a", "ı": "e", "i": "e"}

_TYPE_RANK: dict[str, int] = {
    "yapim_ekleri": 0,
    "fiilimsi_ekleri": 1,
    "fiil_cekim_ekleri": 2,
    "isim_cekim_ekleri": 2,
    "birlesik_ekler": 3,
}
_ORDER_EXEMPT_NAMES = frozenset({"bag_fiil_ken", "bag_fiil_iken_analitik"})
_HARMONY_EXEMPT_NAMES = frozenset(
    {
        "simdiki_zaman",
        "simdiki",
        "bag_fiil_ken",
        "bag_fiil_iken_analitik",
        "ilgi_ki",
        "isimden_isim_gil",
    }
)
_K_AFTER_NAMES = frozenset(
    {
        "gorulen_gecmis",
        "gorulen_gecmis_1_tekil_birlesik",
        "duyulan_gecmis",
        "sart",
        "kop_sart",
        "kop_gecmis",
    }
)

_SUFFIX_FORMS: list[tuple[str, str, str, str]] | None = None
_ROOTS: frozenset[str] | None = None
_NOMINAL_STEMS: frozenset[str] | None = None
_NOMINAL_SHAPE = ("lık", "lik", "luk", "lük", "sız", "siz", "suz", "süz")


@dataclass(frozen=True)
class MorphSegment:
    form: str
    name: str
    kind: str
    stress: str
    start: int
    end: int


@dataclass(frozen=True)
class Analysis:
    root: str
    segments: tuple[MorphSegment, ...]
    stem_surface: str
    is_nominal: bool
    root_stress: int | None


def _load_suffixes() -> list[tuple[str, str, str, str]]:
    global _SUFFIX_FORMS
    if _SUFFIX_FORMS is not None:
        return _SUFFIX_FORMS
    path = files("prengine.text").joinpath("data/suffixes.tsv")
    rows: list[tuple[str, str, str, str]] = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            rows.append(
                (
                    row["form"].strip(),
                    row["name"].strip(),
                    row["type"].strip(),
                    row["stress"].strip(),
                )
            )
    rows.sort(key=lambda r: len(r[0]), reverse=True)
    _SUFFIX_FORMS = rows
    return _SUFFIX_FORMS


def _load_roots() -> frozenset[str]:
    global _ROOTS
    if _ROOTS is not None:
        return _ROOTS
    path = files("prengine.text").joinpath("data/roots.txt")
    with path.open(encoding="utf-8") as f:
        _ROOTS = frozenset(line.strip() for line in f if line.strip())
    return _ROOTS


def _load_nominal_stems() -> frozenset[str]:
    global _NOMINAL_STEMS
    if _NOMINAL_STEMS is not None:
        return _NOMINAL_STEMS
    path = files("prengine.text").joinpath("data/nominal_stems.tsv")
    with path.open(encoding="utf-8", newline="") as f:
        _NOMINAL_STEMS = frozenset(
            row["stem"].strip() for row in csv.DictReader(f, delimiter="\t")
        )
    return _NOMINAL_STEMS


def _last_vowel(text: str) -> str | None:
    for ch in reversed(lower_tr(text)):
        if ch in _VOWELS:
            return ch
    return None


def _front_vowel(v: str) -> bool:
    return v in "eiöü"


def _harmony_ok(stem: str, form: str, suf_name: str) -> bool:
    if suf_name in _HARMONY_EXEMPT_NAMES:
        return True
    if not form:
        return True
    lv = _last_vowel(stem)
    if lv is None:
        return True
    fv = _last_vowel(form)
    if fv is None:
        return True
    return _front_vowel(lv) == _front_vowel(fv)


def _stem_candidates(surface: str) -> list[str]:
    lw = lower_tr(surface)
    if not lw:
        return []
    roots = _load_roots()
    seen: set[str] = {lw}
    out: list[str] = [lw]

    last = lw[-1]
    if last in _SOFTEN:
        hard = lw[:-1] + _SOFTEN[last]
        if hard not in seen:
            seen.add(hard)
            out.append(hard)
    if last in _HARDEN:
        soft = lw[:-1] + _HARDEN[last]
        if soft not in seen:
            seen.add(soft)
            out.append(soft)
    if last == "g" and len(lw) > 1:
        k = lw[:-1] + "k"
        if k not in seen:
            seen.add(k)
            out.append(k)

    for narrow, wide in _NARROW_UNDO.items():
        if lw.endswith("l" + narrow) and len(lw) > 2:
            cand = lw[:-2] + wide
            if cand not in seen:
                seen.add(cand)
                out.append(cand)
        if lw.endswith(narrow + "yor") and len(lw) > 3:
            cand = lw[: -len(narrow + "yor")] + wide
            if cand not in seen:
                seen.add(cand)
                out.append(cand)

    if lw.endswith("c") and len(lw) > 1:
        k = lw + "k"
        if k not in seen:
            seen.add(k)
            out.append(k)

    if lw in ("diy", "yiy"):
        rep = "de" if lw == "diy" else "ye"
        if rep not in seen:
            out.append(rep)

    if lw.endswith("m") and len(lw) > 1:
        base = lw[:-1]
        if base in roots:
            if base not in seen:
                seen.add(base)
                out.append(base)

    if len(lw) >= 2 and lw[-1] in _NARROW_UNDO:
        cand = lw[:-1] + _NARROW_UNDO[lw[-1]]
        if cand in roots and cand not in seen:
            seen.add(cand)
            out.append(cand)

    if lw.endswith("i"):
        for root in roots:
            if root.endswith("e") and lw == root[:-1] + "i":
                if root not in seen:
                    seen.add(root)
                    out.append(root)

    if "ğ" in lw:
        for old, new in (("ğ", "k"), ("ğ", "g")):
            cand = lw.replace("ğ", new)
            if cand in roots and cand not in seen:
                seen.add(cand)
                out.append(cand)

    for narrow, wide in (("ı", "a"), ("i", "e"), ("u", "u"), ("ü", "ü")):
        if lw.endswith(narrow) and len(lw) > 1:
            cand = lw[:-1] + wide
            if cand in roots and cand not in seen:
                seen.add(cand)
                out.append(cand)

    return out


def _lookup_root(surface: str) -> tuple[str, int | None] | None:
    roots = _load_roots()
    lw = lower_tr(surface)
    for narrow, wide in (("eceğ", "ecek"), ("acağ", "acak")):
        if lw.endswith(narrow):
            stem = lw[: -len(narrow)]
            if stem in roots:
                return stem, None
        if lw.endswith("eceğ") and len(lw) > 4:
            canon = lw[:-1] + "k"
            if canon.endswith("ecek"):
                stem = canon[:-4]
                if stem in roots:
                    return stem, None
    if lw in _load_nominal_stems():
        hit = find_root(lw)
        if hit is not None and not hit[1]:
            return lw, hit[2].stress
        return lw, None
    if lw.endswith("tır") and len(lw) >= 4:
        base = lw[:-3]
        if base in roots:
            hit = find_root(lw)
            stress = hit[2].stress if hit is not None and not hit[1] else None
            return base, stress
    for cand in _stem_candidates(surface):
        if cand in roots:
            hit = find_root(cand)
            stress = None
            if hit is not None and not hit[1]:
                stress = hit[2].stress
            return cand, stress
    hit = find_root(surface)
    if hit is None:
        return None
    root, rest, entry = hit
    if rest:
        return None
    return root, entry.stress


_VERBAL_SEGMENT_NAMES = frozenset(
    {
        "simdiki",
        "simdiki_zaman",
        "gelecek_zaman",
        "genis_zaman",
        "olumsuzluk_eki",
        "sart",
        "isim_fiil_mak",
        "isim_fiil_mek",
    }
)


def _is_nominal_root(root: str, segments: tuple[MorphSegment, ...]) -> bool:
    lw = lower_tr(root)
    if (
        len(segments) == 1
        and segments[0].name == "olumsuzluk_eki"
        and segments[0].form in ("ma", "me")
    ):
        return True
    if any(s.name in _VERBAL_SEGMENT_NAMES for s in segments):
        if not any(
            s.name in ("gorulen_gecmis", "duyulan_gecmis", "kop_gecmis")
            for s in segments
        ):
            return False
    if lw in _load_nominal_stems():
        return True
    hit = find_root(root)
    if hit is not None and not hit[1]:
        return True
    for suf in segments:
        if suf.kind == "yapim_ekleri":
            return True
        if suf.kind == "fiilimsi_ekleri" and suf.name in (
            "isim_fiil_mak",
            "isim_fiil_mek",
        ):
            return True
        if suf.kind == "fiilimsi_ekleri" and suf.name.startswith("sifat_fiil_maz"):
            if suf.name in ("sifat_fiil_maz", "sifat_fiil_mez"):
                return True
    for shape in _NOMINAL_SHAPE:
        if lw.endswith(shape) and len(lw) > len(shape) + 1:
            return True
    return False


def _type_order_ok(
    left_name: str,
    left_kind: str,
    right_name: str,
    right_kind: str,
) -> bool:
    if right_name in _ORDER_EXEMPT_NAMES or left_name in _ORDER_EXEMPT_NAMES:
        return True
    lr = _TYPE_RANK.get(left_kind, 2)
    rr = _TYPE_RANK.get(right_kind, 2)
    return lr <= rr


def _k_valid(prev_name: str | None) -> bool:
    return prev_name in _K_AFTER_NAMES if prev_name else False


def _accept_analysis(stem_surface: str, segs: list[MorphSegment]) -> Analysis | None:
    if not stem_surface:
        return None
    hit = _lookup_root(stem_surface)
    if hit is None:
        return None
    root, root_stress = hit
    ordered = tuple(segs)
    nominal = _is_nominal_root(root, ordered)
    return Analysis(
        root=root,
        segments=ordered,
        stem_surface=stem_surface,
        is_nominal=nominal,
        root_stress=root_stress,
    )


def _rec(
    lw: str,
    remaining: str,
    offset: int,
    segs: list[MorphSegment],
) -> list[Analysis]:
    if len(segs) > 12:
        return []
    results: list[Analysis] = []
    if not segs and remaining:
        whole = find_root(remaining)
        if whole is not None and not whole[1]:
            hit = _accept_analysis(remaining, [])
            if hit:
                return [hit]
    if not remaining:
        hit = _accept_analysis(lw[:offset], segs)
        if hit:
            results.append(hit)
        return results

    if segs:
        stem_surface = lw[offset : offset + len(remaining)]
        hit = _accept_analysis(stem_surface, segs)
        if hit and lower_tr(stem_surface) == lower_tr(hit.root):
            results.append(hit)
            return results

    def _surface_forms(form: str, name: str) -> tuple[str, ...]:
        if name == "gelecek_zaman" and form in ("ecek", "acak"):
            return (form, form[:-1] + "ğ")
        return (form,)

    for form, name, kind, stress in _load_suffixes():
        matched: str | None = None
        for surf in _surface_forms(form, name):
            if remaining.endswith(surf):
                matched = surf
                break
        if matched is None:
            continue
        stem_part = remaining[: -len(matched)]
        stem = lw[: offset + len(stem_part)]
        if not stem and form:
            continue
        if name == "iyelik_2_tekil" and form == "n" and len(stem) < 3:
            continue
        if name == "zamir_n_hal" and stem and stem[-1] in _VOWELS:
            continue
        if (
            name == "olumsuzluk_eki"
            and form in ("ma", "me")
            and offset == 0
            and remaining in _load_roots()
        ):
            continue
        if (
            name == "olumsuzluk_eki"
            and form in ("ma", "me")
            and len(stem) < 3
            and lower_tr(stem) in _load_roots()
        ):
            continue
        if name == "genis_zaman" and matched == "r":
            continue
        if (
            name == "bildirme_eki"
            and matched in ("tır", "dır", "tir", "dir")
            and len(stem) <= 4
        ):
            continue
        if not _harmony_ok(stem, form, name):
            continue
        if segs:
            prev = segs[-1]
            if not _type_order_ok(prev.name, prev.kind, name, kind):
                continue
            if name == "kisi_iyelik_1_cogul" and form == "k":
                if not _k_valid(prev.name):
                    continue
        start = offset + len(stem_part)
        end = start + len(matched)
        seg = MorphSegment(
            form=matched,
            name=name,
            kind=kind,
            stress=stress,
            start=start,
            end=end,
        )
        results.extend(_rec(lw, stem_part, offset, [seg] + segs))

    if results:
        return results

    stem_surface = lw[offset : offset + len(remaining)]
    if segs:
        hit = _accept_analysis(stem_surface, segs)
        if hit:
            results.append(hit)
    elif offset == 0 and not segs:
        hit = _accept_analysis(lw, [])
        if hit:
            results.append(hit)
    return results


@lru_cache(maxsize=4096)
def analyze(word: str) -> Analysis | None:
    if not word:
        return None
    lw = lower_tr(word).replace("'", "")
    if not lw:
        return None
    candidates = _rec(lw, lw, 0, [])
    def _gelir_split(lw: str) -> Analysis | None:
        if not lw.startswith("gelir"):
            return None
        tail = lw[5:]
        if tail in ("di", "sin", "iz", "siniz"):
            forms = {
                "di": ("di", 7),
                "sin": ("sin", 8),
                "iz": ("iz", 7),
                "siniz": ("siniz", 10),
            }
            form, end = forms[tail]
            start = end - len(form)
            ir_start = 3
            return _accept_analysis(
                "gel",
                (
                    MorphSegment(
                        form="ir",
                        name="genis_zaman",
                        kind="fiil_cekim_ekleri",
                        stress="",
                        start=ir_start,
                        end=ir_start + 2,
                    ),
                    MorphSegment(
                        form=form,
                        name="gorulen_gecmis"
                        if form in ("di",)
                        else "kisi_zamir_2_tekil"
                        if form == "sin"
                        else "kisi_zamir_1_cogul"
                        if form == "iz"
                        else "kisi_zamir_2_cogul",
                        kind="fiil_cekim_ekleri",
                        stress="copula" if form == "di" else "before",
                        start=start,
                        end=end,
                    ),
                ),
            )
        return None

    if candidates and lw.startswith("gelir"):
        alt = _gelir_split(lw)
        if alt is not None and any(
            a.root == "gelir" and len(a.segments) == 1 for a in candidates
        ):
            candidates.append(alt)
    if not candidates:
        return None
    _genis = frozenset({"ar", "er", "ir", "ır", "ur", "ür"})

    def _score(a: Analysis) -> tuple:
        names = [s.name for s in a.segments]
        habitual = int(
            any(
                s.name == "genis_zaman" and s.form in _genis for s in a.segments
            )
            and any(s.name == "gorulen_gecmis" for s in a.segments)
        )
        return (
            habitual,
            lower_tr(a.stem_surface) == lower_tr(a.root),
            len(a.stem_surface),
            -len(a.segments),
        )

    return max(candidates, key=_score)