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
from typing import Any, Mapping, Optional

from kora_studio.config import DATA_DIR

#: testo istituzionale: non si cambia per comodità, si cambia per decisione
#:
#: 3.7.3 (C12) — è scritto come è stato **approvato**: l'impronta ufficiale
#: `e55e558908a6f07250d065ee52a24dba` corrisponde a «Kora. The Art of Being.»
#: con Brando / sonic-3 / velocità 0.880. Con «KORA.» l'impronta non torna, e
#: un'impronta che non torna è un allarme, non un dettaglio.
TESTO_FIRMA = "Kora. The Art of Being."

#: velocità di partenza del motore (non cambia: la usano i progetti esistenti)
VELOCITA_DEFAULT = 0.98

#: velocità con cui l'identità sonora KORA è stata **approvata**
VELOCITA_APPROVATA = 0.88

#: identità approvata: questi valori non si cambiano per comodità (3.7.3, C12)
VOICE_ID_APPROVATO = "c8403b5c-6465-4396-9065-a440d376528a"
MODELLO_APPROVATO = "sonic-3"
DURATA_APPROVATA_SEC = 2.586
IMPRONTA_APPROVATA = "e55e558908a6f07250d065ee52a24dba"
SHA256_UFFICIALE = "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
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


def cartella_varianti(base: Optional[Path] = None) -> Path:
    """Dove vivono le varianti: **separate** dall'asset ufficiale (3.7.4)."""
    percorso = cartella(base) / "varianti"
    percorso.mkdir(parents=True, exist_ok=True)
    return percorso


def serve_sintesi(config: Optional[dict[str, Any]] = None, base: Optional[Path] = None) -> bool:
    """True quando l'asset esistente **non** può essere riusato (serve Cartesia)."""
    cfg = normalizza_config(config)
    profilo = str(cfg["profilo"]).strip().lower()
    risoluzione = risolvi_profilo(profilo)
    voce = str(risoluzione.get("voice_id") or "").strip()
    if not voce:
        return True
    marca = impronta(cfg, voice_id=voce, modello=str(risoluzione.get("modello") or ""))
    esistente = asset_attuale(base)
    if not esistente:
        return True
    if esistente.get("impronta") != marca:
        return True
    return cfg.get("usa_asset_approvato") is False


def genera_variante(
    config: Optional[dict[str, Any]] = None,
    *,
    client: Any,
    base: Optional[Path] = None,
    nota: str = "",
) -> dict[str, Any]:
    """Sintetizza una **variante** in una cartella nuova, senza toccare l'ufficiale.

    3.7.4 (recuperato da hotfix.2) — è l'unico modo per ascoltare un'alternativa
    senza mettere a rischio la firma approvata: l'asset ufficiale non viene né
    letto in scrittura né sovrascritto, e la variante nasce `approvato: false`.
    """
    import datetime

    cfg = normalizza_config(config)
    profilo = str(cfg["profilo"]).strip().lower()
    risoluzione = risolvi_profilo(profilo)
    voce = str(risoluzione.get("voice_id") or "").strip()
    if not voce:
        return {"ok": False, "motivo": f"nessun Voice ID per il profilo «{profilo}»"}
    if client is None:
        return {"ok": False, "motivo": "Cartesia non disponibile: nessun client"}
    modello = str(
        getattr(getattr(client, "settings", None), "model", "") or risoluzione.get("modello") or ""
    )
    marca = impronta(cfg, voice_id=voce, modello=modello)
    ident = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    destinazione = cartella_varianti(base) / ident
    if destinazione.exists():  # due varianti nello stesso secondo: non sovrascrivere
        destinazione = cartella_varianti(base) / f"{ident}-{hash(marca) & 0xFFFF:04x}"
    destinazione.mkdir(parents=True, exist_ok=True)
    audio = destinazione / f"{NOME_ASSET}.mp3"
    try:
        risultato = client.sintetizza(
            cfg["testo"],
            audio,
            voice_id=voce,
            speed=float(cfg["velocita"]),
            emotion=str(cfg.get("emozione") or "") or None,
        )
    except Exception as errore:
        return {"ok": False, "motivo": f"sintesi non riuscita: {errore}", "chiamate_api": 1}
    percorso = Path(getattr(risultato, "percorso", audio))
    if percorso.resolve() != audio.resolve():
        shutil.copyfile(percorso, audio)
    meta = {
        "file": str(audio),
        "durata_sec": round(float(getattr(risultato, "durata", 0.0) or 0.0), 3),
        "testo": cfg["testo"],
        "profilo": profilo,
        "voice_id": voce,
        "modello": modello,
        "velocita": cfg["velocita"],
        "emozione": cfg.get("emozione") or "",
        "impronta": marca,
        "approvato": False,
        "da_cache": bool(getattr(risultato, "da_cache", False)),
        "generato_il": datetime.datetime.now().isoformat(timespec="seconds"),
        "variante": destinazione.name,
        "nota": nota,
        "sha256": hashlib.sha256(audio.read_bytes()).hexdigest(),
    }
    (destinazione / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {
        "ok": True,
        "variante": destinazione.name,
        "file": str(audio),
        "durata_sec": meta["durata_sec"],
        "impronta": marca,
        "sha256": meta["sha256"],
        "voice_id": voce,
        "modello": modello,
        "generato_il": meta["generato_il"],
        "approvato": False,
        "chiamate_api": 0 if meta["da_cache"] else 1,
    }


def elenco_varianti(base: Optional[Path] = None) -> list[dict[str, Any]]:
    """Le varianti disponibili, dalla più recente."""
    voci: list[dict[str, Any]] = []
    for cartella_var in sorted(cartella_varianti(base).glob("*"), reverse=True):
        meta = cartella_var / "meta.json"
        if not meta.is_file():
            continue
        try:
            dati = json.loads(meta.read_text(encoding="utf-8"))
        except Exception:
            continue
        if Path(str(dati.get("file") or "")).is_file():
            voci.append(dati)
    return voci


def _sha_asset(ufficiale: Optional[Mapping[str, Any]]) -> Optional[str]:
    """SHA-256 del file ufficiale, o ``None`` se non c'è: serve a dimostrare che non cambia."""
    file = Path(str((ufficiale or {}).get("file") or ""))
    if not file.is_file():
        return None
    return hashlib.sha256(file.read_bytes()).hexdigest()


def percorso_variante(ident: str, base: Optional[Path] = None) -> Optional[Path]:
    """Il file audio di una variante, solo se sta DENTRO la cartella varianti."""
    if not ident or "/" in ident or "\\" in ident or ".." in ident:
        return None
    radice = cartella_varianti(base).resolve()
    cartella_var = (radice / ident).resolve()
    if radice not in cartella_var.parents:
        return None
    meta = cartella_var / "meta.json"
    if not meta.is_file():
        return None
    try:
        file = Path(str(json.loads(meta.read_text(encoding="utf-8")).get("file") or ""))
    except Exception:
        return None
    return file if file.is_file() else None


def approva_variante(
    ident: str,
    *,
    base: Optional[Path] = None,
    nome: Optional[str] = None,
) -> dict[str, Any]:
    """Approva una variante **in libreria**. L'asset ufficiale non viene sostituito.

    Fase 0-bis (V01) — questa funzione era la porta che copiava la variante sul
    percorso istituzionale (``ufficiale_precedente_<timbro>``). Ora è un **adattatore
    minimo** del contratto unico ``kora_studio.core.firma_resolver.approva_in_libreria``:

    * la variante diventa una voce della libreria, con SHA-256 e file propri;
    * l'asset ufficiale non è mai destinazione di scrittura (il contratto verifica
      l'impronta prima e dopo e qui si riporta l'esito);
    * l'id ``istituzionale`` resta riservato: la libreria lo rifiuta.

    La forma della risposta conserva i campi storici (``ok``, ``file``, ``sha256``,
    ``meta``) e aggiunge la dichiarazione esplicita di cosa è successo.
    """
    audio = percorso_variante(ident, base)
    if audio is None:
        return {"ok": False, "promozione": False, "motivo": f"variante non trovata: {ident}"}

    from kora_studio.core import firma_resolver

    prima = asset_attuale(base)
    sha_prima = _sha_asset(prima)
    cartella_audio = cartella(base)
    contratto = firma_resolver.approva_in_libreria(
        ident, base=cartella_audio.parent, nome=nome
    )

    ufficiale = asset_attuale(base)
    # l'invariante si misura qui: se il contratto non lo dichiara (per esempio quando
    # rifiuta una variante già in libreria) il confronto lo fa comunque l'adattatore
    invariato = _sha_asset(ufficiale) == sha_prima and (
        contratto.get("istituzionale_invariato") is not False
    )
    gia_presente = (not contratto.get("ok")) and "stesso SHA-256" in str(contratto.get("motivo") or "")
    esito: dict[str, Any] = {
        "ok": bool(contratto.get("ok")) or gia_presente,
        "promozione": False,
        "archiviata_in_libreria": bool(contratto.get("ok")),
        "gia_in_libreria": gia_presente,
        "sostituzione_ufficiale": False,
        "istituzionale_invariato": invariato,
        "variante": ident,
        "file": (ufficiale or {}).get("file"),
        "sha256": (contratto.get("istituzionale_dopo") or {}).get("sha256_effettivo"),
        "meta": leggi_meta(base) or {},
        "istituzionale_prima": contratto.get("istituzionale_prima"),
        "istituzionale_dopo": contratto.get("istituzionale_dopo"),
        "nota": (
            "la variante è approvata in libreria: l'asset ufficiale non si sostituisce "
            "(Q3, Fase 0-bis V01). Per montarla, scegli la firma nel progetto."
        ),
    }
    if contratto.get("ok"):
        esito["firma"] = contratto.get("firma")
    else:
        esito["motivo"] = contratto.get("motivo") or "registrazione in libreria non riuscita"
    if not invariato:
        esito["ok"] = False
        esito["motivo"] = "l'asset ufficiale è cambiato durante l'operazione: anomalia da segnalare"
    return esito


def percorso_meta(base: Optional[Path] = None) -> Path:
    return cartella(base) / "meta.json"


def config_default() -> dict[str, Any]:
    return {
        "abilitata": False,
        # 3.7.5.2 — identità della firma nella libreria e punto d'ingresso
        "firma_id": "istituzionale",
        "punto_sec": 0.0,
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
    # 3.7.5.2 — posizione: intro, outro, fine Reel o un secondo dichiarato
    base["posizione"] = posizione if posizione in ("intro", "outro", "fine", "secondi") else "outro"
    base["firma_id"] = str(base.get("firma_id") or "istituzionale").strip() or "istituzionale"
    try:
        base["punto_sec"] = max(0.0, float(base.get("punto_sec") or 0.0))
    except (TypeError, ValueError):
        base["punto_sec"] = 0.0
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
    """Identità dei parametri: se cambia, la firma va rigenerata.

    Il testo entra nell'impronta **come verrà inviato** (tag SSML normalizzati):
    uno spazio in più non deve far rigenerare una firma già approvata.
    """
    testo = str(config.get("testo") or TESTO_FIRMA)
    try:
        from kora_studio.agents.cartesia_client import prepara_testo

        testo = str(prepara_testo(testo)["testo"] or testo)
    except Exception:
        pass
    materiale = "|".join(
        [
            testo,
            str(voice_id or ""),
            str(modello or ""),
            f"{float(config.get('velocita') or VELOCITA_DEFAULT):.3f}",
            str(config.get("emozione") or ""),
            str(config.get("profilo") or ""),
        ]
    )
    return hashlib.sha256(materiale.encode("utf-8")).hexdigest()[:32]


def voice_id_approvato(profilo: str = "brando") -> str:
    """Il Voice ID con cui la firma è stata approvata (oggi: profilo Brando)."""
    try:
        from kora_studio.agents import cartesia_tts

        risolto = str(cartesia_tts.voce_per_profilo(profilo) or "").strip()
    except Exception:
        risolto = ""
    return risolto or VOICE_ID_APPROVATO


def impronta_parametri(
    config: dict[str, Any], *, voice_id: Optional[str] = None
) -> str:
    """L'impronta dei parametri della firma: deve valere `IMPRONTA_APPROVATA`."""
    profilo = str(config.get("profilo") or "brando")
    return impronta(
        config,
        voice_id=voice_id or voice_id_approvato(profilo),
        modello=MODELLO_APPROVATO,
    )


def verifica_integrita(percorso: Optional[Path]) -> dict[str, Any]:
    """SHA-256 del file montato contro quello approvato: nessun sostituto silenzioso."""
    if not percorso or not Path(percorso).is_file():
        return {
            "presente": False,
            "sha256": None,
            "atteso": SHA256_UFFICIALE,
            "integro": False,
            "messaggio": "asset della firma non disponibile: nessuna sintesi automatica",
        }
    lettore = hashlib.sha256()
    with open(percorso, "rb") as manico:
        for blocco in iter(lambda: manico.read(1 << 20), b""):
            lettore.update(blocco)
    calcolato = lettore.hexdigest()
    return {
        "presente": True,
        "sha256": calcolato,
        "atteso": SHA256_UFFICIALE,
        "integro": calcolato == SHA256_UFFICIALE,
        "messaggio": (
            "firma ufficiale verificata"
            if calcolato == SHA256_UFFICIALE
            else "il file non corrisponde alla firma ufficiale: verificare prima di montarlo"
        ),
    }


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


def stato(base: Optional[Path] = None, profilo: Optional[str] = None) -> dict[str, Any]:
    meta = leggi_meta(base)
    asset = asset_attuale(base)
    profilo_ora = str(profilo or leggi_config(base).get("profilo") or "brando").strip().lower()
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
        # 3.7.2 — chi parlerebbe adesso, e da dove arriva quella voce
        "risoluzione": risolvi_profilo(profilo_ora),
        # 3.7.5.3 (A.6) — «dichiarato · effettivo · causa»: se l'asset suona a una
        # velocità diversa da quella dichiarata, l'utente deve leggere il confronto e
        # la causa (la sorgente), non dedurne un difetto del motore. Nessun
        # ricampionamento: l'asset resta quello che è.
        "coerenza_asset": coerenza_velocita(meta, asset),
    }


def coerenza_velocita(
    meta: Optional[dict[str, Any]] = None, asset: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    """Velocità dichiarata contro velocità stimata dall'asset (sola lettura)."""
    meta = meta if isinstance(meta, dict) else {}
    asset = asset if isinstance(asset, dict) else {}
    dichiarata = meta.get("velocita")
    durata = asset.get("durata_sec")
    try:
        dichiarata_num = float(dichiarata) if dichiarata is not None else None
    except (TypeError, ValueError):
        dichiarata_num = None
    try:
        durata_num = float(durata) if durata is not None else None
    except (TypeError, ValueError):
        durata_num = None
    effettiva = None
    if durata_num and durata_num > 0:
        # la firma approvata dura DURATA_APPROVATA_SEC a VELOCITA_APPROVATA: se il
        # file dura di più, è stato pronunciato più lentamente, e viceversa
        effettiva = round(VELOCITA_APPROVATA * DURATA_APPROVATA_SEC / durata_num, 3)
    diversa = (
        dichiarata_num is not None
        and effettiva is not None
        and abs(dichiarata_num - effettiva) > 0.01
    )
    return {
        "dichiarata": dichiarata_num,
        "effettiva_stimata": effettiva,
        "durata_sec": durata_num,
        "riferimento": {"velocita": VELOCITA_APPROVATA, "durata_sec": DURATA_APPROVATA_SEC},
        "diversa": bool(diversa),
        "causa": "sorgente" if diversa else None,
        "ricampionamento": False,
        "nota": (
            "l'asset è stato pronunciato a una velocità diversa da quella dichiarata "
            "(causa: sorgente). Non si ricampiona: si dichiara."
            if diversa
            else "velocità dichiarata e asset coerenti"
        ),
    }


def risolvi_profilo(profilo: str) -> dict[str, Any]:
    """Il voice ID del profilo, risolto **dalla stessa funzione di tutto il resto**.

    Fino alla 3.7.1 questo modulo leggeva le preferenze con una funzione che non
    esisteva (`prefs.leggi_preferenze`): l'errore veniva inghiottito e il profilo
    risultava sempre senza voce, mentre Motori la mostrava. Ora c'è una sola
    fonte (3.7.2): `cartesia_tts.risolvi_voce`.
    """
    from kora_studio.agents import cartesia_tts

    try:
        return dict(cartesia_tts.risolvi_voce(profilo))
    except Exception as errore:  # risoluzione impossibile: si dice, non si finge
        return {
            "profilo": (profilo or "").strip().lower(),
            "voice_id": "",
            "origine": "errore",
            "dichiarata": False,
            "genere": "",
            "modello": "",
            "motivo": f"voce non risolvibile: {errore}",
        }


def _voce_per_profilo(profilo: str) -> str:
    """Compatibilità: voice ID del profilo (vuoto solo se la risoluzione fallisce)."""
    return str(risolvi_profilo(profilo).get("voice_id") or "")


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
    profilo = str(profilo_voce or cfg["profilo"]).strip().lower()
    risoluzione = risolvi_profilo(profilo)
    voce = str(voice_id or risoluzione.get("voice_id") or "").strip()
    risoluzione["voice_id"] = voce or risoluzione.get("voice_id", "")
    modello = ""
    if client is not None:
        modello = str(getattr(getattr(client, "settings", None), "model", "") or "")
    # Senza client (riuso) il modello è quello che l'app userebbe: così
    # l'impronta non cambia solo perché il client non è stato costruito.
    modello = modello or str(risoluzione.get("modello") or "")
    risoluzione["modello"] = modello

    if not voce:
        return {
            "ok": False,
            "motivo": (
                f"nessun Voice ID Cartesia per il profilo «{profilo}»: "
                "apri KORA → Motori → Cartesia, scegli la voce e salva"
            ),
            "riuso": False,
            "chiamate_api": 0,
            "config": cfg,
            "risoluzione": risoluzione,
        }

    marca = impronta(cfg, voice_id=voce, modello=modello)
    esistente = asset_attuale(base)

    # 3.7.3 (C12) — se esiste un asset **approvato**, il progetto chiede di
    # usarlo e **le parole sono le stesse**, si monta quello: un parametro di
    # calibrazione diverso (per esempio `velocita: 0.98` contro 0,88) non è un
    # motivo per sintetizzare. Prima la differenza di impronta faceva scattare
    # una nuova chiamata a Cartesia: una spesa non voluta e una voce diversa da
    # quella approvata. Cambiare il **testo**, invece, è una richiesta
    # esplicita di un altro parlato e resta una sintesi (dichiarata).
    stesso_testo = bool(esistente) and (
        str(esistente.get("testo") or "").strip() == str(cfg.get("testo") or "").strip()
    )
    if (
        esistente
        and esistente.get("approvato")
        and not forza
        and bool(cfg.get("usa_asset_approvato", True))
        and stesso_testo
    ):
        return {
            "ok": True,
            "riuso": True,
            "chiamate_api": 0,
            "file": esistente["file"],
            "durata_sec": esistente.get("durata_sec"),
            "approvato": True,
            "impronta": esistente.get("impronta"),
            "impronta_richiesta": marca,
            "parametri_diversi": esistente.get("impronta") != marca,
            "testo": esistente.get("testo") or cfg["testo"],
            "config": cfg,
            "risoluzione": risoluzione,
            "motivo": (
                "firma approvata riusata: nessuna chiamata a Cartesia"
                if esistente.get("impronta") == marca
                else "firma approvata riusata; i parametri del progetto differiscono "
                "da quelli approvati e la differenza è dichiarata nel manifest"
            ),
        }

    stesso_contenuto = bool(esistente) and esistente.get("impronta") == marca
    # Riuso: stessa firma già in libreria. Vale anche se non è ancora approvata
    # (l'utente deve poterla ascoltare e approvare senza pagare una seconda volta)
    # e anche senza client, come quando un Reel monta la firma esistente.
    if stesso_contenuto and not forza and (
        esistente.get("approvato") or client is None or cfg.get("usa_asset_approvato") is False
    ):
        approvato = bool(esistente.get("approvato"))
        return {
            "ok": True,
            "riuso": True,
            "chiamate_api": 0,
            "file": esistente["file"],
            "durata_sec": esistente.get("durata_sec"),
            "approvato": approvato,
            "impronta": marca,
            "testo": esistente.get("testo") or cfg["testo"],
            "config": cfg,
            "risoluzione": risoluzione,
            "motivo": (
                "firma approvata riusata: nessuna chiamata a Cartesia"
                if approvato
                else "firma già generata: ascoltala e approvala (nessuna nuova chiamata)"
            ),
        }

    if client is None:
        return {
            "ok": False,
            "motivo": (
                "Cartesia non è disponibile in questo momento: controlla la chiave API "
                "in Provider AI → Cartesia, poi riprova"
                if not esistente
                else "testo o voce sono cambiati: Cartesia non è disponibile per rigenerare la firma"
            ),
            "riuso": False,
            "chiamate_api": 0,
            "config": cfg,
            "risoluzione": risoluzione,
            "file": esistente.get("file") if esistente else None,
            "approvato": bool(esistente.get("approvato")) if esistente else False,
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
            "risoluzione": risoluzione,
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
        "risoluzione": risoluzione,
        "motivo": "firma generata ora: va ascoltata e approvata",
    }


def approva(base: Optional[Path] = None, *, approvato: bool = True) -> dict[str, Any]:
    meta = leggi_meta(base)
    if not meta or not Path(str(meta.get("file") or "")).is_file():
        return {"ok": False, "motivo": "nessun asset da approvare"}
    meta["approvato"] = bool(approvato)
    scrivi_meta(meta, base)
    return {"ok": True, "file": meta["file"], "approvato": meta["approvato"]}


def carica_esterno(
    percorso: Path,
    *,
    base: Optional[Path] = None,
    testo: Optional[str] = None,
    consenti_sostituzione_ufficiale: bool = False,
) -> dict[str, Any]:
    """Firma registrata dall'utente (studio, attore, mastering): si usa così com'è.

    Fase 0-bis (V01): se l'asset ufficiale attuale **è** la firma istituzionale
    approvata, questa funzione non lo sovrascrive. La sostituzione dell'istituzionale
    richiede una decisione esplicita (``consenti_sostituzione_ufficiale=True``), che
    nessun percorso dell'applicazione usa: il default è «non toccare».
    """
    origine = Path(percorso)
    if not origine.is_file():
        return {"ok": False, "motivo": f"file non trovato: {origine}"}
    if origine.suffix.lower() not in ESTENSIONI_AMMESSE:
        return {
            "ok": False,
            "motivo": f"formato non ammesso ({origine.suffix}): usa {', '.join(ESTENSIONI_AMMESSE)}",
        }
    attuale = asset_attuale(base)
    file_attuale = Path(str((attuale or {}).get("file") or ""))
    sha_attuale = (
        hashlib.sha256(file_attuale.read_bytes()).hexdigest()
        if file_attuale.is_file()
        else None
    )
    if sha_attuale == SHA256_UFFICIALE and not consenti_sostituzione_ufficiale:
        return {
            "ok": False,
            "bloccato_da": "fase0bis/Q3",
            "motivo": (
                "l'asset ufficiale è la firma istituzionale approvata: non si sostituisce "
                "importando un file. La nuova firma va aggiunta alla libreria e scelta nel "
                "progetto; la sostituzione dell'istituzionale richiede una decisione esplicita."
            ),
            "alternativa": "signature_library.registra_importazione",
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
    """**Deprecata** — resta come facciata del resolver canonico.

    3.7.5.3 (Fase 0-ter) — questa funzione non risolve più per conto proprio: la
    scelta dell'asset passa da ``firma_resolver.risolvi_per_reel`` (unico punto di
    risoluzione), con hash verificato e nessun ripiego silenzioso. La forma del
    risultato è quella storica, così chi la chiama ancora non cambia; ``genera``
    non viene più invocata e ``chiamate_api`` è sempre 0.
    """
    from kora_studio.core import firma_resolver

    cfg = normalizza_config(config)
    esito = firma_resolver.risolvi_per_reel(
        {"abilitata": bool(cfg.get("abilitata")), "config": cfg},
        base=base,
        client=client,
    )
    esito["impronta"] = esito.get("impronta_firma")
    esito["deprecato"] = True
    return esito
