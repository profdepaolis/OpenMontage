"""3.7.1 — KORA Sonic Signature: la firma vocale del brand.

Non è un voiceover. È un elemento di identità: «KORA. The Art of Being.» detto
una volta, bene, e riusato per sempre.

Regole che questo modulo fa rispettare:

- **un asset, non una chiamata per Reel**: la firma vive nella libreria del brand
  (`kora_data/brand/sonic_signature/`) con l'impronta dei parametri che l'hanno
  generata; se l'impronta non cambia, il Reel riusa il file e non chiama Cartesia;
- **si rigenera solo** quando cambiano testo, voce o parametri vocali, oppure
  quando l'utente lo chiede esplicitamente (`forza=True`);
- **niente voce presa in prestito**: se il profilo non ha un Voice ID Cartesia,
  la firma non viene montata e lo si dice; non si ripiega su un'altra voce;
- **l'approvazione è un atto esplicito**: un asset appena generato è
  `approvato: false` finché l'utente non lo ascolta e lo approva.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Optional

from kora_studio.config import DATA_DIR

#: testo istituzionale: non si cambia per comodità, si cambia per decisione
TESTO_FIRMA = "KORA. The Art of Being."

#: velocità e interpretazione di partenza (calma, non enfatica)
VELOCITA_DEFAULT = 0.98
EMOZIONE_DEFAULT = ""

#: nome del file nella libreria permanente
NOME_ASSET = "kora_sonic_signature"

#: formati accettati: quello che il motore produce davvero, senza conversioni inutili
ESTENSIONI_AMMESSE = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus")


def cartella(base: Optional[Path] = None) -> Path:
    """Libreria permanente della firma sonora."""
    percorso = Path(base) if base else Path(DATA_DIR) / "brand" / "sonic_signature"
    percorso.mkdir(parents=True, exist_ok=True)
    return percorso


def percorso_meta(base: Optional[Path] = None) -> Path:
    return cartella(base) / "meta.json"


def config_default() -> dict[str, Any]:
    return {
        "abilitata": False,
        "profilo": "brando",
        "testo": TESTO_FIRMA,
        "usa_asset_approvato": True,
        "posizione": "outro",
        "volume": 0.9,
        "ducking_musica": True,
        "ingresso_secondi": 0.15,
        "dissolvenza_musica_sec": 0.8,
        "velocita": VELOCITA_DEFAULT,
        "emozione": EMOZIONE_DEFAULT,
    }


def normalizza_config(grezzo: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Accetta solo ciò che conosciamo; i valori fuori scala vengono riportati."""
    base = config_default()
    dati = grezzo if isinstance(grezzo, dict) else {}
    for chiave, valore in dati.items():
        if chiave in base and valore is not None:
            base[chiave] = valore
    base["abilitata"] = bool(base.get("abilitata"))
    base["testo"] = str(base.get("testo") or TESTO_FIRMA).strip() or TESTO_FIRMA
    base["profilo"] = str(base.get("profilo") or "brando").strip().lower()
    posizione = str(base.get("posizione") or "outro").strip().lower()
    base["posizione"] = posizione if posizione in ("outro", "fine") else "outro"
    try:
        base["volume"] = max(0.0, min(1.5, float(base.get("volume") or 0.9)))
    except (TypeError, ValueError):
        base["volume"] = 0.9
    try:
        base["ingresso_secondi"] = max(0.0, min(3.0, float(base.get("ingresso_secondi") or 0.0)))
    except (TypeError, ValueError):
        base["ingresso_secondi"] = 0.15
    try:
        base["dissolvenza_musica_sec"] = max(0.0, min(3.0, float(base.get("dissolvenza_musica_sec") or 0.8)))
    except (TypeError, ValueError):
        base["dissolvenza_musica_sec"] = 0.8
    try:
        base["velocita"] = max(0.6, min(1.5, float(base.get("velocita") or VELOCITA_DEFAULT)))
    except (TypeError, ValueError):
        base["velocita"] = VELOCITA_DEFAULT
    base["ducking_musica"] = bool(base.get("ducking_musica"))
    base["usa_asset_approvato"] = bool(base.get("usa_asset_approvato"))
    return base


def impronta(config: dict[str, Any], *, voice_id: str, modello: str) -> str:
    """Identità dei parametri: se cambia, la firma va rigenerata."""
    materiale = "|".join(
        [
            str(config.get("testo") or TESTO_FIRMA),
            str(voice_id or ""),
            str(modello or ""),
            f"{float(config.get('velocita') or VELOCITA_DEFAULT):.3f}",
            str(config.get("emozione") or ""),
            str(config.get("profilo") or ""),
        ]
    )
    return hashlib.sha256(materiale.encode("utf-8")).hexdigest()[:32]


def leggi_meta(base: Optional[Path] = None) -> dict[str, Any]:
    percorso = percorso_meta(base)
    if not percorso.is_file():
        return {}
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def scrivi_meta(dati: dict[str, Any], base: Optional[Path] = None) -> dict[str, Any]:
    percorso = percorso_meta(base)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
    return dati


def asset_attuale(base: Optional[Path] = None) -> Optional[dict[str, Any]]:
    """L'asset approvato, se esiste davvero su disco."""
    meta = leggi_meta(base)
    percorso = Path(str(meta.get("file") or ""))
    if meta and percorso.is_file():
        meta["file"] = str(percorso)
        meta["esiste"] = True
        return meta
    return None


def percorso_config(base: Optional[Path] = None) -> Path:
    cartella_base = Path(base) if base else Path(DATA_DIR) / "brand"
    cartella_base.mkdir(parents=True, exist_ok=True)
    return cartella_base / "identita_sonora.json"


def leggi_config(base: Optional[Path] = None) -> dict[str, Any]:
    """Configurazione della firma scelta dall'utente (Brand Profile)."""
    percorso = percorso_config(base)
    if not percorso.is_file():
        return config_default()
    try:
        return normalizza_config(json.loads(percorso.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError):
        return config_default()


def scrivi_config(config: dict[str, Any], base: Optional[Path] = None) -> dict[str, Any]:
    pulito = normalizza_config(config)
    percorso = percorso_config(base)
    percorso.write_text(json.dumps(pulito, ensure_ascii=False, indent=2), encoding="utf-8")
    return pulito


def stato(base: Optional[Path] = None) -> dict[str, Any]:
    meta = leggi_meta(base)
    asset = asset_attuale(base)
    return {
        "libreria": str(cartella(base)),
        "presente": bool(asset),
        "file": (asset or {}).get("file"),
        "durata_sec": (asset or {}).get("durata_sec"),
        "approvato": bool((asset or {}).get("approvato")),
        "impronta": meta.get("impronta"),
        "testo": meta.get("testo") or TESTO_FIRMA,
        "profilo": meta.get("profilo"),
        "voce": meta.get("voice_id"),
        "modello": meta.get("modello"),
        "generato_il": meta.get("generato_il"),
    }


def _voce_per_profilo(profilo: str) -> str:
    """Voice ID Cartesia del profilo, dalle preferenze dell'app (mai inventato)."""
    try:
        from kora_studio.prefs import leggi_preferenze
    except Exception:  # pragma: no cover
        return ""
    try:
        preferenze = leggi_preferenze() or {}
    except Exception:  # pragma: no cover
        return ""
    cartesia = ((preferenze.get("voce") or {}).get("cartesia") or {})
    voci = cartesia.get("voci") or {}
    valore = voci.get(str(profilo).lower())
    if isinstance(valore, dict):
        return str(valore.get("voice_id") or valore.get("id") or "")
    return str(valore or "")


def genera(
    config: Optional[dict[str, Any]] = None,
    *,
    client: Any = None,
    base: Optional[Path] = None,
    forza: bool = False,
    voice_id: Optional[str] = None,
    profilo_voce: Optional[str] = None,
) -> dict[str, Any]:
    """Genera (o riusa) la firma. Restituisce sempre cosa è successo, senza fingere."""
    cfg = normalizza_config(config)
    profilo = str(profilo_voce or cfg["profilo"])
    voce = str(voice_id or _voce_per_profilo(profilo) or "").strip()
    modello = ""
    if client is not None:
        modello = str(getattr(getattr(client, "settings", None), "model", "") or "")

    if not voce:
        return {
            "ok": False,
            "motivo": (
                f"nessun Voice ID Cartesia configurato per il profilo «{profilo}»: "
                "apri KORA → Motori → Cartesia e scegli la voce"
            ),
            "riuso": False,
            "chiamate_api": 0,
            "config": cfg,
        }

    marca = impronta(cfg, voice_id=voce, modello=modello)
    esistente = asset_attuale(base)
    if (
        esistente
        and not forza
        and esistente.get("impronta") == marca
        and (esistente.get("approvato") or cfg.get("usa_asset_approvato") is False)
    ):
        return {
            "ok": True,
            "riuso": True,
            "chiamate_api": 0,
            "file": esistente["file"],
            "durata_sec": esistente.get("durata_sec"),
            "approvato": bool(esistente.get("approvato")),
            "impronta": marca,
            "testo": esistente.get("testo") or cfg["testo"],
            "config": cfg,
            "motivo": "asset approvato riusato: nessuna chiamata a Cartesia",
        }

    if client is None:
        # riuso possibile anche senza client: è il caso del Reel che monta la firma
        if esistente and esistente.get("impronta") == marca:
            return {
                "ok": True,
                "riuso": True,
                "chiamate_api": 0,
                "file": esistente["file"],
                "durata_sec": esistente.get("durata_sec"),
                "approvato": bool(esistente.get("approvato")),
                "impronta": marca,
                "testo": esistente.get("testo") or cfg["testo"],
                "config": cfg,
                "motivo": "asset in libreria: nessun client necessario",
            }
        return {
            "ok": False,
            "motivo": "firma non presente nella libreria e nessun motore vocale disponibile",
            "riuso": False,
            "chiamate_api": 0,
            "config": cfg,
        }

    destinazione = cartella(base) / f"{NOME_ASSET}.mp3"
    try:
        risultato = client.sintetizza(
            cfg["testo"],
            destinazione,
            voice_id=voce,
            speed=float(cfg["velocita"]),
            emotion=str(cfg.get("emozione") or "") or None,
        )
    except Exception as errore:  # errore del motore: si dice, non si nasconde
        return {
            "ok": False,
            "motivo": f"sintesi non riuscita: {errore}",
            "riuso": False,
            "chiamate_api": 1,
            "config": cfg,
        }

    percorso = Path(getattr(risultato, "percorso", destinazione))
    finale = cartella(base) / f"{NOME_ASSET}{percorso.suffix.lower() or '.mp3'}"
    if percorso.resolve() != finale.resolve():
        shutil.copyfile(percorso, finale)
    meta = {
        "file": str(finale),
        "durata_sec": round(float(getattr(risultato, "durata", 0.0) or 0.0), 3),
        "testo": cfg["testo"],
        "profilo": profilo,
        "voice_id": voce,
        "modello": modello or str(getattr(getattr(client, "settings", None), "model", "")),
        "velocita": cfg["velocita"],
        "emozione": cfg.get("emozione") or "",
        "impronta": marca,
        "approvato": False,
        "da_cache": bool(getattr(risultato, "da_cache", False)),
        "generato_il": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
    }
    scrivi_meta(meta, base)
    return {
        "ok": True,
        "riuso": bool(getattr(risultato, "da_cache", False)),
        "chiamate_api": 0 if getattr(risultato, "da_cache", False) else 1,
        "file": str(finale),
        "durata_sec": meta["durata_sec"],
        "approvato": False,
        "impronta": marca,
        "testo": cfg["testo"],
        "config": cfg,
        "motivo": "firma generata ora: va ascoltata e approvata",
    }


def approva(base: Optional[Path] = None, *, approvato: bool = True) -> dict[str, Any]:
    meta = leggi_meta(base)
    if not meta or not Path(str(meta.get("file") or "")).is_file():
        return {"ok": False, "motivo": "nessun asset da approvare"}
    meta["approvato"] = bool(approvato)
    scrivi_meta(meta, base)
    return {"ok": True, "file": meta["file"], "approvato": meta["approvato"]}


def carica_esterno(percorso: Path, *, base: Optional[Path] = None, testo: Optional[str] = None) -> dict[str, Any]:
    """Firma registrata dall'utente (studio, attore, mastering): si usa così com'è."""
    origine = Path(percorso)
    if not origine.is_file():
        return {"ok": False, "motivo": f"file non trovato: {origine}"}
    if origine.suffix.lower() not in ESTENSIONI_AMMESSE:
        return {
            "ok": False,
            "motivo": f"formato non ammesso ({origine.suffix}): usa {', '.join(ESTENSIONI_AMMESSE)}",
        }
    finale = cartella(base) / f"{NOME_ASSET}{origine.suffix.lower()}"
    shutil.copyfile(origine, finale)
    try:
        from kora_studio.agents.cartesia_client import durata_audio

        durata = durata_audio(finale)
    except Exception:
        durata = 0.0
    meta = {
        "file": str(finale),
        "durata_sec": round(float(durata), 3),
        "testo": testo or TESTO_FIRMA,
        "profilo": "caricato",
        "voice_id": "",
        "modello": "",
        "impronta": f"esterno:{hashlib.sha256(finale.read_bytes()).hexdigest()[:24]}",
        "approvato": True,
        "origine": str(origine),
        "generato_il": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
    }
    scrivi_meta(meta, base)
    return {"ok": True, "file": str(finale), "durata_sec": meta["durata_sec"], "approvato": True}


def risolvi_per_reel(
    config: Optional[dict[str, Any]],
    *,
    client: Any = None,
    base: Optional[Path] = None,
) -> dict[str, Any]:
    """La firma da montare in un Reel: riuso prima, chiamata solo se serve."""
    cfg = normalizza_config(config)
    if not cfg.get("abilitata"):
        return {"richiesta": False, "montabile": False, "config": cfg, "motivo": "firma disattivata"}
    if cfg.get("usa_asset_approvato"):
        esistente = asset_attuale(base)
        if esistente and esistente.get("approvato"):
            return {
                "richiesta": True,
                "montabile": True,
                "riuso": True,
                "chiamate_api": 0,
                "file": esistente["file"],
                "durata_sec": esistente.get("durata_sec"),
                "testo": esistente.get("testo") or cfg["testo"],
                "config": cfg,
                "motivo": "asset approvato riusato",
            }
    esito = genera(cfg, client=client, base=base)
    esito["richiesta"] = True
    esito["montabile"] = bool(esito.get("ok") and esito.get("file"))
    return esito
