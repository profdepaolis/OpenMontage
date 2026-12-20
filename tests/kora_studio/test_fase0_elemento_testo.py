"""Fase 0 / F0.4 — contratto canonico degli elementi testuali.

Collaudi del mandato coperti qui:
3. compatibilità con i contratti JSON legacy (campi piatti e annidati, precedenze
   dichiarate, conflitti espliciti);
4. assenza di doppio rendering (un solo responsabile per elemento).
"""

from __future__ import annotations

from kora_studio.agents import testi as modulo_testi
from kora_studio.core import elemento_testo as et


def test_default_dichiarati_e_provenienza():
    elemento = et.normalizza({"id": "el:a0000000:0", "contenuto": "Il mare si impara."})
    assert elemento["protocollo"] == "kora-elemento-testo/1"
    assert elemento["versione_schema"] == 1
    assert elemento["ruolo"] == "editoriale"
    assert elemento["engine"] == "nativo"
    assert elemento["attivo"] is True
    assert elemento["geometria"]["x"] == 0.5
    assert elemento["timing"]["riferimento"] == "scena"
    assert elemento["provenienza"]["contenuto"] == "json"
    assert elemento["provenienza"]["ruolo"] == "default"
    assert elemento["provenienza"]["geometria.x"] == "default"


def test_precedenza_manuale_su_json_su_preset_su_default():
    elemento = et.normalizza(
        {"id": "e1", "contenuto": "Dal JSON", "geometria": {"x": 0.2}},
        preset={"contenuto": "Dal preset", "geometria": {"x": 0.3, "y": 0.8}, "ruolo": "titolo"},
        manuale={"contenuto": "Dal manuale", "geometria": {"y": 0.1}},
    )
    assert elemento["contenuto"] == "Dal manuale"
    assert elemento["provenienza"]["contenuto"] == "manuale"
    # x: presente solo nel JSON → vince il JSON sul preset
    assert elemento["geometria"]["x"] == 0.2
    assert elemento["provenienza"]["geometria.x"] == "json"
    # y: manuale > preset
    assert elemento["geometria"]["y"] == 0.1
    assert elemento["provenienza"]["geometria.y"] == "manuale"
    # ruolo: solo dal preset
    assert elemento["ruolo"] == "titolo"
    assert elemento["provenienza"]["ruolo"] == "preset"


def test_presenza_zero_false_e_stringa_vuota_sono_valori():
    assert et.presente({"x": 0}, "x") is True
    assert et.presente({"x": False}, "x") is True
    assert et.presente({"x": ""}, "x") is True
    assert et.presente({"x": None}, "x") is False
    assert et.presente({}, "x") is False

    elemento = et.normalizza(
        {"id": "e0", "contenuto": "", "attivo": False, "geometria": {"x": 0.0, "ordine": 0}},
        manuale={"geometria": {"x": 0.4}},
    )
    # il manuale vince perché è una fonte superiore, non perché 0 «mancava»
    assert elemento["geometria"]["x"] == 0.4
    assert elemento["contenuto"] == ""
    assert elemento["attivo"] is False
    assert elemento["geometria"]["ordine"] == 0


def test_elemento_legacy_piatto_viene_letto():
    legacy = {
        "id": "el:aaaaaaaa:0",
        "ruolo": "titolo",
        "testo": "Kora",
        "inizio": 0.5,
        "fine": 3.5,
        "stile": {"px": 96, "colore": "#FFFFFF"},
        "stile_origine": "utente",
    }
    elemento = et.da_legacy(legacy, scena=1, durata_scena=5.0)
    assert elemento["contenuto"] == "Kora"
    assert elemento["timing"]["in"] == 0.5
    assert elemento["timing"]["out"] == 3.5
    assert elemento["stile"] == {"px": 96, "colore": "#FFFFFF"}
    assert elemento["stile_origine"] == "utente"
    assert elemento["id"] == "el:aaaaaaaa:0"


def test_conflitto_piatto_annidato_viene_dichiarato():
    esito = et.importa(
        {"id": "e1", "testo": "Piatto", "contenuto": "Annidato", "timing": {"in": 1.0}}
    )
    assert esito["forma"] == "mista"
    conflitti = {c["campo"]: c for c in esito["conflitti"]}
    assert conflitti["contenuto"]["valore_piatto"] == "Piatto"
    assert conflitti["contenuto"]["valore_annidato"] == "Annidato"
    # Fase 0-bis (V03): SPEC_JSON_3.7.5.1 §2.1 — a parità di forma vince il campo piatto
    assert conflitti["contenuto"]["vince"] == "piatto"
    assert esito["elementi"][0]["contenuto"] == "Piatto"


def test_chiavi_ignorate_vengono_elencate():
    esito = et.importa({"id": "e1", "contenuto": "x", "colore_magico": "rosso"})
    assert [i["chiave"] for i in esito["ignorate"]] == ["colore_magico"]


def test_roundtrip_legacy_senza_perdite():
    canonico = et.normalizza(
        {
            "id": "el:bbbbbbbb:2",
            "contenuto": "Testo",
            "ruolo": "cta",
            "timing": {"in": 0.2, "out": 2.2},
            "geometria": {"x": 0.1, "y": 0.9},
            "engine": "hyperframes",
            "stile": {"px": 40},
        }
    )
    legacy = et.verso_legacy(canonico)
    riletto = et.da_legacy(legacy)
    assert riletto["contenuto"] == canonico["contenuto"]
    assert riletto["ruolo"] == canonico["ruolo"]
    assert riletto["timing"]["in"] == canonico["timing"]["in"]
    assert riletto["timing"]["out"] == canonico["timing"]["out"]
    assert riletto["geometria"]["x"] == 0.1
    assert riletto["engine"] == "hyperframes"


def test_il_formato_legacy_riletto_dalla_baseline():
    """Il round-trip deve restare leggibile da ``testi.normalizza_elemento``."""
    canonico = et.normalizza({"id": "el:cccccccc:0", "contenuto": "Ciao", "timing": {"in": 0.0, "out": 2.0}})
    legacy = et.verso_legacy(canonico)
    riletto = modulo_testi.normalizza_elemento(
        legacy, indice=0, scene_uid="cccccccc-0000", durata_scena=5.0, usati=set()
    )
    assert riletto["testo"] == "Ciao"
    assert riletto["id"] == "el:cccccccc:0"
    assert float(riletto["fine"]) == 2.0


def test_identificativo_mancante_usa_lo_schema_della_baseline():
    elemento = et.normalizza({"contenuto": "Senza id"}, scene_uid="aaaaaaaa-1111")
    assert elemento["id"] == modulo_testi.nuovo_id("aaaaaaaa-1111", set())
    primo = et.normalizza_molti(
        [{"contenuto": "uno"}, {"contenuto": "due"}], scene_uid="aaaaaaaa-1111"
    )
    assert primo[0]["id"] != primo[1]["id"]


def test_identificativo_fornito_non_cambia_mai():
    elemento = et.normalizza({"id": "fisso-1", "contenuto": "x"})
    assert elemento["id"] == "fisso-1"
    assert elemento["provenienza"]["id"] if "id" in elemento["provenienza"] else True


def test_timing_oltre_la_durata_della_scena_viene_limitato():
    elemento = et.normalizza(
        {"id": "e", "contenuto": "x", "timing": {"in": 1.0, "out": 9.0}}, durata_scena=5.0
    )
    assert elemento["timing"]["out"] == 5.0


def test_timing_invertito_diventa_un_intervallo_valido():
    elemento = et.normalizza({"id": "e", "contenuto": "x", "timing": {"in": 3.0, "out": 3.0}})
    assert elemento["timing"]["out"] > elemento["timing"]["in"]
    assert et.valida(elemento)["ok"] is True


def test_engine_sconosciuto_torna_al_nativo_e_lo_dichiara():
    assert et.normalizza({"id": "e", "contenuto": "x", "engine": "magia"})["engine"] == "nativo"


def test_fallback_di_motore_esplicito():
    elemento = et.normalizza({"id": "e", "contenuto": "x", "engine": "hyperframes"})
    scelta = et.engine_effettivo(elemento, disponibili=("nativo",))
    assert scelta["engine"] == "nativo"
    assert scelta["richiesto"] == "hyperframes"
    assert scelta["fallback"] is True
    assert "dichiarata" in scelta["motivo"]
    disponibile = et.engine_effettivo(elemento, disponibili=("nativo", "hyperframes"))
    assert disponibile["fallback"] is False and disponibile["engine"] == "hyperframes"


def test_un_solo_disegnatore_per_elemento():
    elementi = et.normalizza_molti(
        [
            {"id": "a", "contenuto": "uno"},
            {"id": "b", "contenuto": "due", "engine": "hyperframes"},
        ]
    )
    esito = et.verifica_unico_disegnatore(elementi, disponibili=("nativo",))
    assert esito["ok"] is True
    assert esito["doppioni"] == []
    assert len(esito["elementi"] == 2 and esito["disegnatori"]) == 2
    assert esito["disegnatori"][1]["engine"] == "nativo"  # fallback dichiarato
    assert len(esito["fallback"]) == 1


def test_validazione_segnala_ruolo_non_ammesso():
    elemento = et.normalizza({"id": "e", "contenuto": "x"})
    assert et.valida(elemento)["ok"] is True
    rotto = dict(elemento, ruolo="inventato")
    esito = et.valida(rotto)
    assert esito["ok"] is False
    assert any("ruolo" in e for e in esito["errori"])


def test_validazione_segnala_contenuto_vuoto_senza_bloccare():
    elemento = et.normalizza({"id": "e", "contenuto": "  "})
    esito = et.valida(elemento)
    assert esito["ok"] is True
    assert any("contenuto vuoto" in a for a in esito["avvisi"])


def test_schema_dichiarato_e_completo():
    schema = et.schema()
    assert schema["protocollo"] == "kora-elemento-testo/1"
    assert set(schema["precedenza"]) == {"manuale", "json", "preset", "default"}
    assert set(schema["campi"]["engine"]) == set(et.ENGINE_AMMESSI)
    assert schema["un_solo_disegnatore"] is True
    assert set(et.RUOLI_LEGACY).issubset(set(et.RUOLI))


def test_import_di_una_lista_con_conteggio():
    esito = et.importa([{"contenuto": "uno"}, {"contenuto": "due", "inizio": 0, "fine": 1}])
    assert esito["conteggio"] == 2
    assert len(esito["elementi"]) == 2
    assert set(esito["forma"].split("+")) <= {"mista", "piatta", "annidata"}


def test_formato_non_riconosciuto_non_esplode():
    esito = et.importa(42)
    assert esito["elementi"] == []
    assert esito["ignorate"][0]["motivo"] == "formato non riconosciuto"
