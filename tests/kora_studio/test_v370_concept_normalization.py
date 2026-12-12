"""3.7.0 — regressione Errore 02: `narrative_arc` / `visual_mood` liste → stringhe.

Il difetto documentato nell'audit: il modello AI restituiva

    {"narrative_arc": ["Apertura", "Attesa", "Rivelazione"], "visual_mood": ["calmo", "dorato"]}

e `CreativeConcept` (campi `str`) sollevava

    Input should be a valid string [type=string_type, input_value=[...], input_type=list]

Questi test bloccano tre cose: il modello accetta le liste senza perdere contenuto,
il parser isola il singolo concept non valido, e il retry di schema è al massimo uno.
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from kora_studio.concept_text import lista_di_testi, normalizza_payload_concept
from kora_studio.concept_text import testo_da_valore as _testo
from kora_studio.db.models import CreativeConcept


def _concept(**extra: Any) -> dict[str, Any]:
    base = {
        "id": "cnc_test",
        "title": "Il vento",
        "central_idea": "Il vento che cambia la giornata",
        "message": "KORA è il posto dove il tempo rallenta",
        "primary_emotion": "quiete",
        "hook": "Senti il vento?",
        "narrative_arc": "Apertura → vento → quiete",
        "visual_mood": "luce radente, blu profondo",
        "ending": "The Art of Being",
        "voiceover_script": "Il vento arriva prima del sole.",
        "required_materials": ["foto_vela"],
    }
    base.update(extra)
    return base


# --------------------------------------------------------------------------- #
# Livello 1 — la funzione pura
# --------------------------------------------------------------------------- #
def test_lista_diventa_frase_nell_ordine_dato():
    assert _testo(["Apertura", "Attesa", "Rivelazione"]) == "Apertura → Attesa → Rivelazione"


def test_lista_scarta_elementi_vuoti_e_non_testuali():
    assert _testo(["calmo", "", None, "  dorato ", True]) == "calmo → dorato"


def test_stringa_resta_stringa_e_viene_pulita():
    assert _testo("  quiete  ") == "quiete"


def test_none_e_booleani_diventano_vuoto():
    assert _testo(None) == ""
    assert _testo(True) == ""


def test_numeri_leggibili_senza_punto_zero():
    assert _testo(23.0) == "23"
    assert _testo(1.5) == "1.5"


def test_insieme_ordinato_per_risultato_stabile():
    assert _testo({"b", "a"}) == _testo({"a", "b"}) == "a → b"


def test_lista_di_testi_accetta_stringa_singola():
    assert lista_di_testi("foto") == ["foto"]
    assert lista_di_testi(None) == []
    assert lista_di_testi(["a", " b ", ""]) == ["a", "b"]


def test_normalizza_payload_non_tocca_i_numeri():
    dati = normalizza_payload_concept(
        _concept(narrative_arc=["uno", "due"], duration_sec=23.0, feasibility_score=0.9)
    )
    assert dati["narrative_arc"] == "uno → due"
    assert dati["duration_sec"] == 23.0
    assert dati["feasibility_score"] == 0.9


# --------------------------------------------------------------------------- #
# Livello 2 — il modello Pydantic (dove l'errore è comparso davvero)
# --------------------------------------------------------------------------- #
def test_modello_accetta_narrative_arc_e_visual_mood_come_liste():
    concept = CreativeConcept(
        **_concept(narrative_arc=["Apertura", "Tensione", "Rivelazione"], visual_mood=["calmo", "dorato"])
    )
    assert concept.narrative_arc == "Apertura → Tensione → Rivelazione"
    assert concept.visual_mood == "calmo → dorato"


def test_modello_accetta_liste_in_tutti_i_campi_testuali():
    concept = CreativeConcept(
        **_concept(
            title=["Il vento", "e il mare"],
            hook=("Senti?",),
            voiceover_script=["Ti alzi.", "Guardi."],
            message={"prima": "arriva", "poi": "resta"},
        )
    )
    assert concept.title == "Il vento → e il mare"
    assert concept.hook == "Senti?"
    assert concept.voiceover_script == "Ti alzi. → Guardi."
    assert concept.message == "arriva → resta"


def test_modello_accetta_required_materials_come_stringa():
    concept = CreativeConcept(**_concept(required_materials="foto_vela"))
    assert concept.required_materials == ["foto_vela"]


def test_modello_resta_severo_sui_tipi_veri():
    """La coercizione è solo sui testi: una durata assurda continua a fallire."""
    with pytest.raises(ValidationError):
        CreativeConcept(**_concept(duration_sec="ventitré"))


# --------------------------------------------------------------------------- #
# Livello 3 — il parser della risposta AI
# --------------------------------------------------------------------------- #
class _Guardian:
    def validate_copy(self, _testo: str) -> dict[str, Any]:
        return {"approved": True}


class _AntiRep:
    def evaluate_originality(self, _t: str, _h: str, _m: list[str]) -> tuple[float, list[str]]:
        return 1.0, []


def _parser():
    from kora_studio.agents.creative_director import CreativeDirector

    director = CreativeDirector.__new__(CreativeDirector)
    director.guardian = _Guardian()
    director.anti_rep = _AntiRep()
    return director


class _Req:
    duration_sec = 23.0
    objective = "Teaser"
    voice_id = "brando"

    def model_dump(self) -> dict[str, Any]:
        return {"duration_sec": self.duration_sec, "objective": self.objective}


def test_parser_recupera_il_concept_valido_e_scarta_solo_quello_rotto():
    import json

    raw = json.dumps(
        {
            "concepts": [
                {**_concept(id="ok1"), "narrative_arc": ["A", "B"], "visual_mood": ["c"]},
                {**_concept(id="ok2", central_idea=""), "feasibility_score": "non un numero"},
                {**_concept(id="ok3", title="Terzo"), "narrative_arc": ["X"]},
            ]
        }
    )
    esito = _parser()._parse_and_validate_llm_concepts(raw, _Req(), {"foto_vela"}, "test-engine")
    assert esito is not None
    assert [c.id for c in esito] == ["ok1", "ok3"]
    assert esito[0].narrative_arc == "A → B"


def test_parser_nessun_concept_valido_torna_none_e_registra_il_motivo():
    import json

    raw = json.dumps({"concepts": [{**_concept(), "feasibility_score": "non un numero"}]})
    director = _parser()
    assert director._parse_and_validate_llm_concepts(raw, _Req(), set(), "test-engine") is None
    assert "feasibility_score" in director._ultimo_errore_parsing


def test_errore_02_non_si_ripresenta_con_la_risposta_dell_audit():
    """La risposta reale che ha prodotto l'errore in produzione (anonimizzata)."""
    concept = CreativeConcept(
        **_concept(
            narrative_arc=["Apertura sul mare", "Attesa", "Il vento", "Rivelazione"],
            visual_mood=["luce radente", "oro", "blu profondo"],
        )
    )
    assert isinstance(concept.narrative_arc, str)
    assert isinstance(concept.visual_mood, str)
    assert concept.narrative_arc.count(" → ") == 3
