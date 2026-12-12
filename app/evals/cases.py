"""Golden questions for the Romanian school professor assistant (CP–VIII)."""

from typing import TypedDict


class EvalCase(TypedDict):
    id: str
    question: str
    must_mention: list[str]
    theme: str


CASES: list[EvalCase] = [
    {
        "id": "competente_llr_gimnaziu",
        "theme": "consultare programă",
        "question": (
            "Sunt profesoară de Limba și literatura română la clasa a VII-a. "
            "Care sunt competențele generale din programa oficială pentru clasele V–VIII "
            "și cum le-aș formula pe scurt elevilor?"
        ),
        "must_mention": ["competen", "limb", "literat"],
    },
    {
        "id": "continuturi_mate_primar",
        "theme": "planificare unitate",
        "question": (
            "Pregătesc o unitate de Matematică la clasa a IV-a. "
            "Ce tipuri de conținuturi prevede programa pentru clasele a III-a și a IV-a "
            "și ce aș putea include într-o săptămână de predare?"
        ),
        "must_mention": ["matematic", "conținut"],
    },
    {
        "id": "plan_cadru_ore_primar",
        "theme": "plan-cadru",
        "question": (
            "Ca învățător, vreau să știu ce spune planul-cadru pentru învățământul primar "
            "despre numărul de ore și organizarea disciplinelor. "
            "Rezumă clar ce e relevant pentru planificarea săptămânală."
        ),
        "must_mention": ["ore", "primar"],
    },
    {
        "id": "sugestii_metodologice_biologie",
        "theme": "metodică",
        "question": (
            "Predau Biologie la gimnaziu. Ce sugestii metodologice sau tipuri de activități "
            "apar în programa de Biologie (V–VIII) pe care le pot folosi la clasă?"
        ),
        "must_mention": ["biologie", "activit"],
    },
    {
        "id": "aliniere_lectie_istorie",
        "theme": "aliniere lecție",
        "question": (
            "Am acest draft de lecție la Istorie, clasa a VI-a: "
            "„Elevii citesc un text scurt despre Roma antică, completează o hartă simplă "
            "și discută rolul legilor.” "
            "Ce ar trebui să verific în programa de Istorie ca să fiu aliniat la competențe "
            "și conținuturi? Dă-mi puncte concrete de verificare."
        ),
        "must_mention": ["istorie", "competen"],
    },
]

GROUNDEDNESS_THRESHOLD = 3.5
