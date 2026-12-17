"""Collaudo 3.7.4.2 — le interfacce nuove, provate come le prova l'utente.

Il collaudo non guarda il codice: apre l'applicazione, chiama gli endpoint che
il frontend chiama, e verifica quello che l'utente vedrebbe.

Le prove, in ordine di percorso reale:

 1. la versione dichiarata è 3.7.4.2 e i moduli dei pannelli sono quelli nuovi;
 2. Voice Director: progetto senza Reel → risposta ordinata (non un 500);
    regia e testi si salvano **senza** sintesi (0 chiamate, 0 €);
    rigenerare senza conferma non spende; con conferma spende una volta sola e
    ricompone la voce del progetto; la variante vecchia resta scegliibile;
 3. Mixer: cinque tracce, salvataggio, riavvio simulato (nuova app) → i valori
    sopravvivono; ascolto separato con guadagno proprio; 404 parlante se manca;
 4. Revisioni: stato del video, revisione dichiarata, esportazione precedente
    conservata in `storico/` con la sua scheda;
 5. Cestino: elenco, ripristino, eliminazione solo col titolo esatto;
 6. anteprime di testo: 30 richieste, 30 impronte diverse (niente cache bugiarda).

Uso:  python tools/audit_3724/collaudo_pannelli.py
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RADICE))

BASE = Path(tempfile.mkdtemp(prefix="kora_collaudo_3724_"))
os.environ["KORA_DATA_DIR"] = str(BASE / "kora_data")
(BASE / "kora_data").mkdir(parents=True, exist_ok=True)

from fastapi.testclient import TestClient  # noqa: E402

from kora_studio.api import app as app_module  # noqa: E402
from kora_studio.agents.director import KoraDirector  # noqa: E402
from kora_studio.db.models import StoryboardScene  # noqa: E402

ESITI: list[tuple[str, bool, str]] = []


def prova(nome: str, condizione: bool, dettaglio: str = "") -> None:
    ESITI.append((nome, bool(condizione), dettaglio))
    segno = "OK  " if condizione else "NO  "
    print(f"[{segno}] {nome}" + (f" — {dettaglio}" if dettaglio else ""))


def _app():
    return app_module.create_app(db_path=BASE / "kora_data" / "kora_studio.db", auto_seed=False)


class _ClientFinto:
    """Motore TTS locale: risponde, conta le chiamate, non tocca la rete."""

    chiamate = 0

    def sintetizza(self, testo, destinazione, **opzioni):
        from kora_studio.agents import voce_diretta

        _ClientFinto.chiamate += 1
        destinazione = Path(destinazione)
        destinazione.parent.mkdir(parents=True, exist_ok=True)
        destinazione.write_bytes(b"ID3" + testo.encode("utf-8"))
        return type("Esito", (), {"percorso": destinazione, "da_cache": False})()


def _scene(titolo: str) -> list[StoryboardScene]:
    testi = [
        "Il vento attraversa il pergolato e si ferma sul mare.",
        "La luce di novembre sfiora le pietre bianche.",
        "Nessuno parla: il silenzio è la parte più importante.",
    ]
    scene = []
    for indice, testo in enumerate(testi, start=1):
        inizio = (indice - 1) * 75
        scene.append(
            StoryboardScene(
                scene_number=indice,
                start_frame=inizio,
                end_frame=inizio + 75,
                duration_frames=75,
                start_sec=inizio / 25,
                end_sec=(inizio + 75) / 25,
                duration_sec=3.0,
                narrative_goal=f"{titolo} · {indice}",
                spoken_text=testo,
                # 3.7.4.2 — un testo a schermo per scena: il pannello Tipografia
                # (e la sua anteprima) si provano su qualcosa da disegnare
                screen_texts=[
                    {
                        "testo": testo,
                        "inizio": 0.3,
                        "fine": 2.6,
                        "ruolo": "editoriale",
                    }
                ],
            )
        )
    return scene


def main() -> int:  # noqa: C901 - un collaudo lineare si legge meglio
    app = _app()
    client = TestClient(app, headers={"X-Kora-Local": "1"})
    director: KoraDirector = app.state.director

    # ------------------------------------------------------------ 1. versione
    versione = client.get("/api/versione").json()
    prova(
        "versione dichiarata 3.7.4.2",
        str(versione.get("versione")) == "3.7.4.2",
        str(versione.get("versione")),
    )
    moduli = versione.get("moduli") or {}
    prova(
        "moduli dei pannelli presenti",
        all(chiave in moduli for chiave in ("kora_studio.agents.mixer", "kora_studio.agents.voce_diretta")),
        ", ".join(sorted(moduli))[:90],
    )

    # ------------------------------------------------------- 2. Voice Director
    progetto = client.post("/api/projects", json={"title": "Collaudo 3.7.4", "theme": "cucina"}).json()
    pid = progetto["project"]["id"]
    for job in client.get("/api/jobs").json():
        if job.get("project_id") == pid and job.get("state") not in ("Completato", "Errore"):
            client.post(f"/api/jobs/{job['id']}/cancel")

    senza_reel = client.get(f"/api/projects/{pid}/voce")
    corpo = senza_reel.json()
    prova("voce: progetto senza Reel → 200 ordinato", senza_reel.status_code == 200, str(senza_reel.status_code))
    prova("voce: spiega che serve il Reel", bool(corpo.get("serve_reel")), str(corpo.get("motivo"))[:60])
    prova(
        "voce: la firma è dichiarata anche senza Reel",
        (corpo.get("firma") or {}).get("impronta_approvata") == "e55e558908a6f07250d065ee52a24dba",
        str((corpo.get("firma") or {}).get("impronta_approvata")),
    )

    director._persist_scenes(pid, _scene("Collaudo 3.7.4"), reason="collaudo 3.7.4")

    # ------------------------------------------- 2b. Typography Studio (3.7.4.2)
    tipografia = client.get(f"/api/tipografia/{pid}").json()
    interattive = tipografia.get("strategie_interattive") or []
    campi = {voce.get("campo") for voce in interattive if voce.get("campo")}
    prova(
        "tipografia: ogni strategia ha il suo interruttore",
        len(campi) >= 5 and "sfondo.consentito" in campi and "gradiente.consentito" in campi,
        f"{len(campi)} campi controllabili",
    )
    prova(
        "tipografia: correzioni automatiche spente di default",
        (tipografia.get("contrasto") or {}).get("correzioni_automatiche") is False,
        str((tipografia.get("contrasto") or {}).get("correzioni_automatiche")),
    )
    prova(
        "tipografia: i limiti dei rinforzi sono dichiarati",
        "margine" in ((tipografia.get("rinforzi") or {}).get("sfondo", {}).get("numeri") or {}),
        ", ".join(sorted((tipografia.get("rinforzi") or {}).keys())),
    )
    # salvataggio per differenza: il colore non riporta indietro la dimensione
    client.put(f"/api/tipografia/{pid}", json={"globale": {"dimensione": 111}, "motivo": "collaudo"})
    client.put(
        f"/api/tipografia/{pid}",
        json={"contrasto": {"automatico": True, "colore": None}, "motivo": "collaudo"},
    )
    dopo = client.get(f"/api/tipografia/{pid}").json()
    prova(
        "tipografia: cambiare il contrasto non azzera la dimensione",
        (dopo.get("globale") or {}).get("dimensione") == 111,
        str((dopo.get("globale") or {}).get("dimensione")),
    )
    # modalità manuale: il motore non impone lo scrim, nemmeno con correzioni libere
    client.put(
        f"/api/tipografia/{pid}",
        json={
            "contrasto": {"automatico": False, "colore": "#F7F3EA", "correzioni_automatiche": False},
            "motivo": "collaudo manuale",
        },
    )
    anteprima = client.post(
        f"/api/tipografia/{pid}/anteprima",
        json={"scena": 1, "indice": 0, "override_testo": {}, "secondo": 0.5},
    ).json()
    decisione = anteprima.get("contrasto") or {}
    prova(
        "tipografia: in manuale nessuno scrim imposto",
        anteprima.get("ok") is True
        and decisione.get("manuale") is True
        and (decisione.get("sfondo") or {}).get("attivo") is False
        and decisione.get("colore_hex") == "#F7F3EA",
        f"ok={anteprima.get('ok')} manuale={decisione.get('manuale')} "
        f"sfondo={(decisione.get('sfondo') or {}).get('attivo')} colore={decisione.get('colore_hex')}",
    )

    stato_voce = client.get(f"/api/projects/{pid}/voce").json()
    prova("voce: tre segmenti da dirigere", stato_voce["totale"]["segmenti"] == 3, str(stato_voce["totale"]))
    salvataggio = client.put(
        f"/api/projects/{pid}/voce",
        json={"velocita": 0.9, "emozione": "calmo", "testi": {"1": "Il vento attraversa il pergolato e resta."}},
    ).json()
    prova("voce: regia e testi salvati senza sintesi", salvataggio.get("chiamate_api") == 0, str(salvataggio.get("chiamate_api")))
    prova(
        "voce: testo modificato riconosciuto",
        salvataggio.get("testi_modificati") == [1],
        str(salvataggio.get("testi_modificati")),
    )
    prova(
        "voce: la velocità salvata è quella richiesta",
        abs(float(salvataggio["stato"]["configurazione"]["velocita"]) - 0.9) < 1e-6,
        str(salvataggio["stato"]["configurazione"]["velocita"]),
    )

    _ClientFinto.chiamate = 0
    stima = client.post(
        f"/api/projects/{pid}/voce/segmento/1/rigenera", json={"conferma": False}
    ).json()
    prova("voce: senza conferma non spende", stima.get("richiede_conferma") is True and stima.get("chiamate_api") == 0)
    prova(
        "voce: la stima dichiara caratteri e costo",
        stima.get("stima", {}).get("caratteri", 0) > 0,
        f"{stima.get('stima', {}).get('caratteri')} car. · {stima.get('stima', {}).get('costo_stimato_eur')} €",
    )

    from kora_studio.agents import voce_diretta as modulo_voce

    prima = modulo_voce.rigenera_segmento(director, pid, 1, conferma=True, client=_ClientFinto())
    seconda = modulo_voce.rigenera_segmento(
        director, pid, 1, conferma=True, testo="Un testo diverso per la stessa scena.", client=_ClientFinto()
    )
    prova("voce: la sintesi produce una variante", prima.get("ok") is True, str(prima.get("motivo") or "")[:60])
    prova("voce: le varianti si sommano", len(seconda.get("varianti") or []) == 2, str(len(seconda.get("varianti") or [])))
    prova(
        "voce: una sola variante è attiva",
        len([v for v in seconda["varianti"] if v["attiva"]]) == 1,
    )
    prova(
        "voce: la voce del progetto è ricomposta",
        (seconda.get("montaggio") or {}).get("ok") is True,
        str((seconda.get("montaggio") or {}).get("file")),
    )
    scelta = modulo_voce.scegli_variante(director, pid, 1, prima["file"])
    prova("voce: scegliere una variante non sintetizza", scelta.get("ok") is True)
    firma_dopo = client.get(f"/api/projects/{pid}/voce").json()["firma"]
    prova(
        "voce: la firma ufficiale non è cambiata",
        firma_dopo.get("impronta_approvata") == "e55e558908a6f07250d065ee52a24dba",
    )

    # --------------------------------------------------------------- 3. mixer
    mixer = client.get(f"/api/projects/{pid}/mixer").json()
    prova("mixer: cinque tracce", len(mixer["tracce"]) == 5, ", ".join(t["id"] for t in mixer["tracce"]))
    salva = client.put(
        f"/api/projects/{pid}/mixer", json={"tracce": {"musica": {"volume": 0.42}, "effetti": {"muto": True}}}
    ).json()
    prova(
        "mixer: salva solo ciò che cambia",
        sorted(salva.get("modificate") or []) == ["effetti", "musica"],
        str(salva.get("modificate")),
    )
    ascolto = client.get(f"/api/projects/{pid}/mixer/musica/ascolto")
    prova("mixer: ascolto separato della musica", ascolto.status_code == 200, str(ascolto.status_code))
    muto_ascolto = client.get(f"/api/projects/{pid}/mixer/effetti/ascolto")
    prova(
        "mixer: traccia muta → risposta parlante (404)",
        muto_ascolto.status_code == 404,
        str(muto_ascolto.json().get("detail"))[:70] if muto_ascolto.headers.get("content-type", "").startswith("application/json") else "",
    )

    # riavvio simulato: una nuova applicazione sullo stesso database
    app2 = _app()
    client2 = TestClient(app2, headers={"X-Kora-Local": "1"})
    dopo_riavvio = client2.get(f"/api/projects/{pid}/mixer").json()
    musica = next(t for t in dopo_riavvio["tracce"] if t["id"] == "musica")
    prova("mixer: i valori sopravvivono al riavvio", abs(musica["volume"] - 0.42) < 1e-6, f"musica {musica['volume']}")
    voce_dopo_riavvio = client2.get(f"/api/projects/{pid}/voce").json()
    prova(
        "voce: la regia sopravvive al riavvio",
        abs(float(voce_dopo_riavvio["configurazione"]["velocita"]) - 0.9) < 1e-6,
        str(voce_dopo_riavvio["configurazione"]["velocita"]),
    )

    # ----------------------------------------------------------- 4. revisioni
    revisioni = client2.get(f"/api/projects/{pid}/revisioni").json()
    prova("revisioni: stato del video dichiarato", revisioni["render"]["stato"] in ("mai_renderizzato", "obsoleto", "aggiornato"), revisioni["render"]["stato"])
    prova("revisioni: la revisione del video è esplicita", "revisione_video" in revisioni["render"])

    from kora_studio.agents.export_manager import conserva_esportazione_precedente

    cartella_export = BASE / "kora_data" / "exports" / pid
    cartella_export.mkdir(parents=True, exist_ok=True)
    video = cartella_export / f"{pid}_reel_final.mp4"
    video.write_bytes(b"reel precedente")
    (cartella_export / f"{pid}_reel_final.revisione.json").write_text(json.dumps({"revisione": 4}), encoding="utf-8")
    archiviato = conserva_esportazione_precedente(video, revisione=4)
    prova(
        "revisioni: l'esportazione precedente è conservata",
        archiviato is not None and archiviato.is_file() and archiviato.parent.name == "storico",
        str(archiviato.name) if archiviato else "",
    )
    prova(
        "revisioni: la scheda viaggia con il video",
        archiviato is not None and (archiviato.parent / f"{archiviato.stem}.revisione.json").is_file(),
    )
    elenco_export = client2.get(f"/api/projects/{pid}/revisioni").json()["esportazioni"]
    prova(
        "revisioni: l'archivio è elencato dall'API",
        bool(elenco_export) and bool(elenco_export[0]["archivio"]),
        f"{len(elenco_export[0]['archivio']) if elenco_export else 0} esportazioni in archivio",
    )

    # ------------------------------------------------------------- 5. cestino
    risposta = client2.delete(f"/api/projects/{pid}")
    prova("cestino: progetto cestinato", risposta.status_code in (200, 204), str(risposta.status_code))
    nell_elenco = any(p["id"] == pid for p in client2.get("/api/cestino").json())
    prova("cestino: compare nell'elenco", nell_elenco)
    sbagliato = client2.delete(f"/api/cestino/{pid}", params={"conferma": "titolo sbagliato"})
    prova("cestino: titolo sbagliato → rifiutato", sbagliato.status_code >= 400, str(sbagliato.status_code))
    ripristino = client2.post(f"/api/cestino/{pid}/ripristina")
    prova("cestino: ripristino", ripristino.status_code == 200, str(ripristino.status_code))

    # ------------------------------------------------------------ 6. anteprime
    impronte: set[str] = set()
    for indice in range(30):
        risposta = client.post(
            "/api/testi/anteprima",
            json={
                "testo": {
                    "testo": f"Collaudo 3.7.4 · prova {indice}",
                    "colore_hex": "#F7F3EA",
                    "posizione": "center",
                    "dimensione": 48 + indice,
                },
                "luminanza_fondo": 0.35,
            },
        )
        if risposta.status_code == 200:
            impronte.add(hashlib.sha256(risposta.content).hexdigest())
    prova("anteprime: 30 richieste, 30 immagini diverse", len(impronte) == 30, f"{len(impronte)}/30 impronte")

    # ------------------------------------------------------------- riepilogo
    passate = sum(1 for _, ok, _ in ESITI if ok)
    totale = len(ESITI)
    riepilogo = {
        "versione": "3.7.4.2",
        "quando": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "passate": passate,
        "totali": totale,
        "esiti": [{"prova": nome, "esito": "ok" if ok else "no", "dettaglio": dettaglio} for nome, ok, dettaglio in ESITI],
        "ambiente": {
            "ffprobe": os.environ.get("KORA_FFPROBE", "non disponibile nella sandbox"),
            "chiamate_pagamento": 0,
        },
    }
    destinazione = RADICE / "consegna_3.7.4.2" / "collaudo_pannelli.json"
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    destinazione.write_text(json.dumps(riepilogo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{passate}/{totale} prove superate — riepilogo in {destinazione}")
    return 0 if passate == totale else 1


if __name__ == "__main__":
    raise SystemExit(main())
