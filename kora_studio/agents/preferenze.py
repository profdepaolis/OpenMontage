"""3.7.4.3 — un solo posto in cui le preferenze diventano decisioni.

Il progetto reale (`prj_5a32d5e07a`, revisione 61) ha mostrato il difetto:
le stesse intenzioni erano scritte in tre punti diversi e ognuno le leggeva a
modo suo.

* `senza_voce: true` e `voiceover_abilitato: false` convivevano: chi leggeva il
  primo spegneva la voce, chi leggeva il secondo la lasciava accesa. Il
  risultato dipendeva da *quale* ramo del codice passava.
* `reel_spec.firma_vocale.abilitata: true` chiedeva la firma sonora
  istituzionale, ma la firma era legata al ramo del voiceover: con la narrazione
  spenta, la firma spariva dal mix (`audio_plan["firma"] = null`).
* `reel_spec.testi_contrasto` e l'impianto tipografico dicevano cose diverse
  sulla stessa scelta: chi vinceva dipendeva dall'ordine dei `update()`.

Qui le regole sono dichiarate una volta e restituite con la **provenienza** di
ogni valore (`da`), così il manifest, il pannello e i test leggono la stessa
risposta. Nessuna preferenza viene inventata: se un blocco non c'è, resta spento.

Regole (in ordine di precedenza):

1. `voiceover_abilitato`, quando è dichiarato, **vince** su `senza_voce`
   (è il campo più specifico e più recente); il conflitto viene dichiarato.
2. `senza_audio` spegne musica, ambienti e voce — **non** la firma sonora, che è
   un elemento di brand e non una traccia narrativa.
3. la firma sonora è indipendente dalla narrazione: si monta quando
   `reel_spec.firma_vocale.abilitata` è vero, anche con la voce spenta;
   l'asset approvato si riusa (zero chiamate Cartesia).
4. il contrasto dei testi: la scelta dello Studio (impianto tipografico) vince
   sul default del `reel_spec`; il `reel_spec` resta come richiesta di partenza.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

#: chiavi che descrivono la stessa intenzione e che vanno lette insieme
CHIAVI_VOCE: tuple[str, ...] = ("voiceover_abilitato", "senza_voce", "senza_audio")


def _canonico(dati: Any) -> str:
    return json.dumps(dati, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":"))


def _sha(dati: Any) -> str:
    return hashlib.sha256(_canonico(dati).encode("utf-8")).hexdigest()


def _booleano(valore: Any, default: Optional[bool] = None) -> Optional[bool]:
    """Un booleano dichiarato, altrimenti `None` (nessun default inventato)."""
    if isinstance(valore, bool):
        return valore
    if isinstance(valore, (int, float)) and valore in (0, 1):
        return bool(valore)
    if isinstance(valore, str):
        testo = valore.strip().lower()
        if testo in ("true", "sì", "si", "1", "on"):
            return True
        if testo in ("false", "no", "0", "off"):
            return False
    return default


def voce(preferenze: Optional[dict[str, Any]]) -> dict[str, Any]:
    """La voce narrante è accesa? E perché.

    3.7.4.3 — `voiceover_abilitato` vince su `senza_voce`: sono due modi di dire
    la stessa cosa, e il primo è quello che il pannello scrive per ultimo.
    """
    prefs = preferenze or {}
    senza_voce = bool(_booleano(prefs.get("senza_voce"), False))
    senza_audio = bool(_booleano(prefs.get("senza_audio"), False))
    dichiarato = _booleano(prefs.get("voiceover_abilitato"), None)
    conflitti: list[dict[str, Any]] = []

    if dichiarato is None:
        abilitata = not senza_voce and not senza_audio
        da = "senza_voce" if senza_voce else ("senza_audio" if senza_audio else "default")
    else:
        abilitata = dichiarato and not senza_audio
        da = "voiceover_abilitato"
        if senza_voce and dichiarato:
            conflitti.append(
                {
                    "chiavi": ["senza_voce", "voiceover_abilitato"],
                    "risoluzione": "voiceover_abilitato",
                    "nota": "«senza_voce» dice di non narrare, «voiceover_abilitato» dice di "
                    "narrare: vince il secondo perché è la scelta più specifica",
                }
            )
        if senza_audio and dichiarato:
            conflitti.append(
                {
                    "chiavi": ["senza_audio", "voiceover_abilitato"],
                    "risoluzione": "senza_audio",
                    "nota": "un Reel dichiaratamente muto non monta la voce, qualunque cosa "
                    "dica «voiceover_abilitato»",
                }
            )

    return {
        "abilitata": bool(abilitata),
        "senza_voce": senza_voce,
        "senza_audio": senza_audio,
        "da": da,
        "conflitti": conflitti,
        "motivo": (
            "narrazione spenta: il Reel non ha voce narrante"
            if not abilitata
            else "narrazione accesa"
        ),
    }


def firma(preferenze: Optional[dict[str, Any]]) -> dict[str, Any]:
    """La firma sonora istituzionale: un elemento di brand, non una traccia voce."""
    from kora_studio.agents import sonic_signature

    prefs = preferenze or {}
    reel_spec = prefs.get("reel_spec") or {}
    # 3.7.5 — prima lo stato persistente (`firma_vocale` nella preferenza, dove
    # scrive lo Studio), poi il JSON come valore iniziale dell'importazione.
    da = "preferences.firma_vocale"
    grezzo = prefs.get("firma_vocale")
    if not isinstance(grezzo, dict):
        grezzo = reel_spec.get("firma_vocale")
        da = "reel_spec.firma_vocale"
    if not isinstance(grezzo, dict):
        return {
            "abilitata": False,
            "config": sonic_signature.normalizza_config(None),
            "da": "assente",
            "indipendente_dalla_voce": True,
            "motivo": "il progetto non chiede la firma sonora",
        }
    config = sonic_signature.normalizza_config(grezzo)
    abilitata = bool(config.get("abilitata"))
    if abilitata:
        motivo = (
            "asset approvato riusato: la firma si monta anche senza narrazione"
            if config.get("usa_asset_approvato")
            else "firma richiesta dai parametri del progetto"
        )
    else:
        motivo = "firma disattivata nel reel_spec"
    return {
        "abilitata": abilitata,
        "config": config,
        "da": da,
        "indipendente_dalla_voce": True,
        "motivo": motivo,
    }


def testi(
    preferenze: Optional[dict[str, Any]],
    *,
    scenes: Optional[list[Any]] = None,
) -> dict[str, Any]:
    """L'impianto tipografico e il contrasto: la scelta dello Studio vince."""
    from kora_studio.agents import render_state, typography

    prefs = preferenze or {}
    reel_spec = prefs.get("reel_spec") or {}
    contrasto_spec = reel_spec.get("testi_contrasto") or {}
    impianto = typography.leggi_impianto(prefs)
    globale = impianto.get("globale") or {}
    contrasto_globale = globale.get("contrasto") if isinstance(globale, dict) else None

    if isinstance(contrasto_globale, dict) and contrasto_globale:
        contrasto = typography.normalizza_contrasto(contrasto_spec, contrasto_globale)
        da = "tipografia.globale.contrasto"
    else:
        contrasto = typography.normalizza_contrasto(contrasto_spec)
        da = "reel_spec.testi_contrasto"

    automatico = bool(contrasto.get("automatico", True))
    correzioni = bool(contrasto.get("correzioni_automatiche", False))
    minimo = float(contrasto.get("rapporto_minimo") or 4.5)
    # se il contrasto è manuale e le correzioni sono spente, l'impianto non deve
    # ricevere un «automatico» che accenderebbe di nuovo il motore
    return {
        "impianto": impianto,
        "contrasto": contrasto,
        "contrasto_automatico": automatico or correzioni,
        "rapporto_minimo": minimo,
        "da": da,
        "scene": len(impianto.get("scene") or {}),
        "override_scene": sorted(str(k) for k in (impianto.get("scene") or {})),
        # 3.7.5 — la chiusura è una decisione del progetto: `preferences.outro_testi`
        # vince sul `reel_spec`, e uno `0` dichiarato resta zero (prima diventava 0,5).
        "outro": _opzioni_outro_da_chiusura({"preferences": prefs}),
    }


def risolvi(project: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Tutte le decisioni di un progetto, con la loro provenienza."""
    project = project or {}
    prefs = project.get("preferences") or {}
    v = voce(prefs)
    f = firma(prefs)
    t = testi(prefs)
    conflitti = list(v.get("conflitti") or [])
    if f["abilitata"] and not v["abilitata"]:
        # non è un conflitto: è la regola. Si dichiara per non farlo sembrare un errore.
        nota = {
            "chiavi": ["firma_vocale", "voiceover_abilitato"],
            "risoluzione": "firma_vocale",
            "nota": "la firma sonora si monta anche con la narrazione spenta",
        }
        conflitti.append(nota)
    risultato = {
        "voce": v,
        "firma": f,
        "testi": t,
        "conflitti": conflitti,
        "impronta": _sha(
            {
                "voce": v["abilitata"],
                "senza_audio": v["senza_audio"],
                "firma": f["abilitata"],
                "testi": t["contrasto"],
                "impianto": t["impianto"],
            }
        ),
    }
    return risultato


def argc_render(
    project: Optional[dict[str, Any]],
    *,
    scenes: Optional[list[Any]] = None,
) -> dict[str, Any]:
    """I parametri con cui va chiamato il montaggio — gli stessi per ogni percorso.

    Prima il percorso JSON li passava e quello dell'interfaccia no: lo stesso
    progetto aveva due video diversi a seconda di come lo si produceva. Da qui in
    poi esiste un solo insieme di argomenti.
    """
    from kora_studio.agents import piano_composizione

    decisioni = risolvi(project)
    testi = decisioni["testi"]
    piano = piano_composizione.costruisci(project, scene=scenes)
    argomenti = {
        "screen_texts": True,
        "tipografia": testi["impianto"],
        "contrasto_auto": bool(testi["contrasto_automatico"]),
        "rapporto_contrasto_minimo": float(testi["rapporto_minimo"]),
        "opzioni_outro": testi["outro"],
    }
    argomenti.update(piano_composizione.argomenti_render(piano))
    argomenti["piano_audio"] = piano.get("audio")
    return argomenti


def scala_impianto(impianto: Optional[dict[str, Any]], fattore: float) -> dict[str, Any]:
    """L'impianto riscalato per una risoluzione diversa (anteprima 540×960)."""
    scala = float(fattore or 1.0)
    if abs(scala - 1.0) < 1e-6:
        return dict(impianto or {})

    def _stile(stile: Any) -> dict[str, Any]:
        copia = dict(stile or {})
        for campo in ("dimensione", "spaziatura", "x", "y", "y_scostamento"):
            valore = copia.get(campo)
            if isinstance(valore, (int, float)):
                copia[campo] = round(float(valore) * scala, 3)
        return copia

    risultato: dict[str, Any] = {
        "globale": _stile((impianto or {}).get("globale")),
        "scene": {},
        "preset_attivo": (impianto or {}).get("preset_attivo"),
    }
    for chiave, voce in ((impianto or {}).get("scene") or {}).items():
        voce = dict(voce or {})
        pulita: dict[str, Any] = {}
        if isinstance(voce.get("stile"), dict):
            pulita["stile"] = _stile(voce["stile"])
        if isinstance(voce.get("testi"), dict):
            pulita["testi"] = {k: _stile(v) for k, v in voce["testi"].items()}
        risultato["scene"][str(chiave)] = pulita
    return risultato


def sorgenti_testo(scenes: list[Any], vault: Any) -> dict[int, dict[str, Any]]:
    """Per ogni scena: il file che sta sotto al testo (per misurare la luminanza)."""
    from pathlib import Path

    sorgenti: dict[int, dict[str, Any]] = {}
    for scena in scenes or []:
        asset_id = getattr(scena, "selected_asset_id", None)
        if not asset_id:
            continue
        try:
            asset = vault.get_asset(asset_id) or {}
        except Exception:
            continue
        percorso = asset.get("original_path") or asset.get("working_path")
        if percorso and Path(str(percorso)).is_file():
            sorgenti[int(getattr(scena, "scene_number", 0) or 0)] = {
                "percorso": str(percorso),
                "asset_id": asset_id,
            }
    return sorgenti


def impronta_testi(project: Optional[dict[str, Any]], scenes: list[Any]) -> str:
    """L'impronta di **come appariranno** i testi: quella del piano effettivo.

    Le clip di scena non contengono testo (si disegna al montaggio), quindi non
    devono invalidarsi quando cambia la tipografia; l'anteprima e il Reel invece
    sì. Da 3.7.5 l'impronta è quella del Piano Effettivo di Composizione: se un
    campo legacy non finisce nei pixel (titolo coperto da un elemento identico,
    `subtitle_text` vuoto), non cambia più nulla — ed è corretto così.
    """
    from kora_studio.agents import piano_composizione

    piano = piano_composizione.costruisci(project or {}, scene=list(scenes or []))
    return piano_composizione.impronta_testi(piano)


def scala_piano(piano: Optional[dict[str, Any]], fattore: float) -> dict[str, Any]:
    """Lo stesso piano a un'altra risoluzione (anteprima 540×960)."""
    from kora_studio.agents import piano_composizione

    return piano_composizione.scala(piano or {}, fattore)


def _opzioni_outro_da_chiusura(project: dict[str, Any]) -> dict[str, Any]:
    """La chiusura del piano nella forma storica `opzioni_outro`."""
    from kora_studio.agents import piano_composizione

    chiusura = piano_composizione.chiusura_del_progetto(project or {})
    return {
        "payoff": chiusura.get("payoff") or "",
        "footer": chiusura.get("footer") or "",
        "dissolvenza_finale_sec": float(chiusura.get("dissolvenza_finale_sec") or 0.0),
        "payoff_stile": dict(chiusura.get("payoff_stile") or {}),
    }
