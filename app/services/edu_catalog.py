"""Map Romanian school discipline + class → corpus source files."""

from __future__ import annotations

CLASS_ALIASES = {
    "cp": "cp",
    "prep": "cp",
    "pregatitoare": "cp",
    "pregătitoare": "cp",
    "0": "cp",
    "i": "1",
    "1": "1",
    "ii": "2",
    "2": "2",
    "iii": "3",
    "3": "3",
    "iv": "4",
    "4": "4",
    "v": "5",
    "5": "5",
    "vi": "6",
    "6": "6",
    "vii": "7",
    "7": "7",
    "viii": "8",
    "8": "8",
}

# discipline key → {band → source files}
DISCIPLINE_SOURCES: dict[str, dict[str, list[str]]] = {
    "llr": {
        "primar_cp_ii": ["ro_primar_clr_cp_ii.md"],
        "primar_iii_iv": ["ro_primar_llr_iii_iv.md"],
        "gimnaziu": ["ro_gimnaziu_llr.md"],
    },
    "matematica": {
        "primar_cp_ii": ["ro_primar_mem_cp_ii.md"],
        "primar_iii_iv": ["ro_primar_mate_iii_iv.md"],
        "gimnaziu": ["ro_gimnaziu_mate.md"],
    },
    "fizica": {"gimnaziu": ["ro_gimnaziu_fizica.md"]},
    "chimie": {"gimnaziu": ["ro_gimnaziu_chimie.md"]},
    "biologie": {"gimnaziu": ["ro_gimnaziu_biologie.md"]},
    "istorie": {"gimnaziu": ["ro_gimnaziu_istorie.md"]},
    "geografie": {"gimnaziu": ["ro_gimnaziu_geografie.md"]},
    "educatie_sociala": {"gimnaziu": ["ro_gimnaziu_ed_sociala.md"]},
    "informatica": {"gimnaziu": ["ro_gimnaziu_informatica.md"]},
    "consiliere": {"gimnaziu": ["ro_gimnaziu_consiliere.md"]},
    "educatie_fizica": {"gimnaziu": ["ro_gimnaziu_ed_fizica.md"]},
    "plan_cadru": {
        "primar": ["ro_primar_plan_cadru.md"],
        "gimnaziu": [],  # scanned PDF had no extractable text
    },
}

DISCIPLINE_ALIASES = {
    "llr": "llr",
    "limba romana": "llr",
    "limba română": "llr",
    "limba si literatura romana": "llr",
    "limba și literatura română": "llr",
    "comunicare in limba romana": "llr",
    "comunicare în limba română": "llr",
    "romana": "llr",
    "română": "llr",
    "mate": "matematica",
    "matematica": "matematica",
    "matematică": "matematica",
    "matematica si explorarea mediului": "matematica",
    "matematică și explorarea mediului": "matematica",
    "mem": "matematica",
    "fizica": "fizica",
    "fizică": "fizica",
    "chimie": "chimie",
    "biologie": "biologie",
    "istorie": "istorie",
    "geografie": "geografie",
    "educatie sociala": "educatie_sociala",
    "educație socială": "educatie_sociala",
    "sociala": "educatie_sociala",
    "informatica": "informatica",
    "informatică": "informatica",
    "tic": "informatica",
    "informatica si tic": "informatica",
    "consiliere": "consiliere",
    "dezvoltare personala": "consiliere",
    "educatie fizica": "educatie_fizica",
    "educație fizică": "educatie_fizica",
    "sport": "educatie_fizica",
    "plan cadru": "plan_cadru",
    "plan-cadru": "plan_cadru",
}


def normalize_class(clasa: str) -> str:
    key = (clasa or "").strip().lower().replace("clasa", "").replace("a ", "").replace("-a", "")
    key = key.replace(".", "").replace(" ", "")
    return CLASS_ALIASES.get(key, key)


def normalize_discipline(discipline: str) -> str:
    key = " ".join((discipline or "").strip().lower().split())
    if key in DISCIPLINE_ALIASES:
        return DISCIPLINE_ALIASES[key]
    # fuzzy contains
    for alias, canon in DISCIPLINE_ALIASES.items():
        if alias in key or key in alias:
            return canon
    return key.replace(" ", "_")


def class_band(clasa_norm: str) -> str:
    if clasa_norm in {"cp", "1", "2"}:
        return "primar_cp_ii"
    if clasa_norm in {"3", "4"}:
        return "primar_iii_iv"
    if clasa_norm in {"5", "6", "7", "8"}:
        return "gimnaziu"
    if clasa_norm in {"primar"}:
        return "primar"
    return "gimnaziu"


def resolve_sources(discipline: str, clasa: str) -> dict:
    disc = normalize_discipline(discipline)
    cls = normalize_class(clasa)
    band = class_band(cls)
    by_disc = DISCIPLINE_SOURCES.get(disc, {})
    sources = list(by_disc.get(band) or [])
    if not sources and disc == "plan_cadru":
        sources = list(by_disc.get("primar") or [])
        band = "primar"
    # fallback: any sources for discipline
    if not sources:
        for files in by_disc.values():
            sources.extend(files)
        sources = sorted(set(sources))
    return {
        "discipline": disc,
        "clasa": cls,
        "band": band,
        "sources": sources,
        "known_disciplines": sorted(DISCIPLINE_SOURCES.keys()),
    }
