"""3.7.5.2 — la firma sonora: una sola fonte per la decisione.

Prima di questa versione la domanda «questo Reel monta la firma?» aveva tre
risposte diverse a seconda di chi la leggeva:

* il pannello Voce mostrava l'**asset del brand** (`/api/brand/firma`) e sembrava
  dire «sì»;
* il Mixer leggeva `preferences.firma_vocale` e diceva «no sorgenti»;
* il preflight leggeva `reel_spec.firma_vocale` e diceva «sarà riusata».

Qui la risposta è **una**, con tre stati dichiarati e la provenienza:

===========================  ==========================================
stato                        significato
===========================  ==========================================
``non_specificata``          nessuno ha deciso: vale la predefinita del brand
``attiva``                   il progetto la chiede (vince sempre)
``disattivata``              il progetto la rifiuta (vince sempre)
===========================  ==========================================

Regole, in ordine:

1. `preferences.firma_vocale` è la **decisione** del progetto: se dichiara uno
   stato esplicito, vince su tutto.
2. Se il progetto non ha mai deciso, si legge `preferences.reel_spec.firma_vocale`
   — è il JSON che ha importato il Reel, e la sua dichiarazione non si butta
   (3.7.5.2: prima si buttava, e il Teaser 02 restava muto).
3. Se nessuno dei due dichiara nulla, vale la **predefinita del brand**
   (`kora_data/brand/firma_impostazioni.json`, accesa di default) e si monta la
   firma **approvata**: nessuna generazione, nessuna chiamata.

Nessuna di queste regole scrive sul progetto: la decisione è una lettura. Per
cambiarla serve un atto esplicito (`mixer.imposta_firma` o
`PATCH /api/projects/{id}/firma`), che crea una revisione come ogni altra scelta.

La firma **non dipende dalla narrazione**: `abilitata` qui non guarda
`voiceover_abilitato` né `senza_voce`. L'unico silenziamento totale è
`senza_audio`, che il piano audio applica come guadagno 0 dichiarandolo.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Optional

from kora_studio.config import DATA_DIR

#: cartella del brand: `base` in tutte le funzioni di questo modulo è **questa**
#: (le funzioni di `sonic_signature` ricevono invece `brand/sonic_signature`)
BRAND_DIR = Path(DATA_DIR) / "brand"

#: protocollo della decisione (non della libreria): cambia solo se cambia il senso
PROTOCOLLO = "kora-firma-sonora/1"

#: i tre stati dichiarabili. `non_specificata` **non** è «spenta»: è «decidi tu»
STATI: tuple[str, ...] = ("non_specificata", "attiva", "disattivata")

#: la predefinita per i nuovi Reel: accesa (mandato 3.7.5.2, punto A.4)
PREDEFINITA_NUOVI_PROGETTI = True

#: identificativo della firma istituzionale nella libreria
ID_ISTITUZIONALE = "istituzionale"

#: posizioni ammesse per la firma nel Reel
POSIZIONI: tuple[str, ...] = ("intro", "outro", "fine", "secondi")


def _canonico(dati: Any) -> str:
    return json.dumps(dati, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":"))


def _sha(dati: Any) -> str:
    return hashlib.sha256(_canonico(dati).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# impostazioni della firma (brand)
# --------------------------------------------------------------------------- #
def cartella_brand(base: Optional[Path] = None) -> Path:
    return Path(base) if base else BRAND_DIR


def cartella_firma(base: Optional[Path] = None) -> Path:
    """Dove vive l'asset approvato (la cartella che `sonic_signature` si aspetta)."""
    return cartella_brand(base) / "sonic_signature"


def percorso_impostazioni(base: Optional[Path] = None) -> Path:
    # nessuna cartella creata in lettura: la decisione non deve avere effetti
    return cartella_brand(base) / "firma_impostazioni.json"


def impostazioni(base: Optional[Path] = None) -> dict[str, Any]:
    """La predefinita del brand: accesa di default, modificabile solo a mano."""
    percorso = percorso_impostazioni(base)
    dati: dict[str, Any] = {}
    if percorso.is_file():
        try:
            letto = json.loads(percorso.read_text(encoding="utf-8"))
            dati = letto if isinstance(letto, dict) else {}
        except (OSError, json.JSONDecodeError):
            dati = {}
    predefinita = dati.get("predefinita_nuovi_progetti")
    return {
        "protocollo": "kora-firma-impostazioni/1",
        "predefinita_nuovi_progetti": PREDEFINITA_NUOVI_PROGETTI
        if predefinita is None
        else bool(predefinita),
        "firma_predefinita": str(dati.get("firma_predefinita") or ID_ISTITUZIONALE),
        "file": str(percorso),
        "esiste": percorso.is_file(),
    }


def scrivi_impostazioni(
    *,
    predefinita_nuovi_progetti: Optional[bool] = None,
    firma_predefinita: Optional[str] = None,
    base: Optional[Path] = None,
) -> dict[str, Any]:
    """Scrive le impostazioni del brand. Non tocca i progetti esistenti."""
    percorso = percorso_impostazioni(base)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    attuali = impostazioni(base)
    dati = {
        "protocollo": "kora-firma-impostazioni/1",
        "predefinita_nuovi_progetti": attuali["predefinita_nuovi_progetti"]
        if predefinita_nuovi_progetti is None
        else bool(predefinita_nuovi_progetti),
        "firma_predefinita": str(firma_predefinita or attuali["firma_predefinita"]),
    }
    percorso.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
    return impostazioni(base)


# --------------------------------------------------------------------------- #
# gli stati dichiarati
# --------------------------------------------------------------------------- #
def stato_dichiarato(blocco: Any) -> str:
    """Lo stato che un blocco `firma_vocale` dichiara, senza inventare nulla."""
    if not isinstance(blocco, dict) or not blocco:
        return "non_specificata"
    stato = str(blocco.get("stato") or "").strip().lower().replace(" ", "_")
    if stato in STATI:
        return stato
    if stato in ("attivo", "accesa", "acceso", "on", "si", "sì"):
        return "attiva"
    if stato in ("spenta", "spento", "off", "no"):
        return "disattivata"
    if isinstance(blocco.get("abilitata"), bool):
        return "attiva" if blocco["abilitata"] else "disattivata"
    return "non_specificata"


def _blocco_progetto(prefs: dict[str, Any]) -> Optional[dict[str, Any]]:
    blocco = prefs.get("firma_vocale")
    return blocco if isinstance(blocco, dict) and blocco else None


def _blocco_reel_spec(prefs: dict[str, Any]) -> Optional[dict[str, Any]]:
    reel = prefs.get("reel_spec")
    if not isinstance(reel, dict):
        return None
    blocco = reel.get("firma_vocale")
    return blocco if isinstance(blocco, dict) and blocco else None


# --------------------------------------------------------------------------- #
# la decisione
# --------------------------------------------------------------------------- #
def _config_da_brand(base: Optional[Path] = None) -> dict[str, Any]:
    """I parametri della firma approvata, non quelli «di comodo» del motore."""
    from kora_studio.agents import sonic_signature

    cfg = sonic_signature.config_default()
    cfg["abilitata"] = True
    cfg["profilo"] = "brando"
    cfg["testo"] = sonic_signature.TESTO_FIRMA
    cfg["usa_asset_approvato"] = True
    cfg["velocita"] = sonic_signature.VELOCITA_APPROVATA
    meta = sonic_signature.leggi_meta(cartella_firma(base))
    if str(meta.get("testo") or "").strip():
        cfg["testo"] = str(meta["testo"]).strip()
    if str(meta.get("profilo") or "").strip():
        cfg["profilo"] = str(meta["profilo"]).strip().lower()
    if meta.get("velocita") is not None:
        cfg["velocita"] = meta["velocita"]
    cfg["firma_id"] = ID_ISTITUZIONALE
    return cfg


def _coerenza_brand(asset: Optional[dict[str, Any]], base: Optional[Path]) -> dict[str, Any]:
    """Le preferenze generali del brand dicono la stessa cosa dell'asset approvato?

    Non corregge nulla: dichiara. Se il brand dice «velocità 0,98» e l'asset
    approvato è 0,88, la verità è l'asset (è quello che si sente) e la differenza
    va mostrata, non nascosta da una sovrascrittura.
    """
    from kora_studio.agents import sonic_signature

    brand = sonic_signature.leggi_config(cartella_brand(base))
    meta = asset or {}
    confronto = {
        "testo": {"brand": brand.get("testo"), "asset": meta.get("testo")},
        "profilo": {"brand": brand.get("profilo"), "asset": meta.get("profilo")},
        "velocita": {"brand": brand.get("velocita"), "asset": meta.get("velocita")},
    }
    note: list[str] = []
    if not asset:
        note.append("nessun asset approvato in libreria: la firma non si può montare")
    else:
        for campo in ("testo", "profilo", "velocita"):
            sinistra = confronto[campo]["brand"]
            destra = confronto[campo]["asset"]
            if sinistra is None or destra is None:
                continue
            if campo == "velocita":
                uguale = abs(float(sinistra) - float(destra)) < 1e-9
            else:
                uguale = str(sinistra).strip().lower() == str(destra).strip().lower()
            if not uguale:
                note.append(
                    f"{campo}: le preferenze del brand dicono «{sinistra}», "
                    f"l'asset approvato è «{destra}» — vale l'asset approvato"
                )
    return {"ok": not note, "note": note, "confronto": confronto}


def decisione(
    progetto_o_preferenze: Optional[dict[str, Any]],
    *,
    base: Optional[Path] = None,
) -> dict[str, Any]:
    """La decisione sulla firma, con provenienza, motivo e coerenza del brand."""
    from kora_studio.agents import sonic_signature

    dati = progetto_o_preferenze or {}
    prefs = dati.get("preferences") if isinstance(dati.get("preferences"), dict) else dati

    blocco = _blocco_progetto(prefs)
    origine = "progetto"
    if stato_dichiarato(blocco) == "non_specificata":
        blocco = _blocco_reel_spec(prefs)
        origine = "reel_spec"
    stato = stato_dichiarato(blocco)

    asset = sonic_signature.asset_attuale(cartella_firma(base))
    approvata = bool((asset or {}).get("approvato"))
    coerenza = _coerenza_brand(asset, base)
    configurazione = impostazioni(base)

    if stato == "non_specificata":
        origine = "predefinita_brand"
        config = _config_da_brand(base)
        abilitata = bool(configurazione["predefinita_nuovi_progetti"]) and approvata
        if not configurazione["predefinita_nuovi_progetti"]:
            motivo = (
                "nessuna scelta nel progetto e la predefinita del brand è spenta: "
                "la firma non si monta (si accende dal Mixer)"
            )
        elif not approvata:
            motivo = (
                "nessuna scelta nel progetto: servirebbe la firma predefinita del brand, "
                "ma non c'è un asset approvato in libreria"
            )
        else:
            motivo = "nessuna scelta nel progetto: si monta la firma istituzionale approvata"
    else:
        config = sonic_signature.normalizza_config(blocco)
        config["firma_id"] = str(blocco.get("firma_id") or ID_ISTITUZIONALE)
        abilitata = stato == "attiva"
        if stato == "attiva":
            motivo = (
                "firma richiesta dal progetto: si monta l'asset approvato (zero chiamate)"
                if approvata
                else "firma richiesta dal progetto, ma in libreria non c'è un asset approvato"
            )
        else:
            motivo = "firma disattivata esplicitamente dal progetto"
        if origine == "reel_spec":
            motivo += " — dichiarazione del reel_spec, non ancora materializzata nello stato"

    montabile = bool(
        abilitata and approvata and asset and Path(str(asset.get("file") or "")).is_file()
    )
    firma = {
        "id": str(config.get("firma_id") or ID_ISTITUZIONALE),
        "approvata": approvata,
        "presente": bool(asset),
        "file": (asset or {}).get("file"),
        "durata_sec": (asset or {}).get("durata_sec"),
        "sha256": (asset or {}).get("sha256"),
        "testo": (asset or {}).get("testo") or config.get("testo"),
        "profilo": (asset or {}).get("profilo") or config.get("profilo"),
        "velocita": (asset or {}).get("velocita"),
        "impronta_parametri": (asset or {}).get("impronta"),
    }
    config["abilitata"] = bool(abilitata)
    risultato = {
        "protocollo": PROTOCOLLO,
        "stato": stato if abilitata or stato != "non_specificata" else "non_specificata",
        "abilitata": bool(abilitata),
        "montabile": montabile,
        "origine": origine,
        "motivo": motivo,
        "config": config,
        "firma": firma,
        "predefinita": configurazione,
        "coerenza": coerenza,
        "indipendente_dalla_voce": True,
        "chiamate_api": 0,
        "da": {
            "progetto": "preferences.firma_vocale",
            "reel_spec": "preferences.reel_spec.firma_vocale",
            "predefinita_brand": "brand/firma_impostazioni.json",
        },
    }
    risultato["impronta"] = _sha(
        {
            "stato": risultato["stato"],
            "abilitata": risultato["abilitata"],
            "origine": risultato["origine"],
            "config": config,
            "firma": {k: firma.get(k) for k in ("id", "sha256", "file", "durata_sec")},
        }
    )
    return risultato


def stato_breve(progetto_o_preferenze: Optional[dict[str, Any]], *, base: Optional[Path] = None) -> dict[str, Any]:
    """Quel che serve a un pannello: stato, provenienza, motivo, montabile."""
    d = decisione(progetto_o_preferenze, base=base)
    return {
        "stato": d["stato"],
        "abilitata": d["abilitata"],
        "montabile": d["montabile"],
        "origine": d["origine"],
        "motivo": d["motivo"],
        "impronta": d["impronta"],
        "coerenza_ok": d["coerenza"]["ok"],
        "coerenza_note": d["coerenza"]["note"],
        "firma": d["firma"],
    }


def posizione_secondi(
    decisione_firma: dict[str, Any],
    *,
    durata_totale: float,
    inizio_outro: Optional[float] = None,
    durata_firma: Optional[float] = None,
) -> float:
    """Dove entra la firma: intro, outro, fine Reel o un secondo dichiarato."""
    config = decisione_firma.get("config") or {}
    posizione = str(config.get("posizione") or "outro").strip().lower()
    ingresso = float(config.get("ingresso_secondi") or 0.0)
    lunghezza = float(durata_firma or (decisione_firma.get("firma") or {}).get("durata_sec") or 0.0)
    if posizione == "intro":
        return max(0.0, ingresso)
    if posizione == "secondi":
        try:
            punto = float(config.get("punto_sec") or 0.0)
        except (TypeError, ValueError):
            punto = 0.0
        return max(0.0, min(punto, max(0.0, float(durata_totale) - lunghezza)))
    if posizione == "fine" or inizio_outro is None:
        return round(max(0.0, float(durata_totale) - lunghezza - 0.15), 3)
    return round(max(0.0, float(inizio_outro) + ingresso), 3)
