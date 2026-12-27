"""Çözümlemeden vurgu adaylarını türetir."""

from __future__ import annotations

from importlib.resources import files

import csv

from prengine.text.morphology import Analysis, MorphSegment, analyze
from prengine.text.syllables import syllable_open
from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr

_VOWELS = frozenset("aeıioöuüâîû")
_Y_PERSON_FORMS = frozenset(
    {"yim", "yım", "yum", "yüm", "yiz", "yız", "yuz", "yüz"}
)
_ROOTS: frozenset[str] | None = None


def _load_roots() -> frozenset[str]:
    global _ROOTS
    if _ROOTS is not None:
        return _ROOTS
    path = files("prengine.text").joinpath("data/roots.txt")
    with path.open(encoding="utf-8") as f:
        _ROOTS = frozenset(line.strip() for line in f if line.strip())
    return _ROOTS


def _last_vowel(text: str) -> str | None:
    for ch in reversed(lower_tr(text)):
        if ch in _VOWELS:
            return ch
    return None
_TENSE_PERSON_NAMES = frozenset(
    {
        "genis_zaman",
        "gelecek_zaman",
        "simdiki",
        "simdiki_zaman",
        "gorulen_gecmis",
        "duyulan_gecmis",
        "gorulen_gecmis_1_tekil_birlesik",
        "kisi_zamir_1_tekil",
        "kisi_zamir_2_tekil",
        "kisi_zamir_1_cogul",
        "kisi_zamir_2_cogul",
    }
)
_AD_CASE_NAMES = frozenset(
    {
        "bulunma_hali",
        "belirtme_hali",
        "tamlayan_hali",
        "ayrilma_hali",
        "yonelme_hali",
        "vasita_hali",
        "zamir_n_hal",
        "iyelik_1_tekil",
        "iyelik_2_tekil",
        "iyelik_3_tekil",
        "iyelik_1_cogul",
        "iyelik_2_cogul",
        "iyelik_3_cogul",
        "cogul_eki",
        "bildirme_eki",
    }
)
_YAPIM_STRESS_NAMES = frozenset(
    {
        "isimden_isim_li",
        "isimden_isim_siz",
        "isimden_isim_ci",
        "isimden_isim_lik",
        "isimden_isim_ce",
    }
)
_FOLLOW_COPULA_NAMES = frozenset(
    {
        "kop_gecmis",
        "kop_duyulan",
        "kop_sart",
        "gecmis_kisi",
        "kisi_zamir_1_tekil",
        "kisi_zamir_2_tekil",
        "kisi_zamir_1_cogul",
        "kisi_zamir_2_cogul",
        "cogul_eki",
    }
)


def _sezer_stress(syls: list[str]) -> int:
    n = len(syls)
    if n <= 1:
        return 0
    if n == 2:
        return 0
    third = syls[-3]
    second = syls[-2]
    if not syllable_open(third) and syllable_open(second):
        return n - 3
    return n - 2


def _syl_index_at(syls: list[str], abs_pos: int, lw: str) -> int | None:
    pos = 0
    for i, syl in enumerate(syls):
        end = pos + len(syl)
        if pos <= abs_pos < end:
            return i
        pos = end
    if abs_pos == len(lw) and syls:
        return len(syls) - 1
    return None


def _prev_vowel_index(lw: str, before: int) -> int | None:
    for i in range(before - 1, -1, -1):
        if lw[i] in _VOWELS:
            return i
    return None


def _stem_last_vowel_syllable(syls: list[str], lw: str, seg_start: int) -> int | None:
    stem = lw[:seg_start]
    last_v = _last_vowel(stem)
    if not last_v:
        return None
    pos = stem.rindex(last_v)
    return _syl_index_at(syls, pos, lw)


def _mak_is_nominal(analysis: Analysis, seg: MorphSegment) -> bool:
    if seg.name not in ("isim_fiil_mak", "isim_fiil_mek"):
        return False
    idx = analysis.segments.index(seg)
    return idx == len(analysis.segments) - 1


def _yapim_blocks_stress(seg: MorphSegment, analysis: Analysis) -> bool:
    if seg.name not in ("vasita_hali", "bildirme_eki"):
        return False
    idx = analysis.segments.index(seg)
    for nxt in analysis.segments[idx + 1 :]:
        if nxt.name in _FOLLOW_COPULA_NAMES or nxt.name in (
            "isim_fiil_mak",
            "isim_fiil_mek",
        ):
            continue
        if nxt.kind == "yapim_ekleri":
            return True
        if nxt.kind == "fiilimsi_ekleri" and nxt.name not in (
            "isim_fiil_mak",
            "isim_fiil_mek",
        ):
            return True
    return False


def _copula_applies(seg: MorphSegment, analysis: Analysis) -> bool:
    if seg.stress != "copula":
        return False
    if seg.name.startswith("iyelik") and analysis.is_nominal:
        return False
    if analysis.is_nominal:
        return True
    idx = analysis.segments.index(seg)
    if seg.name == "gorulen_gecmis":
        if idx == 0:
            return False
        prev = analysis.segments[idx - 1]
        return prev.name in ("genis_zaman", "duyulan_gecmis")
    if idx == 0:
        return False
    prev = analysis.segments[idx - 1]
    if prev.name in _TENSE_PERSON_NAMES:
        return True
    if prev.name in (
        "duyulan_gecmis",
        "gorulen_gecmis",
        "genis_zaman",
        "gorulen_gecmis_1_tekil_birlesik",
    ):
        return True
    return False


def _before_applies(seg: MorphSegment, analysis: Analysis) -> bool:
    if seg.stress != "before":
        return False
    if seg.name == "bildirme_eki":
        idx = analysis.segments.index(seg)
        return idx > 0 and analysis.segments[idx - 1].name in (
            "duyulan_gecmis",
            "gorulen_gecmis",
        )
    if seg.name.startswith("kisi_zamir"):
        idx = analysis.segments.index(seg)
        if analysis.is_nominal and idx == 0:
            return True
        if idx == 0:
            return False
        prev = analysis.segments[idx - 1]
        return prev.name in _TENSE_PERSON_NAMES or prev.name in (
            "gorulen_gecmis",
            "duyulan_gecmis",
            "gelecek_zaman",
            "genis_zaman",
        )
    if seg.name == "gorulen_gecmis" and analysis.is_nominal:
        return analysis.segments.index(seg) == 0
    if seg.name in _AD_CASE_NAMES or seg.name == "cogul_eki":
        return analysis.is_nominal
    if seg.name in _YAPIM_STRESS_NAMES:
        stem = lower_tr(analysis.stem_surface)
        sub = analyze(stem)
        return sub is not None and sub.is_nominal
    return False


def stress_candidates(word: str, analysis: Analysis) -> list[int]:
    lw = lower_tr(word).replace("'", "")
    syls = syllabify(lw)
    if not syls:
        return [0]
    cands: list[int] = []
    if analysis.root_stress is not None:
        cands.append(analysis.root_stress)
    segs = analysis.segments
    roots = _load_roots()
    for i, seg in enumerate(segs):
        if seg.name.startswith("kisi_zamir"):
            stem = lw[: seg.start]
            root_lw = lower_tr(analysis.root)
            vowel_person = (
                seg.form in _Y_PERSON_FORMS
                and stem
                and stem[-1] in _VOWELS
                and (
                    lower_tr(stem) in roots
                    or (
                        len(stem) > len(analysis.root)
                        and root_lw in roots
                        and lower_tr(stem).startswith(root_lw)
                    )
                )
            )
            if vowel_person or _before_applies(seg, analysis):
                hit = _stem_last_vowel_syllable(syls, lw, seg.start)
                if hit is not None:
                    cands.append(hit)
            if vowel_person:
                continue
        if (
            seg.name == "gorulen_gecmis"
            and i > 0
            and segs[i - 1].name == "gelecek_zaman"
        ):
            prev = segs[i - 1]
            chunk_syls = syllabify(lw[prev.start : prev.end])
            if chunk_syls:
                pos = prev.start
                for j, cs in enumerate(chunk_syls):
                    if j == len(chunk_syls) - 1:
                        hit = _syl_index_at(syls, pos, lw)
                        if hit is not None:
                            cands.append(hit)
                        break
                    pos += len(cs)
        if (
            seg.name == "gorulen_gecmis"
            and i > 0
            and segs[i - 1].name.startswith("sifat_fiil_maz")
        ):
            hit = _syl_index_at(syls, segs[i - 1].start, lw)
            if hit is not None:
                cands.append(hit)
        if seg.name == "olumsuzluk_eki":
            if (
                seg.form in ("ma", "me")
                and len(segs) == 1
                and analysis.is_nominal
            ):
                continue
            hit = _stem_last_vowel_syllable(syls, lw, seg.start)
            if hit is not None:
                cands.append(hit)
            continue
        if seg.name == "bag_fiil_ken":
            stem = lw[: seg.start]
            if stem.endswith(("ar", "er", "ır", "ir", "ur", "ür")):
                sub = analyze(stem)
                if sub is not None:
                    cands.append(morphology_stress_index(stem, sub))
                continue
        if seg.form == "m" and i + 1 < len(segs) and segs[i + 1].name in (
            "simdiki",
            "simdiki_zaman",
        ):
            vowel = _prev_vowel_index(lw, seg.start)
            if vowel is not None:
                hit = _syl_index_at(syls, vowel, lw)
                if hit is not None:
                    cands.append(hit)
            continue
        if not seg.stress:
            if (
                i > 0
                and seg.name.startswith("kisi_zamir")
                and segs[i - 1].name == "gelecek_zaman"
            ):
                hit = _stem_last_vowel_syllable(syls, lw, seg.start)
                if hit is not None:
                    cands.append(hit)
            continue
        if seg.name.startswith("iyelik") and seg.stress == "copula" and analysis.is_nominal:
            if lower_tr(analysis.root) in _nominal_stems():
                cands.append(len(syls) - 1)
                continue
            stem = lw[: seg.start]
            stem_syls = syllabify(stem)
            if len(stem_syls) >= 3:
                cands.append(_sezer_stress(stem_syls))
            continue
        if _yapim_blocks_stress(seg, analysis):
            continue
        if seg.name == "bildirme_eki" and seg.stress == "before":
            if analysis.is_nominal:
                stem = lw[: seg.start]
                stem_syls = syllabify(stem)
                if stem_syls:
                    cands.append(_stem_default_stress(stem, stem_syls))
                continue
            prev = segs[i - 1] if i else None
            if prev and prev.name == "gelecek_zaman":
                hit = _stem_last_vowel_syllable(syls, lw, seg.start)
                if hit is not None:
                    cands.append(hit)
                continue
        if seg.name in ("olumsuzluk_eki",) and seg.form in ("ma", "me"):
            continue
        if seg.name == "isim_fiil_mak" and _mak_is_nominal(analysis, seg):
            continue
        idx_before: int | None = None
        if seg.stress == "first":
            if seg.kind == "fiil_cekim_ekleri" and seg.name == "simdiki":
                idx_before = _syl_index_at(syls, seg.start, lw)
            elif seg.kind == "fiil_cekim_ekleri" and seg.name == "simdiki_zaman":
                base = _syl_index_at(syls, seg.start, lw)
                idx_before = base - 1 if base is not None and base > 0 else 0
            elif seg.kind == "fiil_cekim_ekleri":
                idx_before = _stem_last_vowel_syllable(syls, lw, seg.start)
            else:
                idx_before = _syl_index_at(syls, seg.start, lw)
        elif seg.stress in ("before", "copula"):
            if seg.stress == "before" and seg.name == "kop_gecmis" and analysis.is_nominal:
                stem = lw[: seg.start]
                stem_syls = syllabify(stem)
                if stem_syls:
                    cands.append(_stem_default_stress(stem, stem_syls))
                continue
            if seg.stress == "copula" and not _copula_applies(seg, analysis):
                continue
            verbal_tense = (
                not analysis.is_nominal
                and seg.name
                in (
                    "simdiki_zaman",
                    "simdiki",
                    "genis_zaman",
                    "gelecek_zaman",
                )
            )
            if seg.stress == "before" and not verbal_tense and not _before_applies(
                seg, analysis
            ):
                continue
            if seg.stress == "copula" and analysis.is_nominal:
                stem = lw[: seg.start]
                stem_syls = syllabify(stem)
                if stem_syls:
                    cands.append(_stem_default_stress(stem, stem_syls))
                continue
            if seg.stress == "copula" and not analysis.is_nominal:
                prev = segs[i - 1] if i else None
                if prev and prev.name in (
                    "genis_zaman",
                    "duyulan_gecmis",
                    "gorulen_gecmis",
                    "sifat_fiil_maz",
                ):
                    hit = _syl_index_at(syls, prev.start, lw)
                    if hit is not None:
                        cands.append(hit)
                    continue
                idx_before = _stem_last_vowel_syllable(syls, lw, seg.start)
                if idx_before is not None:
                    cands.append(idx_before)
                continue
            if seg.name in ("simdiki_zaman",) and seg.form == "yor":
                idx_before = _stem_last_vowel_syllable(syls, lw, seg.start)
            else:
                vowel = _prev_vowel_index(lw, seg.start)
                idx_before = (
                    _syl_index_at(syls, vowel, lw) if vowel is not None else None
                )
        if idx_before is not None and 0 <= idx_before < len(syls):
            cands.append(idx_before)
    return cands


def _nominal_stems() -> frozenset[str]:
    path = files("prengine.text").joinpath("data/nominal_stems.tsv")
    with path.open(encoding="utf-8", newline="") as f:
        return frozenset(row["stem"].strip() for row in csv.DictReader(f, delimiter="\t"))


def _stem_default_stress(stem: str, syls: list[str]) -> int:
    if lower_tr(stem) in _nominal_stems() and len(syls) == 2:
        return 1
    sub = analyze(stem)
    if sub is None:
        return len(syls) - 1 if syls else 0
    return morphology_stress_index(stem, sub)


def morphology_stress_index(word: str, analysis: Analysis) -> int:
    syls = syllabify(lower_tr(word).replace("'", ""))
    cands = stress_candidates(word, analysis)
    if cands:
        return min(cands)
    return len(syls) - 1 if syls else 0