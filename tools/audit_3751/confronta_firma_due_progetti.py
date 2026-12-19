#!/usr/bin/env python3
"""La firma sonora, per quattro percorsi reali — sola lettura.

| percorso | dati | cosa rappresenta |
|---|---|---|
| `stato_reale` | `tests/kora_studio/fixtures/prj_5a32d5e07a_estratto.json` così com'è | il progetto **Teaser 02** alla revisione 61: `reel_spec.firma_vocale` dichiara `abilitata: true`, `preferences.firma_vocale` **non c'è** |
| `dopo_materializzazione` | la stessa fixture, passata per `materializza_stato_iniziale(prefs, prefs.reel_spec)` | quello che la manutenzione della 3.7.5 fa ai progetti **esistenti** (e che spiega perché un progetto come il Teaser 01 monta la firma) |
| `import_3751_senza_blocco` | `consegna_3.7.5/evidenze/riproduzione/teaser02_contratto.json` | un progetto **importato** nella 3.7.5.1 da un JSON che non nomina la firma |
| `import_3751_con_blocco` | lo stesso JSON con il blocco `audio.firma_vocale` | la correzione proposta, per misurare che cosa cambia |

Nessun database viene aperto, nessun progetto creato, nessuna funzione che possa
sintetizzare: la presenza dell'asset si legge soltanto (`sonic_signature.asset_attuale`).

Uso::

    .venv/bin/python tools/audit_3751/confronta_firma_due_progetti.py --out confronto.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

RADICE = Path(__file__).resolve().parents[2]
FIXTURE = RADICE / "tests" / "kora_studio" / "fixtures" / "prj_5a32d5e07a_estratto.json"
JSON_TEASER02 = RADICE / "consegna_3.7.5" / "evidenze" / "riproduzione" / "teaser02_contratto.json"

#: il blocco che il protocollo chiede per montare la firma (valori approvati)
BLOCCO_FIRMA = {
    "abilitata": True,
    "profilo": "brando",
    "testo": "Kora. The Art of Being.",
    "usa_asset_approvato": True,
    "posizione": "outro",
    "volume": 0.9,
    "ducking_musica": True,
    "ingresso_secondi": 0.2,
    "dissolvenza_musica_sec": 0.8,
    "velocita": 0.88,
}


def _stadi(prefs: dict[str, Any]) -> dict[str, Any]:
    """Dalle preferenze alla decisione, al piano audio, alle sorgenti del Mixer."""
    from kora_studio.agents import piano_composizione, preferenze, sonic_signature

    decisione = preferenze.firma(prefs)
    audio = piano_composizione.audio_del_progetto({"preferences": prefs}, [])
    traccia = audio.get("firma") or {}
    asset = sonic_signature.asset_attuale()
    richiesta = bool(traccia.get("richiesta")) and bool((decisione.get("config") or {}).get("abilitata"))
    sorgenti = [asset["file"]] if (richiesta and asset) else []
    reel = prefs.get("reel_spec") if isinstance(prefs.get("reel_spec"), dict) else {}
    reel_firma = reel.get("firma_vocale") if isinstance(reel.get("firma_vocale"), dict) else None
    firma_prefs = prefs.get("firma_vocale") if isinstance(prefs.get("firma_vocale"), dict) else None
    return {
        "reel_spec_firma_abilitata": (reel_firma or {}).get("abilitata"),
        "preferences_firma_presente": firma_prefs is not None,
        "preferences_firma_abilitata": (firma_prefs or {}).get("abilitata"),
        "stato_iniziale_chiavi": (prefs.get("stato_iniziale") or {}).get("chiavi"),
        "decisione": {
            "abilitata": decisione.get("abilitata"),
            "da": decisione.get("da"),
            "motivo": decisione.get("motivo"),
        },
        "piano_audio": {
            "richiesta": traccia.get("richiesta"),
            "muto": traccia.get("muto"),
            "volume": traccia.get("volume"),
        },
        "asset_brand": {
            "presente": bool(asset),
            "approvato": bool((asset or {}).get("approvato")),
            "durata_sec": (asset or {}).get("durata_sec"),
        },
        "mixer_sorgenti": len(sorgenti),
        "mixer_messaggio": (
            None
            if sorgenti
            else (
                "la traccia «Firma sonora istituzionale» non ha sorgenti in questo progetto"
                if not richiesta
                else "la firma è richiesta ma l'asset approvato non è in questa cartella"
            )
        ),
    }


def _prefs_da_importazione(grezzo: dict[str, Any]) -> dict[str, Any]:
    """Le preferenze che `importa_reel` costruisce per un JSON (api/app.py, 3.7.5.1)."""
    from kora_studio import reel_spec
    from kora_studio.agents import piano_composizione

    normalizzato = reel_spec.normalizza(dict(grezzo))
    progetto = normalizzato.get("progetto") or {}
    prefs_extra: dict[str, Any] = {
        "origine": "chatgpt_reel_spec",
        "senza_voce": not bool(progetto.get("voiceover_abilitato")),
        "voiceover_abilitato": bool(progetto.get("voiceover_abilitato")),
        "senza_audio": bool(progetto.get("senza_audio")),
        "reel_spec": {
            "musica": normalizzato.get("musica"),
            "ambienti": normalizzato.get("ambienti") or {},
            "firma_vocale": normalizzato.get("firma_vocale") or {},
            "voce": progetto.get("voce"),
            "durata_secondi": progetto.get("durata_secondi"),
        },
    }
    return piano_composizione.materializza_stato_iniziale(prefs_extra, normalizzato)


def percorsi() -> dict[str, Any]:
    from kora_studio.agents import piano_composizione

    dati = json.loads(FIXTURE.read_text(encoding="utf-8"))
    progetto = dati.get("project") or {}
    prefs_reali = dict(progetto.get("preferences") or {})
    archiviato = prefs_reali.get("reel_spec") if isinstance(prefs_reali.get("reel_spec"), dict) else {}

    grezzo = json.loads(JSON_TEASER02.read_text(encoding="utf-8"))
    corretto = dict(grezzo)
    audio = dict(corretto.get("audio") or {})
    audio["firma_vocale"] = dict(BLOCCO_FIRMA)
    corretto["audio"] = audio

    return {
        "protocollo": "kora-confronto-firma/2",
        "modalita": "sola lettura: nessun database aperto, nessun progetto creato, nessuna sintesi",
        "fixture": str(FIXTURE.relative_to(RADICE)),
        "json_teaser02": str(JSON_TEASER02.relative_to(RADICE)),
        "stato_reale": {
            "descrizione": "Teaser 02, revisione 61: il reel_spec dichiara la firma, lo stato del progetto no",
            "progetto": progetto.get("id"),
            "revisione": progetto.get("current_version"),
            "voiceover_abilitato": prefs_reali.get("voiceover_abilitato"),
            "senza_voce": prefs_reali.get("senza_voce"),
            **_stadi(prefs_reali),
        },
        "dopo_materializzazione": {
            "descrizione": "lo stesso progetto passato per materializza_stato_iniziale(prefs, reel_spec): è ciò che la manutenzione 3.7.5 fa ai progetti esistenti",
            **_stadi(piano_composizione.materializza_stato_iniziale(prefs_reali, archiviato)),
        },
        "import_3751_senza_blocco": {
            "descrizione": "progetto nuovo importato nella 3.7.5.1 da un JSON che non nomina la firma",
            "json_firma_vocale": grezzo.get("firma_vocale") or (grezzo.get("audio") or {}).get("firma_vocale"),
            **_stadi(_prefs_da_importazione(grezzo)),
        },
        "import_3751_con_blocco": {
            "descrizione": "lo stesso JSON con audio.firma_vocale (la correzione proposta, da approvare)",
            **_stadi(_prefs_da_importazione(corretto)),
        },
    }


def tabella(rapporto: dict[str, Any]) -> str:
    """La tabella dei quattro percorsi, stampabile su un terminale."""
    colonne = ["stato_reale", "dopo_materializzazione", "import_3751_senza_blocco", "import_3751_con_blocco"]
    etichette = [
        "Teaser 02 reale",
        "Teaser 02 materializzato",
        "import 3.7.5.1 senza blocco",
        "import 3.7.5.1 con blocco",
    ]

    def per_campo(chiave: str) -> Any:
        return lambda p: p.get(chiave)

    righe: list[tuple[str, Any]] = [
        ("reel_spec.firma_vocale.abilitata", per_campo("reel_spec_firma_abilitata")),
        ("preferences.firma_vocale presente", per_campo("preferences_firma_presente")),
        ("preferences.firma_vocale.abilitata", per_campo("preferences_firma_abilitata")),
        ("decisione preferenze.firma", lambda p: p["decisione"]["abilitata"]),
        ("  da", lambda p: p["decisione"]["da"]),
        ("  motivo", lambda p: p["decisione"]["motivo"]),
        ("piano audio · richiesta", lambda p: p["piano_audio"]["richiesta"]),
        ("piano audio · volume", lambda p: p["piano_audio"]["volume"]),
        ("asset del brand in questa cartella", lambda p: "presente" if p["asset_brand"]["presente"] else "assente"),
        ("Mixer · sorgenti", lambda p: p["mixer_sorgenti"]),
        ("Mixer · messaggio", lambda p: p["mixer_messaggio"] or "—"),
    ]

    larghezza = 34
    testata = "   " + "stadio".ljust(larghezza) + " | " + " | ".join(e[:26].ljust(26) for e in etichette)
    linee = [testata, "   " + "-" * larghezza + "+" + "+".join("-" * 28 for _ in colonne)]
    for etichetta, lettore in righe:
        valori = [str(lettore(rapporto[c])).replace("\n", " ")[:26] for c in colonne]
        linee.append("   " + etichetta.ljust(larghezza) + " | " + " | ".join(v.ljust(26) for v in valori))
    return "\n".join(linee)


def main() -> int:
    parser = argparse.ArgumentParser(description="La firma sonora per quattro percorsi (sola lettura)")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    for percorso in (FIXTURE, JSON_TEASER02):
        if not percorso.is_file():
            print(f"fixture mancante: {percorso}", file=sys.stderr)
            return 2

    rapporto = percorsi()
    testo = json.dumps(rapporto, indent=2, ensure_ascii=False, default=str)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(testo + "\n", encoding="utf-8")
    print()
    print(tabella(rapporto))
    if args.out:
        print(f"\n   rapporto: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
