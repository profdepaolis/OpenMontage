"""3.7.4.2 — riproduzione dei difetti del Typography Studio segnalati sul Mac.

Si esegue con l'interprete dell'applicazione, su un ambiente isolato (nessun dato
dell'utente, nessuna chiamata Cartesia):

    .venv/bin/python tools/audit_3742/riproduzione_tipografia.py

Ogni prova stampa il comportamento **osservato** e quello atteso. L'uscita non è
un'opinione: gli stessi passaggi vengono rifatti dai test in
`tests/kora_studio/test_v3742_tipografia_manuale.py` dopo la correzione.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RADICE))

BASE = Path(tempfile.mkdtemp(prefix="kora_3742_repro_"))
os.environ["KORA_DATA_DIR"] = str(BASE / "kora_data")
(BASE / "kora_data").mkdir(parents=True, exist_ok=True)

from fastapi.testclient import TestClient  # noqa: E402

ESITI: list[tuple[str, bool, str]] = []


def prova(titolo: str, ok: bool, dettaglio: str) -> None:
    ESITI.append((titolo, bool(ok), dettaglio))
    print(f"[{'OK   ' if ok else 'DIFETTO'}] {titolo}\n           {dettaglio}")


def _client() -> TestClient:
    from kora_studio.api.app import create_app

    app = create_app(db_path=BASE / "kora_data" / "kora_studio.db", auto_seed=False)
    return TestClient(app, headers={"X-Kora-Local": "1"})


FIXTURE = RADICE / "tools" / "audit_3723" / "teaser01_originale.json"


def _progetto(client: TestClient) -> str:
    """Il progetto del caso reale, con lo storyboard del Teaser 01.

    Le scene arrivano dalla fixture del collaudo (la stessa del Mac): il
    pannello non inventa testi, li riceve come dal montaggio.
    """
    from kora_studio import reel_spec
    from kora_studio.agents.director import KoraDirector
    from kora_studio.db.database import Database

    dati = json.loads(FIXTURE.read_text(encoding="utf-8"))
    normalizzato = reel_spec.normalizza(dati)
    scene = reel_spec.costruisci_scene(normalizzato)
    director = KoraDirector(db=Database(BASE / "kora_data" / "kora_studio.db"))
    creato = director.create_project(
        title="Teaser 01 · Il vento",
        theme=normalizzato["progetto"]["tema"],
        mode="theme",
        preset=normalizzato["progetto"]["preset"],
        production_mode=normalizzato["progetto"]["produzione"],
        voice_id=normalizzato["progetto"]["voce"],
        target_duration_sec=normalizzato["progetto"]["durata_secondi"],
        concept=None,
        preferences={
            "origine": "riproduzione_3.7.4.2",
            "senza_voce": True,
            "senza_audio": True,
            "reel_spec": {"testi_contrasto": normalizzato.get("testi_contrasto") or {}},
        },
        prebuilt_scenes=scene,
    )
    return creato["id"]


def main() -> int:
    client = _client()
    pid = _progetto(client)

    # ------------------------------------------------------------------ 1 #
    # Uno stile "già modificato" dall'utente: dimensione, peso, geometria,
    # ombra e contorno. Poi l'utente passa al colore manuale HEX.
    cliente = {
        "dimensione": 120,
        "peso": 700,
        "x": 40,
        "y": -60,
        "ombra": {"attiva": True, "opacita": 0.7, "offset": 6, "raggio": 12},
        "contorno": {"attivo": True, "colore": "#224C66", "spessore": 4},
    }
    esito = client.put(f"/api/tipografia/{pid}", json={"globale": cliente, "motivo": "riproduzione"})
    assert esito.status_code == 200, esito.text
    prima = esito.json()["globale"]

    esito = client.put(
        f"/api/tipografia/{pid}",
        json={"contrasto": {"automatico": False, "colore": "#224C66"}, "motivo": "colore manuale"},
    )
    assert esito.status_code == 200, esito.text
    dopo = esito.json()["globale"]
    persi = {k: (prima.get(k), dopo.get(k)) for k in cliente if prima.get(k) != dopo.get(k)}
    prova(
        "1 · il colore manuale non azzera gli altri parametri",
        not persi,
        f"persi o cambiati: {json.dumps(persi, ensure_ascii=False)}" if persi else "tutti i valori restano",
    )

    # ------------------------------------------------------------------ 2 #
    # Modalità manuale, scena con fondo chiaro: il motore non deve accendere
    # da sé gradiente, scrim o sfondo. Deve solo dichiarare il contrasto.
    decisione = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={"scena": 3, "indice": 0, "override_testo": {}, "secondo": 1.0},
    )
    dati = decisione.json()
    contrasto = (dati.get("contrasto") or {}) if isinstance(dati, dict) else {}
    accessi = {
        "gradiente.attivo": (contrasto.get("gradiente") or {}).get("attivo"),
        "sfondo.attivo": (contrasto.get("sfondo") or {}).get("attivo"),
        "intervento": contrasto.get("intervento"),
    }
    imposto = bool(accessi["gradiente.attivo"]) or bool(accessi["sfondo.attivo"])
    prova(
        "2 · in manuale il motore non impone gradiente né scrim",
        not imposto,
        f"gradiente={accessi['gradiente.attivo']} sfondo={accessi['sfondo.attivo']} "
        f"intervento={accessi['intervento']} · strategia={contrasto.get('strategia')}",
    )

    # ------------------------------------------------------------------ 3 #
    # Lo scrim dichiarato «spento» dall'utente deve restare spento.
    client.put(
        f"/api/tipografia/{pid}",
        json={
            "contrasto": {
                "automatico": False,
                "colore": "#224C66",
                "sfondo": {"attivo": False, "consentito": False, "opacita": 0.3},
                "gradiente": {"attivo": False, "consentito": False, "opacita": 0.2},
            },
            "motivo": "scrim spento dall'utente",
        },
    )
    dati = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={"scena": 3, "indice": 0, "override_testo": {}, "secondo": 1.0},
    ).json()
    contrasto = (dati.get("contrasto") or {}) if isinstance(dati, dict) else {}
    prova(
        "3 · lo scrim disattivato resta spento",
        not (contrasto.get("sfondo") or {}).get("attivo"),
        f"sfondo.attivo={(contrasto.get('sfondo') or {}).get('attivo')} · "
        f"intervento={contrasto.get('intervento')}",
    )

    # ------------------------------------------------------------------ 4 #
    # Persistenza ai tre livelli, con un solo campo per volta.
    client.put(f"/api/tipografia/{pid}", json={"globale": {"dimensione": 64}, "motivo": "progetto"})
    client.put(
        f"/api/tipografia/{pid}",
        json={"scene": {"3": {"stile": {"posizione": "top"}}}, "motivo": "scena 3"},
    )
    client.put(
        f"/api/tipografia/{pid}",
        json={"scene": {"3": {"testi": {"0": {"colore": "#FFC400"}}}}, "motivo": "testo"},
    )
    stato = client.get(f"/api/tipografia/{pid}").json()
    scena2 = next(s for s in stato["scene"] if s["scene_number"] == 3)
    testo0 = scena2["testi"][0]
    tre_livelli = (
        stato["globale"].get("dimensione") == 64
        and (scena2.get("override_scena") or {}).get("posizione") == "top"
        and (testo0.get("stile") or {}).get("colore") == "#FFC400"
        # il testo eredita ciò che non ha dichiarato
        and (testo0.get("stile") or {}).get("dimensione") == 64
        and (testo0.get("stile") or {}).get("posizione") == "top"
        and testo0.get("provenienza", {}).get("colore") == "elemento"
        and testo0.get("provenienza", {}).get("posizione") == "scena"
    )
    prova(
        "4 · progetto, scena e testo si sommano senza azzerarsi",
        tre_livelli,
        f"globale.dimensione={stato['globale'].get('dimensione')} · "
        f"scena3.posizione={(scena2.get('override_scena') or {}).get('posizione')} · "
        f"testo.colore={(testo0.get('stile') or {}).get('colore')} · "
        f"provenienza={testo0.get('provenienza')}",
    )

    # ------------------------------------------------------------------ 5 #
    # Le strategie devono essere scelte, non un elenco informativo.
    strategie = [s.get("id") for s in stato.get("strategie") or []]
    controllabili = bool(stato.get("strategie_interattive"))
    prova(
        "5 · le strategie ammesse sono controllabili",
        controllabili,
        f"strategie={strategie} · interattive={stato.get('strategie_interattive')}",
    )

    # ------------------------------------------------------------------ 6 #
    # Il difetto vero, quello visto sul Mac: con un fondo **misurabile** e un
    # colore scelto a mano, il motore accendeva lo scrim lo stesso. La causa:
    # il montaggio copiava `contrasto.automatico: true` dentro ogni testo, e
    # quel default scavalcava la modalità manuale del progetto.
    from PIL import Image

    from kora_studio.agents import text_contrast as _tc
    from kora_studio.agents.director import KoraDirector as _KD
    from kora_studio.db.database import Database as _DB

    director = _KD(db=_DB(BASE / "kora_data" / "kora_studio.db"))
    chiaro = BASE / "fondo_chiaro.png"
    Image.new("RGB", (1080, 1920), (238, 232, 220)).save(chiaro)
    asset = director.vault.ingest_file(
        chiaro, origin="riproduzione", category="Collaudo", tags=["collaudo"]
    )
    _proj, scene_db = director._project_scenes(pid)
    for scena in scene_db:
        if int(scena.scene_number) == 3:
            scena.selected_asset_id = str(asset["id"])
    director._persist_scenes(pid, scene_db, "fondo chiaro per la riproduzione")

    client.put(
        f"/api/tipografia/{pid}",
        json={
            "globale": {"dimensione": 70, "posizione": "center"},
            "contrasto": {
                "automatico": False,
                "colore": "#F7F3EA",
                "rapporto_minimo": 4.5,
                "correzioni_automatiche": False,
            },
            "motivo": "manuale su fondo chiaro",
        },
    )
    manuale = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={"scena": 3, "indice": 0, "override_testo": {}, "secondo": 0.5},
    ).json()
    decisione = manuale.get("contrasto") or {}
    senza_velo = (
        decisione.get("manuale") is True
        and (decisione.get("sfondo") or {}).get("attivo") is False
        and decisione.get("colore_hex") == "#F7F3EA"
        and (decisione.get("intervento") or "nessuno") != "velo"
    )
    prova(
        "6 · colore manuale su fondo chiaro: nessuno scrim imposto",
        senza_velo,
        f"manuale={decisione.get('manuale')} sfondo={(decisione.get('sfondo') or {}).get('attivo')} "
        f"intervento={decisione.get('intervento')} colore={decisione.get('colore_hex')}",
    )

    # con le correzioni accese dal pannello il velo è ammesso: è una scelta
    acceso = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={
            "scena": 3,
            "indice": 0,
            "override_testo": {"contrasto": {**decisione.get("richiesta", {}), "automatico": False, "colore": "#F7F3EA", "correzioni_automatiche": True}},
            "secondo": 0.5,
        },
    ).json()
    d2 = acceso.get("contrasto") or {}
    prova(
        "6b · correzioni accese a mano: il velo torna disponibile",
        d2.get("correzioni_automatiche") is True,
        f"correzioni={d2.get('correzioni_automatiche')} intervento={d2.get('intervento')} "
        f"sfondo={(d2.get('sfondo') or {}).get('attivo')}",
    )

    # ------------------------------------------------------------------ 7 #
    # Un override **vuoto** non deve cancellare lo stile salvato.
    salvato = client.put(
        f"/api/tipografia/{pid}",
        json={
            "scene": {
                "3": {
                    "testi": {
                        "0": {
                            "contrasto": {
                                "automatico": False,
                                "colore": "#FFC400",
                                "correzioni_automatiche": False,
                            }
                        }
                    }
                }
            },
            "motivo": "colore salvato sul testo",
        },
    ).json()
    dopo_vuoto = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={"scena": 3, "indice": 0, "override_testo": {}, "secondo": 0.5},
    ).json()
    d3 = dopo_vuoto.get("contrasto") or {}
    prova(
        "7 · l'anteprima con override vuoto rispetta lo stile salvato",
        d3.get("colore_hex") == "#FFC400" and d3.get("manuale") is True,
        f"colore={d3.get('colore_hex')} manuale={d3.get('manuale')} "
        f"intervento={d3.get('intervento')}",
    )

    print()
    fallite = [titolo for titolo, ok, _ in ESITI if not ok]
    print(f"{len(ESITI) - len(fallite)}/{len(ESITI)} prove superate · cartella {BASE}")
    if fallite:
        print("difetti riprodotti: " + "; ".join(fallite))
    return 0 if not fallite else 1


if __name__ == "__main__":
    raise SystemExit(main())
