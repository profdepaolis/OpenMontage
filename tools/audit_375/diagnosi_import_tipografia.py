#!/usr/bin/env python3
"""Diagnosi — da un file `kora-reel/2` ai valori tipografici effettivamente visti.

Strumento di **sola lettura**: importa il file in memoria, senza creare progetti,
senza toccare il database, senza disegnare nulla. Mostra, per ogni testo di ogni
scena, che cosa contiene il JSON, che cosa resta nel protocollo normalizzato, che
cosa arriva nell'elemento canonico, che cosa calcola il Piano Effettivo di
Composizione e da quale livello viene ogni valore.

Serve a rispondere a una domanda sola: **dove si perdono i valori dichiarati nel
file?** Ogni perdita viene registrata con lo stadio in cui accade.

Uso:

    python tools/audit_375/diagnosi_import_tipografia.py --json reel.json
    python tools/audit_375/diagnosi_import_tipografia.py --json reel.json --out rapporto.json
    python tools/audit_375/diagnosi_import_tipografia.py --json reel.json --strict   # exit 1 se qualcosa si perde

Exit: 0 sempre, tranne con `--strict` (1 se almeno una perdita è stata trovata).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

#: chiavi di un testo che il protocollo `kora-reel/2` legge davvero
#: (`reel_spec._testi_schermo`: le prime, più i campi facoltativi di stile)
CHIAVI_TESTO_LETTE = {
    "testo", "text", "inizio", "fine", "posizione", "font",
    "animazione_ingresso", "animazione_uscita", "ruolo", "contrasto",
    # campi facoltativi di stile: passano solo se dichiarati
    "dimensione", "colore", "allineamento", "spaziatura", "opacita",
}

#: chiavi che il protocollo **non** legge, ma che un file scritto fuori usa
#: naturalmente: servono a dire «questo campo qui non arriva», con un nome
SINONIMI_NON_LETTI = {
    "dimensione_px": "dimensione",
    "size_px": "dimensione",
    "font_size": "dimensione",
    "dimension": "dimensione",
    "position": "posizione",
    "align": "allineamento",
    "color": "colore",
    "stile": "(blocco annidato: il protocollo non lo legge)",
    "style": "(blocco annidato: il protocollo non lo legge)",
    "tipografia": "(blocco annidato: il protocollo non lo legge)",
}

CHIAVI_SCENA_LETTE = {
    "numero", "durata_secondi", "durata", "voce", "spoken_text", "testo_voce",
    "sottotitolo", "subtitle_text", "titolo_schermo", "testi_schermo",
    "voiceover_abilitato", "trim_in", "trim_out", "movimento", "inquadratura",
    "obiettivo", "narrative_goal", "materiale", "asset", "transizione", "perche",
    "visual_rationale", "sfx", "outro", "audio_originale", "volume_originale",
}

#: i campi di stile che interessano questa diagnosi
CAMPI_STILE = (
    "posizione", "dimensione", "famiglia", "colore_hex", "allineamento",
    "interlinea", "spaziatura", "opacita", "larghezza_massima", "peso",
)


def _stile_da(dizionario: dict[str, Any]) -> dict[str, Any]:
    """I campi di stile presenti in un dizionario, senza inventarne."""
    if not isinstance(dizionario, dict):
        return {}
    return {
        chiave: dizionario[chiave]
        for chiave in CAMPI_STILE
        if chiave in dizionario and dizionario[chiave] is not None
    }


def _classifica_testo(grezzo: dict[str, Any]) -> dict[str, Any]:
    """Che cosa dichiara il file, e che cosa il protocollo ne legge."""
    dichiarate = _stile_da(grezzo)
    ignorate = {
        chiave: SINONIMI_NON_LETTI.get(chiave, "(campo non previsto dal protocollo)")
        for chiave in grezzo
        if chiave not in CHIAVI_TESTO_LETTE
    }
    return {
        "dichiarato": dichiarate,
        "ignorato_dal_protocollo": ignorate,
        # un blocco annidato `stile` o `tipografia` non viene letto da `_testi_schermo`
        "annidato": {
            chiave: grezzo[chiave]
            for chiave in ("stile", "style", "tipografia")
            if isinstance(grezzo.get(chiave), dict) and grezzo[chiave]
        },
    }


def _classifica_scena(grezza: dict[str, Any]) -> dict[str, Any]:
    ignorate = {
        chiave: SINONIMI_NON_LETTI.get(chiave, "(campo di scena non letto)")
        for chiave in grezza
        if chiave not in CHIAVI_SCENA_LETTE
    }
    return {
        "ignorato_dal_protocollo": ignorate,
        "transizione_dichiarata": grezza.get("transizione"),
    }


def traccia(percorso: Path) -> dict[str, Any]:
    """La traccia completa: JSON → protocollo → elemento → piano."""
    from kora_studio import reel_spec
    from kora_studio.agents import piano_composizione, testi as _testi

    dati = json.loads(percorso.read_text(encoding="utf-8"))
    rapporto: dict[str, Any] = {
        "file": str(percorso),
        "strumento": "diagnosi_import_tipografia",
        "modalita": "sola lettura: nessun progetto creato, nessun database toccato",
    }

    try:
        normalizzato = reel_spec.normalizza(dati)
    except reel_spec.ReelSpecError as exc:
        rapporto["problemi_protocollo"] = list(exc.problemi)
        rapporto["esito"] = "il file non è importabile: prima vanno corretti i problemi"
        return rapporto

    rapporto["formato"] = normalizzato["progetto"].get("formato_origine")
    rapporto["titolo"] = normalizzato["progetto"].get("titolo")
    rapporto["avvisi_protocollo"] = list(normalizzato.get("avvisi") or [])
    rapporto["note_protocollo"] = list(normalizzato.get("note") or [])

    scene = reel_spec.costruisci_scene(normalizzato)
    prefs = piano_composizione.materializza_stato_iniziale(
        {"origine": "diagnosi"}, normalizzato
    )
    progetto = {
        "id": "diagnosi",
        "preset": normalizzato["progetto"].get("preset"),
        "fps": normalizzato["progetto"].get("fps"),
        "preferences": prefs,
    }
    piano = piano_composizione.costruisci(progetto, scene=scene)

    grezze = dati.get("scene") or []
    voci_scena: list[dict[str, Any]] = []
    persi_totali = 0
    con_stile = 0

    for posizione, scena in enumerate(scene):
        grezza = grezze[posizione] if posizione < len(grezze) and isinstance(grezze[posizione], dict) else {}
        testi_grezzi = grezza.get("testi_schermo") or []
        if not isinstance(testi_grezzi, list):
            testi_grezzi = []
        # gli stessi testi visti dagli altri stadi
        normalizzati = (normalizzato["scene"][posizione] or {}).get("testi_schermo") or []
        elementi = _testi.elementi_di(scena, deriva=False) or _testi.elementi_di(scena)
        piano_scena = next(
            (s for s in piano.get("scene") or [] if s.get("numero") == scena.scene_number), {}
        )
        piano_elementi = piano_scena.get("elementi") or []

        testi_voci: list[dict[str, Any]] = []
        for indice, elemento in enumerate(elementi):
            grezzo_testo = testi_grezzi[indice] if indice < len(testi_grezzi) else {}
            grezzo_testo = grezzo_testo if isinstance(grezzo_testo, dict) else {}
            normalizzato_testo = normalizzati[indice] if indice < len(normalizzati) else {}
            nel_piano = piano_elementi[indice] if indice < len(piano_elementi) else {}

            dichiarato = _classifica_testo(grezzo_testo)
            if dichiarato["dichiarato"] or dichiarato["annidato"]:
                con_stile += 1
            nel_protocollo = _stile_da(normalizzato_testo)
            nell_elemento = _stile_da(elemento.get("stile") or {})
            nel_piano_stile = _stile_da(nel_piano.get("stile") or {})
            provenienza = {
                chiave: (nel_piano.get("provenienza") or {}).get(chiave)
                for chiave in ("posizione", "dimensione")
            }

            perdite: list[dict[str, Any]] = []
            # lo stadio che conta: ciò che il protocollo ha già validato e che
            # l'elemento canonico non riceve
            for chiave, valore in nel_protocollo.items():
                if chiave not in nell_elemento:
                    perdite.append(
                        {
                            "campo": chiave,
                            "valore": valore,
                            "stadio": "protocollo → elemento canonico",
                            "motivo": "il campo arriva nel protocollo normalizzato ma non viene "
                                      "copiato nell'elemento: kora_studio/agents/testi.py:da_import "
                                      "legge solo testo['stile'] (annidato), mentre reel_spec scrive "
                                      "i campi piatti (posizione, dimensione, colore, …)",
                        }
                    )
            for chiave, valore in dichiarato["dichiarato"].items():
                if chiave not in nel_protocollo:
                    perdite.append(
                        {
                            "campo": chiave,
                            "valore": valore,
                            "stadio": "JSON → protocollo",
                            "motivo": "il protocollo non ha trattenuto il campo",
                        }
                    )
            for chiave, valore in dichiarato["annidato"].items():
                perdite.append(
                    {
                        "campo": chiave,
                        "valore": valore,
                        "stadio": "JSON → protocollo",
                        "motivo": "blocco annidato non letto da reel_spec._testi_schermo: "
                                  "i campi di stile vanno scritti piatti nell'oggetto del testo",
                    }
                )
            for chiave, nota in dichiarato["ignorato_dal_protocollo"].items():
                perdite.append(
                    {
                        "campo": chiave,
                        "valore": grezzo_testo.get(chiave),
                        "stadio": "JSON → protocollo",
                        "motivo": f"campo non letto dal protocollo; il nome accettato è «{nota}»"
                        if not str(nota).startswith("(")
                        else nota,
                    }
                )
            for chiave, valore in nel_protocollo.items():
                if chiave in nell_elemento and nell_elemento[chiave] != valore:
                    perdite.append(
                        {
                            "campo": chiave,
                            "valore": valore,
                            "stadio": "elemento canonico",
                            "motivo": f"l'elemento porta {nell_elemento[chiave]!r} invece di {valore!r}",
                        }
                    )
            for chiave, valore in nell_elemento.items():
                if chiave in nel_piano_stile and nel_piano_stile[chiave] != valore:
                    perdite.append(
                        {
                            "campo": chiave,
                            "valore": valore,
                            "stadio": "elemento → piano",
                            "motivo": f"il piano effettivo ha {nel_piano_stile[chiave]!r} "
                                      f"(provenienza: {provenienza.get(chiave)})",
                        }
                    )
            persi_totali += len(
                [p for p in perdite if p["stadio"] == "protocollo → elemento canonico"]
            )
            voci = {
                "id": elemento.get("id"),
                "testo": elemento.get("testo"),
                "ruolo": elemento.get("ruolo"),
                "stile_origine": elemento.get("stile_origine"),
                "dichiarato_nel_file": dichiarato,
                "nel_protocollo": nel_protocollo,
                "nell_elemento_canonico": nell_elemento,
                "nel_piano_effettivo": {
                    chiave: nel_piano_stile.get(chiave) for chiave in ("posizione", "dimensione")
                },
                "provenienza": provenienza,
                "perdite": perdite,
            }
            testi_voci.append(voci)

        voci_scena.append(
            {
                "numero": scena.scene_number,
                "transizione": {
                    "dichiarata_nel_file": _classifica_scena(grezza)["transizione_dichiarata"],
                    "nel_modello": getattr(scena, "transition", None),
                    "usata_dal_montaggio": False,
                    "nota": "kora_studio/agents/cinematic_editor.py non legge scene.transition: "
                            "fra le scene non esiste alcuna transizione applicata; il campo è "
                            "salvato, esportato nel manifest e modificabile nel pannello, ma "
                            "nessun filtro xfade/fade lo usa",
                },
                "campi_scena_ignorati": _classifica_scena(grezza)["ignorato_dal_protocollo"],
                "testi": testi_voci,
            }
        )

    impegno = (piano.get("scene") or [{}])
    contrasti = [
        {
            "scena": voce["numero"],
            "testo": t.get("testo"),
            "contrasto": (t.get("stile") or {}).get("contrasto"),
        }
        for voce in impegno
        for t in (voce.get("elementi") or [])
        if (t.get("stile") or {}).get("contrasto")
    ]

    rapporto["scene"] = voci_scena
    rapporto["contrasto_dichiarato"] = contrasti
    rapporto["sintesi"] = {
        "testi": sum(len(v["testi"]) for v in voci_scena),
        "testi_con_stile_dichiarato": con_stile,
        "stili_persi_all_import": persi_totali,
        "scene_con_campi_ignorati": [
            v["numero"] for v in voci_scena if v["campi_scena_ignorati"]
        ],
        "provenienze": sorted(
            {
                valore
                for v in voci_scena
                for t in v["testi"]
                for valore in (t["provenienza"] or {}).values()
                if valore
            }
        ),
    }
    return rapporto


def stampa(rapporto: dict[str, Any]) -> None:
    """Il rapporto in forma leggibile: una riga per testo, con quel che si perde."""
    if rapporto.get("problemi_protocollo"):
        print("Il file non è importabile:")
        for problema in rapporto["problemi_protocollo"]:
            print(f"  · {problema}")
        return
    print(f"file     {rapporto['file']}")
    print(f"formato  {rapporto.get('formato')} · progetto «{rapporto.get('titolo')}»")
    for voce in rapporto["scene"]:
        transizione = voce["transizione"]
        print(f"\nscena {voce['numero']} · transizione dichiarata "
              f"{transizione['dichiarata_nel_file']!r} → nel modello {transizione['nel_modello']!r} "
              f"→ applicata dal montaggio: no")
        if voce["campi_scena_ignorati"]:
            print(f"  campi di scena ignorati: {', '.join(voce['campi_scena_ignorati'])}")
        for testo in voce["testi"]:
            dichiarato = testo["dichiarato_nel_file"]["dichiarato"]
            print(f"  testo {testo['id']} «{(testo['testo'] or '')[:40]}»")
            print(f"    dichiarato nel file : {dichiarato or '—'}")
            print(f"    nel protocollo      : {testo['nel_protocollo'] or '—'}")
            print(f"    nell'elemento       : {testo['nell_elemento_canonico'] or '—'}")
            print(f"    nel piano effettivo : {testo['nel_piano_effettivo']} "
                  f"(provenienza: {testo['provenienza']})")
            for perdita in testo["perdite"]:
                print(f"    PERSA {perdita['campo']}={perdita['valore']!r} "
                      f"[{perdita['stadio']}] {perdita['motivo']}")
    sintesi = rapporto["sintesi"]
    print(f"\ntesti: {sintesi['testi']} · con stile dichiarato: {sintesi['testi_con_stile_dichiarato']}"
          f" · stili persi fra protocollo ed elemento: {sintesi['stili_persi_all_import']}"
          f" · provenienze viste: {', '.join(sintesi['provenienze']) or '—'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Diagnosi dell'importazione tipografica (sola lettura)")
    parser.add_argument("--json", required=True, help="file kora-reel/1|2 da diagnosticare")
    parser.add_argument("--out", help="dove scrivere il rapporto JSON")
    parser.add_argument("--strict", action="store_true", help="exit 1 se qualcosa si perde")
    parser.add_argument("--quiet", action="store_true", help="solo il file di rapporto, nessuna stampa")
    argomenti = parser.parse_args(argv)

    percorso = Path(argomenti.json).expanduser()
    if not percorso.is_file():
        print(f"file non trovato: {percorso}", file=sys.stderr)
        return 2
    rapporto = traccia(percorso)
    if argomenti.out:
        uscita = Path(argomenti.out).expanduser()
        uscita.parent.mkdir(parents=True, exist_ok=True)
        uscita.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not argomenti.quiet:
            print(f"rapporto scritto in {uscita}")
    if not argomenti.quiet:
        stampa(rapporto)
    if argomenti.strict:
        sintesi = rapporto.get("sintesi") or {}
        if sintesi.get("stili_persi_all_import"):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
