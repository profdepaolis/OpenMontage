"""Importazione di un Reel «scritto fuori» (ChatGPT): protocollo `kora-reel/2`.

Perché esiste: l'Art Director progetta la campagna dove vuole (per esempio in un
progetto ChatGPT con la filosofia KORA), ma il Reel deve nascere con le regole
dell'app. Qui il file diventa scene vere, senza ricopiare niente a mano.

Protocollo v2 (3.6.21):
- limiti tecnici larghi (1–30 scene, 0,5–60 s per scena, 3–180 s in totale);
- i consigli editoriali (parole al secondo, lunghezza sottotitoli) sono **avvisi**,
  mai blocchi: l'Art Director decide;
- voiceover facoltativo a livello di progetto e di singola scena;
- clip video usate integralmente o per un intervallo (`trim_in`/`trim_out`), anche
  più volte e in più scene, senza copiare il file;
- testi a schermo multipli e temporizzati, relativi all'inizio della scena;
- modalità creative (NARRATIVE, CINEMATIC, TEASER, VISUAL_ONLY, CUSTOM);
- formati 9:16, 4:5, 1:1, 16:9 e fps 24/25/30/60;
- i file `kora-reel/1` restano validi: vengono letti e interpretati come v2.

Regole di questa unità:
- o si importa intero, o non si importa nulla;
- blocca solo ciò che è tecnicamente impossibile o indispensabile e mancante;
- non inventa: ciò che non sa lo dichiara (`avvisi`, `limiti_render`).
"""

from __future__ import annotations

import math
import uuid
from typing import Any, Optional

FORMATO_V2 = "kora-reel/2"
FORMATO_V1 = "kora-reel/1"
FORMATI_ACCETTATI = (FORMATO_V2, FORMATO_V1)

FPS_AMMESSI = (24, 25, 30, 60)
FPS_DEFAULT = 25

FORMATI_VIDEO = ("9:16", "4:5", "1:1", "16:9")
FORMATO_VIDEO_DEFAULT = "9:16"

PRESET = (
    "KORA Cinematic Identity",
    "KORA Experience",
    "KORA Seasonal",
    "KORA Editorial",
    "KORA Custom",
)

MODALITA_CREATIVE = ("NARRATIVE", "CINEMATIC", "TEASER", "VISUAL_ONLY", "CUSTOM")

VOCI = ("brando", "tiziana", "felice")

INQUADRATURE = (
    "campo_ampio",
    "piano_medio",
    "dettaglio_ravvicinato",
    "primissimo_piano",
    "outro_logo",
)

#: `none` = nessun movimento: le clip già animate non vanno toccate.
MOVIMENTI = (
    "none",
    "slow_push_in",
    "slow_pull_out",
    "pan_left",
    "pan_right",
    "tilt_up",
    "tilt_down",
    "micro_parallax",
    "static_breathe",
)

#: `none` = stacco netto, senza effetti.
TRANSIZIONI = ("none", "cross_dissolve", "warm_fade", "cut_on_motion", "fade_black")

MODALITA_PRODUZIONE = ("AUTO", "GUIDATA")

POSIZIONI_TESTO = ("center", "top", "bottom", "top_left", "top_right", "bottom_left", "bottom_right")

ANIMAZIONI = ("nessuna", "fade_in", "fade_out", "fade_in_out", "slide_up", "slide_down", "scale_in")

TIPI_INTRO = ("nessuna", "logo", "immagine", "video")
TIPI_OUTRO = ("nessuna", "logo", "slogan", "logo_cta", "personalizzata")

SINONIMI_INQUADRATURA = {
    "campo ampio": "campo_ampio",
    "campo lungo": "campo_ampio",
    "wide": "campo_ampio",
    "piano medio": "piano_medio",
    "medium": "piano_medio",
    "dettaglio": "dettaglio_ravvicinato",
    "dettaglio ravvicinato": "dettaglio_ravvicinato",
    "close up": "dettaglio_ravvicinato",
    "primissimo piano": "primissimo_piano",
    "primissimo": "primissimo_piano",
    "logo": "outro_logo",
    "chiusura": "outro_logo",
}

SINONIMI_MOVIMENTO = {
    "nessuno": "none",
    "ferma": "none",
    "nulla": "none",
    "carrello avanti": "slow_push_in",
    "zoom in": "slow_push_in",
    "push in": "slow_push_in",
    "carrello indietro": "slow_pull_out",
    "zoom out": "slow_pull_out",
    "panoramica sinistra": "pan_left",
    "pan sinistra": "pan_left",
    "panoramica destra": "pan_right",
    "pan destra": "pan_right",
    "tilt su": "tilt_up",
    "tilt giù": "tilt_down",
    "tilt giu": "tilt_down",
    "parallasse": "micro_parallax",
    "fermo": "static_breathe",
    "statico": "static_breathe",
}

SINONIMI_TRANSIZIONE = {
    "nessuna": "none",
    "secca": "none",
    "dissolvenza": "cross_dissolve",
    "dissolvenza incrociata": "cross_dissolve",
    "fade caldo": "warm_fade",
    "stacco": "cut_on_motion",
    "cut": "cut_on_motion",
    "nero": "fade_black",
    "fade a nero": "fade_black",
}

#: limiti **tecnici** effettivi (bloccano solo questi)
LIMITI = {
    "scene_min": 1,
    "scene_max": 30,
    "durata_scena_min_sec": 0.5,
    "durata_scena_max_sec": 60.0,
    "durata_reel_min_sec": 3.0,
    "durata_reel_max_sec": 180.0,
    "testi_per_scena_max": 6,
    "formati_materiale": [".jpg", ".jpeg", ".png", ".heic", ".mp4", ".mov", ".m4v"],
}

#: consigli editoriali: **non bloccano**, producono solo avvisi
CONSIGLI = {
    "parole_al_secondo_max": 2.6,
    "sottotitolo_caratteri_max": 84,
    "scene_consigliate": "4–9 per un Reel social",
    "durata_reel_consigliata_sec": "15–45",
}


class ReelSpecError(ValueError):
    """Il file non è importabile. `problemi` elenca ogni errore con il suo percorso."""

    def __init__(self, problemi: list[str]):
        self.problemi = problemi
        super().__init__("; ".join(problemi))


def _norm(valore: Any) -> str:
    return str(valore or "").strip()


def _enum(
    valore: Any,
    ammessi: tuple[str, ...],
    sinonimi: dict[str, str],
    campo: str,
    problemi: list[str],
    *,
    default: str = "",
) -> str:
    grezzo = _norm(valore).lower().replace("-", "_")
    if not grezzo:
        if default:
            return default
        problemi.append(f"{campo}: manca (valori ammessi: {', '.join(ammessi)})")
        return ""
    candidato = sinonimi.get(grezzo.replace("_", " "), grezzo)
    if candidato not in ammessi and grezzo in ammessi:
        candidato = grezzo
    if candidato not in ammessi:
        problemi.append(f"{campo}: «{valore}» non è ammesso (usa uno di: {', '.join(ammessi)})")
        return ""
    return candidato


def _numero(
    valore: Any, campo: str, problemi: list[str], *, minimo: Optional[float] = None, default: Optional[float] = None
) -> float:
    if valore is None or valore == "":
        if default is not None:
            return float(default)
        problemi.append(f"{campo}: serve un numero")
        return 0.0
    try:
        numero = float(valore)
    except (TypeError, ValueError):
        problemi.append(f"{campo}: serve un numero (trovato: {valore!r})")
        return 0.0
    if math.isnan(numero) or math.isinf(numero):
        problemi.append(f"{campo}: numero non valido")
        return 0.0
    if minimo is not None and numero < minimo:
        problemi.append(f"{campo}: deve essere almeno {minimo:g}")
        return 0.0
    return numero


#: 3.7.1 — vocabolario del contrasto adattivo dei testi
#: 3.7.5.1 — `correzioni_automatiche` e `consenti_riposizionamento` erano
#: ignorati dal protocollo: un file che spegneva le correzioni non otteneva
#: nulla, e il motore aggiungeva velo e gradiente come se nulla fosse.
CONTRASTO_CHIAVI = (
    "automatico", "colore", "ombra", "contorno", "gradiente", "sfondo", "opacita",
    "rapporto_minimo", "correzioni_automatiche", "consenti_riposizionamento",
)


def _contrasto_testo(grezzo: Any, dove: str, problemi: list[str], avvisi: list[str]) -> dict[str, Any]:
    """Valida il blocco `contrasto` di un testo. Campi ignoti: avviso, non blocco."""
    if grezzo in (None, "", {}):
        return {}
    if not isinstance(grezzo, dict):
        problemi.append(f"{dove}.contrasto: deve essere un oggetto")
        return {}
    for chiave in grezzo:
        if chiave not in CONTRASTO_CHIAVI:
            avvisi.append(f"{dove}.contrasto.{chiave}: campo non riconosciuto, ignorato.")
    risultato: dict[str, Any] = {}
    if "automatico" in grezzo:
        risultato["automatico"] = bool(grezzo.get("automatico"))
    # 3.7.5.1 — l'autorizzazione a modificare il visual si dichiara e si conserva:
    # il valore `False` è una scelta, non l'assenza di un valore
    for chiave in ("correzioni_automatiche", "consenti_riposizionamento"):
        if chiave in grezzo and grezzo.get(chiave) is not None:
            risultato[chiave] = bool(grezzo.get(chiave))
    if grezzo.get("colore") not in (None, ""):
        risultato["colore"] = str(grezzo.get("colore"))
    if grezzo.get("opacita") not in (None, ""):
        opacita = _numero(grezzo.get("opacita"), f"{dove}.contrasto.opacita", problemi, minimo=0.1, default=1.0)
        risultato["opacita"] = round(min(1.0, opacita), 3)
    if grezzo.get("rapporto_minimo") not in (None, ""):
        rapporto = _numero(
            grezzo.get("rapporto_minimo"), f"{dove}.contrasto.rapporto_minimo", problemi, minimo=1.0, default=4.5
        )
        risultato["rapporto_minimo"] = round(min(21.0, rapporto), 2)

    for chiave, ammessi in (
        ("ombra", ("attiva", "consentita", "opacita", "raggio", "offset")),
        ("contorno", ("attivo", "consentito", "spessore", "opacita")),
        ("gradiente", ("attivo", "consentito", "opacita", "feather")),
        ("sfondo", ("attivo", "consentito", "opacita", "raggio", "margine")),
    ):
        blocco = grezzo.get(chiave)
        if blocco is None:
            continue
        if isinstance(blocco, bool):
            risultato[chiave] = {"attiva" if chiave == "ombra" else "attivo": blocco}
            continue
        if not isinstance(blocco, dict):
            problemi.append(f"{dove}.contrasto.{chiave}: oggetto o true/false")
            continue
        pulito = {k: v for k, v in blocco.items() if k in ammessi and v is not None}
        for campo in ("opacita",):
            if campo in pulito:
                valore = _numero(pulito[campo], f"{dove}.contrasto.{chiave}.{campo}", problemi, minimo=0, default=0.3)
                pulito[campo] = round(min(1.0, valore), 3)
        risultato[chiave] = pulito
    return risultato


#: i campi che una **scena** può dichiarare (3.7.5.1: pubblicati e controllati)
CAMPI_SCENA_LETTI: tuple[str, ...] = (
    "numero", "durata_secondi", "durata", "voce", "spoken_text", "testo_voce",
    "sottotitolo", "subtitle_text", "titolo_schermo", "testi_schermo",
    "voiceover_abilitato", "trim_in", "trim_out", "movimento", "inquadratura",
    "obiettivo", "narrative_goal", "materiale", "asset", "transizione", "perche",
    "visual_rationale", "sfx", "outro", "audio_originale", "volume_originale",
)

#: i campi che un **progetto** può dichiarare
CAMPI_PROGETTO_LETTI: tuple[str, ...] = (
    "titolo", "tema", "obiettivo", "pubblico", "call_to_action", "preset",
    "modalita_creativa", "produzione", "fps", "formato_video", "durata_secondi",
    "voce", "voiceover_abilitato", "senza_voce", "senza_audio", "formato",
    "protocollo", "intro", "outro", "caption_style", "testi_contrasto",
    "dissolvenza_finale_sec", "testi_outro", "rifiuta_materiali_mancanti",
)


#: i campi che un testo di `testi_schermo` può dichiarare.
#:
#: 3.7.5.1 — prima erano impliciti: un file che scriveva `dimensione_px` o un
#: blocco `tipografia` di scena veniva importato **senza dire nulla**, e i valori
#: sparivano. Ora l'elenco è pubblicato (anche da `/api/reel/spec`), i campi
#: sconosciuti producono un avviso, e i sinonimi noti vengono ricondotti.
CAMPI_TESTO_LETTI: tuple[str, ...] = (
    "testo", "text", "inizio", "fine", "posizione", "font", "famiglia",
    "animazione_ingresso", "animazione_uscita", "ruolo", "contrasto", "stile",
    "dimensione", "colore", "colore_hex", "allineamento", "spaziatura", "opacita",
    "peso", "interlinea", "larghezza_massima", "gestione_righe", "durata_animazione",
    "ombra", "contorno", "gradiente", "sfondo",
)

#: sinonimi accettati nei testi: nome usato → nome canonico
SINONIMI_TESTO: dict[str, str] = {
    "dimensione_px": "dimensione",
    "size_px": "dimensione",
    "font_size": "dimensione",
    "dimension": "dimensione",
    "position": "posizione",
    "align": "allineamento",
    "color": "colore_hex",
    "style": "stile",
    "tipografia": "stile",
}

#: i campi di stile ammessi dentro il blocco annidato `stile`
CAMPI_STILE_ANNIDATO: tuple[str, ...] = (
    "famiglia", "font", "dimensione", "peso", "colore", "colore_hex", "opacita",
    "posizione", "allineamento", "interlinea", "spaziatura", "larghezza_massima",
    "gestione_righe", "animazione_ingresso", "animazione_uscita", "durata_animazione",
    "ombra", "contorno", "gradiente", "sfondo", "contrasto",
)


def _stile_testo(testo: dict[str, Any], dove: str, avvisi: list[str]) -> dict[str, Any]:
    """Il blocco `stile` di un testo: chiavi note passate, ignote dichiarate.

    Il blocco è la forma **canonica** dell'elemento; i campi piatti restano la
    forma del protocollo e vincono sui conflitti (regola dichiarata in
    `kora_studio.agents.testi.stile_da_import`).
    """
    grezzo = testo.get("stile")
    if grezzo in (None, "", {}):
        return {}
    if not isinstance(grezzo, dict):
        avvisi.append(f"{dove}.stile: deve essere un oggetto, ignorato.")
        return {}
    stile: dict[str, Any] = {}
    for chiave, valore in grezzo.items():
        canonica = SINONIMI_TESTO.get(chiave, chiave)
        if canonica not in CAMPI_STILE_ANNIDATO:
            avvisi.append(
                f"{dove}.stile.{chiave}: campo non riconosciuto, ignorato "
                f"(ammessi: {', '.join(CAMPI_STILE_ANNIDATO)})."
            )
            continue
        if valore is None:
            continue
        if canonica == "contrasto":
            contrasto = _contrasto_testo(valore, f"{dove}.stile.contrasto", [], avvisi)
            if contrasto:
                stile["contrasto"] = contrasto
            continue
        stile[canonica] = valore
    return stile


def _testi_schermo(grezzi: Any, percorso: str, durata: float, problemi: list[str], avvisi: list[str]) -> list[dict[str, Any]]:
    """Testi editoriali con tempi **relativi all'inizio della scena**."""
    if grezzi in (None, ""):
        return []
    if not isinstance(grezzi, list):
        problemi.append(f"{percorso}.testi_schermo: deve essere una lista")
        return []
    if len(grezzi) > LIMITI["testi_per_scena_max"]:
        problemi.append(
            f"{percorso}.testi_schermo: {len(grezzi)} testi, il massimo tecnico è "
            f"{LIMITI['testi_per_scena_max']} per scena"
        )
    testi: list[dict[str, Any]] = []
    for indice, testo in enumerate(grezzi):
        dove = f"{percorso}.testi_schermo[{indice}]"
        if isinstance(testo, str):
            testo = {"testo": testo}
        if not isinstance(testo, dict):
            problemi.append(f"{dove}: deve essere un oggetto o una stringa")
            continue
        # 3.7.5.1 — niente si ignora in silenzio: i sinonimi noti si ricondotti,
        # i nomi sconosciuti diventano un avviso con l'elenco di quelli ammessi
        for chiave in list(testo):
            canonica = SINONIMI_TESTO.get(chiave)
            if canonica and canonica not in testo:
                testo = {**testo, canonica: testo[chiave]}
        for chiave in testo:
            if chiave not in CAMPI_TESTO_LETTI and chiave not in SINONIMI_TESTO:
                letto = SINONIMI_TESTO.get(chiave)
                avvisi.append(
                    f"{dove}.{chiave}: campo non riconosciuto, ignorato"
                    + (f" (il nome accettato è «{letto}»)." if letto else
                       f" (ammessi: {', '.join(CAMPI_TESTO_LETTI)}).")
                )
        contenuto = _norm(testo.get("testo") or testo.get("text"))
        if not contenuto:
            problemi.append(f"{dove}.testo: vuoto")
            continue
        inizio = _numero(testo.get("inizio"), f"{dove}.inizio", problemi, minimo=0, default=0.0)
        fine = _numero(testo.get("fine"), f"{dove}.fine", problemi, minimo=0, default=durata)
        if durata and fine > durata + 0.001:
            problemi.append(f"{dove}.fine: {fine:g} s supera la durata della scena ({durata:g} s)")
        if fine <= inizio:
            problemi.append(f"{dove}: «fine» ({fine:g} s) deve venire dopo «inizio» ({inizio:g} s)")
        posizione = _enum(
            testo.get("posizione", "center"), POSIZIONI_TESTO, {}, f"{dove}.posizione", problemi, default="center"
        )
        ingresso = _norm(testo.get("animazione_ingresso") or "fade_in").lower()
        uscita = _norm(testo.get("animazione_uscita") or "fade_out").lower()
        if ingresso not in ANIMAZIONI:
            avvisi.append(f"{dove}.animazione_ingresso: «{ingresso}» non riconosciuta, uso fade_in.")
            ingresso = "fade_in"
        if uscita not in ANIMAZIONI:
            avvisi.append(f"{dove}.animazione_uscita: «{uscita}» non riconosciuta, uso fade_out.")
            uscita = "fade_out"
        voce: dict[str, Any] = {
            "testo": contenuto,
            "inizio": round(inizio, 3),
            "fine": round(fine, 3),
            "posizione": posizione,
            "font": _norm(testo.get("font") or "brand_default"),
            "animazione_ingresso": ingresso,
            "animazione_uscita": uscita,
        }
        # 3.7.2 — il ruolo tipografico si dichiara nel file (titolo, sottotitolo,
        # cta, editoriale): è lo stesso vocabolario del Typography Studio e del
        # render, così un testo non cambia aspetto passando dal JSON al pannello.
        ruolo = _norm(testo.get("ruolo")).lower()
        if ruolo:
            from kora_studio.agents import typography as _tipografia

            if ruolo in _tipografia.RUOLI:
                voce["ruolo"] = ruolo
            else:
                avvisi.append(
                    f"{dove}.ruolo: «{ruolo}» non riconosciuto, uso il ruolo dedotto dalla posizione."
                )
        # campi facoltativi di stile: passano solo se dichiarati
        for campo in (
            "dimensione", "colore", "colore_hex", "allineamento", "spaziatura", "opacita",
            "peso", "interlinea", "larghezza_massima", "gestione_righe", "durata_animazione",
        ):
            if testo.get(campo) not in (None, ""):
                voce[campo] = testo[campo]
        # 3.7.5.1 — anche il blocco annidato `stile` (e il sinonimo `tipografia`)
        # conserva i suoi campi: piatti e annidati arrivano entrambi all'elemento.
        # I default che questa funzione scrive (posizione «center», animazioni
        # «fade_in») non sono dichiarazioni del file: se il blocco annidato dice
        # altro, il default viene allineato e **non** si registra un conflitto.
        annidato = _stile_testo(testo, dove, avvisi)
        if annidato:
            for chiave, valore in annidato.items():
                if chiave == "contrasto":
                    continue
                if chiave not in testo and chiave not in SINONIMI_TESTO:
                    voce[chiave] = valore
            voce["stile"] = {**(voce.get("stile") or {}), **annidato}
        # 3.7.1 — contrasto adattivo: automatico salvo impianto manuale
        contrasto = _contrasto_testo(testo.get("contrasto"), dove, problemi, avvisi)
        if contrasto:
            voce["contrasto"] = contrasto
        if len(contenuto) > CONSIGLI["sottotitolo_caratteri_max"]:
            avvisi.append(
                f"{dove}: {len(contenuto)} caratteri, oltre i "
                f"{CONSIGLI['sottotitolo_caratteri_max']} consigliati per una lettura rapida."
            )
        testi.append(voce)
    return testi


def _firma_vocale(grezzo: Any, problemi: list[str], avvisi: list[str]) -> dict[str, Any]:
    """3.7.1 — KORA Sonic Signature: elemento autonomo, spento se non richiesto.

    3.7.5.2 — il silenzio del JSON **non** è più una disattivazione: se il blocco
    manca, il risultato è vuoto (`{}`) e la decisione resta «non specificata»,
    quindi vale la predefinita del brand. Un `abilitata: false` scritto, invece,
    resta una scelta esplicita e viene conservato come `stato: "disattivata"`.
    """
    from kora_studio.agents.sonic_signature import normalizza_config

    if grezzo in (None, "", {}):
        return {}
    if isinstance(grezzo, bool):
        grezzo = {"abilitata": grezzo}
    if not isinstance(grezzo, dict):
        problemi.append("audio.firma_vocale: deve essere un oggetto")
        return normalizza_config({})
    chiavi = {
        "abilitata",
        "stato",
        "firma_id",
        "punto_sec",
        "profilo",
        "testo",
        "usa_asset_approvato",
        "posizione",
        "volume",
        "ducking_musica",
        "ingresso_secondi",
        "dissolvenza_musica_sec",
        "velocita",
        "emozione",
        "asset",
    }
    for chiave in grezzo:
        if chiave not in chiavi:
            avvisi.append(f"audio.firma_vocale.{chiave}: campo non riconosciuto, ignorato.")
    cfg = normalizza_config({k: v for k, v in grezzo.items() if k in chiavi})
    if grezzo.get("asset"):
        cfg["asset"] = str(grezzo["asset"])
    if cfg["abilitata"] and not str(cfg.get("testo") or "").strip():
        problemi.append("audio.firma_vocale.testo: vuoto")
    # 3.7.5.2 — lo stato dichiarato viaggia con il blocco: chi legge non deve
    # indovinare se «abilitata: false» era una scelta o un default
    stato = str(grezzo.get("stato") or "").strip().lower()
    if stato in ("non_specificata", "attiva", "disattivata"):
        cfg["stato"] = stato
        cfg["abilitata"] = stato == "attiva"
    else:
        cfg["stato"] = "attiva" if cfg["abilitata"] else "disattivata"
    return cfg


def _intro_outro(grezzo: Any, tipo_ammessi: tuple[str, ...], campo: str, problemi: list[str], avvisi: list[str]) -> dict[str, Any]:
    if grezzo in (None, ""):
        return {"tipo": "nessuna", "durata_secondi": 0.0, "materiale": "", "testo": ""}
    if isinstance(grezzo, str):
        grezzo = {"tipo": grezzo}
    if not isinstance(grezzo, dict):
        problemi.append(f"{campo}: deve essere un oggetto con «tipo»")
        return {"tipo": "nessuna", "durata_secondi": 0.0, "materiale": "", "testo": ""}
    tipo = _norm(grezzo.get("tipo") or "nessuna").lower()
    if tipo not in tipo_ammessi:
        problemi.append(f"{campo}.tipo: «{tipo}» non ammesso (usa: {', '.join(tipo_ammessi)})")
        tipo = "nessuna"
    durata = 0.0
    if tipo != "nessuna":
        durata = _numero(grezzo.get("durata_secondi"), f"{campo}.durata_secondi", problemi, minimo=0.5, default=None)
        materiale = _norm(grezzo.get("materiale") or "")
        if tipo in ("logo", "immagine", "video", "personalizzata") and not materiale:
            avvisi.append(f"{campo}: nessun «materiale» indicato, si userà il logo KORA del Vault.")
    return {
        "tipo": tipo,
        "durata_secondi": round(durata, 3),
        "materiale": _norm(grezzo.get("materiale") or ""),
        "testo": _norm(grezzo.get("testo") or ""),
    }


#: 3.6.22 — dove cercare i materiali, e come riconoscerli.
MATERIALI_DEFAULT: dict[str, Any] = {
    "cartella": "",
    "ricerca_automatica": True,
    "ricerca_ricorsiva": True,
    "associazione_automatica": True,
}
MATERIALI_CHIAVI = tuple(MATERIALI_DEFAULT)


def _booleano(valore: Any, campo: str, problemi: list[str], default: bool = True) -> bool:
    if valore is None or valore == "":
        return default
    if isinstance(valore, bool):
        return valore
    if isinstance(valore, (int, float)) and valore in (0, 1):
        return bool(valore)
    testo = _norm(valore).lower()
    if testo in ("true", "si", "sì", "yes", "1", "on"):
        return True
    if testo in ("false", "no", "0", "off"):
        return False
    problemi.append(f"materiali.{campo}: atteso true/false, trovato «{valore}»")
    return default


def _materiali(grezzo: Any, problemi: list[str], avvisi: list[str]) -> dict[str, Any]:
    """Blocco facoltativo `materiali`: dove sono i file e come cercarli.

    Non tocca il disco: qui si valida la dichiarazione, la ricerca vera la fa
    `kora_studio.materiali_import` al momento dell'importazione.
    """
    if grezzo is None:
        return dict(MATERIALI_DEFAULT)
    if isinstance(grezzo, str):
        grezzo = {"cartella": grezzo}
    if not isinstance(grezzo, dict):
        problemi.append("materiali: deve essere un oggetto (cartella, ricerca_automatica, …)")
        return dict(MATERIALI_DEFAULT)
    cartella = _norm(grezzo.get("cartella") or grezzo.get("cartella_materiali") or "")
    if len(cartella) > 512:
        problemi.append("materiali.cartella: percorso troppo lungo")
        cartella = ""
    if cartella.startswith("file://"):
        avvisi.append("materiali.cartella: percorso con «file://», si usa il percorso semplice.")
        cartella = cartella[len("file://") :]
    sconosciute = sorted(set(grezzo) - set(MATERIALI_CHIAVI))
    if sconosciute:
        avvisi.append(
            "materiali: chiavi ignorate (non fanno parte del protocollo): " + ", ".join(sconosciute)
        )
    return {
        "cartella": cartella,
        "ricerca_automatica": _booleano(grezzo.get("ricerca_automatica"), "ricerca_automatica", problemi),
        "ricerca_ricorsiva": _booleano(grezzo.get("ricerca_ricorsiva"), "ricerca_ricorsiva", problemi),
        "associazione_automatica": _booleano(
            grezzo.get("associazione_automatica"), "associazione_automatica", problemi
        ),
    }


def normalizza(dati: dict[str, Any]) -> dict[str, Any]:
    """Trasforma il file v1/v2 in una descrizione pronta per il regista."""
    problemi: list[str] = []
    avvisi: list[str] = []
    limiti_render: list[str] = []
    #: 3.7.1 — note informative (non sono problemi): cosa il motore fa davvero
    note: list[str] = []

    if not isinstance(dati, dict):
        raise ReelSpecError(["Il file deve essere un oggetto JSON."])

    formato = _norm(dati.get("formato") or FORMATO_V1)
    if formato not in FORMATI_ACCETTATI:
        problemi.append(
            f"formato: atteso «{FORMATO_V2}» (o «{FORMATO_V1}» per i file vecchi), trovato «{formato}»"
        )
    v1 = formato == FORMATO_V1
    if v1:
        avvisi.append("File kora-reel/1: letto e interpretato con le regole del protocollo v2.")

    grezzo_prog = dati.get("progetto") if isinstance(dati.get("progetto"), dict) else dati
    # 3.7.5.1 — i campi di progetto non riconosciuti si dichiarano, non si tacciono
    sinonimi_progetto = {"title": "titolo", "theme": "tema", "voice": "voce",
                         "modalita": "modalita_creativa", "typography": "testi_contrasto"}
    for chiave in grezzo_prog:
        if chiave in CAMPI_PROGETTO_LETTI or chiave in sinonimi_progetto:
            continue
        avvisi.append(
            f"progetto.{chiave}: campo non riconosciuto, ignorato "
            f"(ammessi: {', '.join(CAMPI_PROGETTO_LETTI)})."
        )
    titolo = _norm(grezzo_prog.get("titolo") or grezzo_prog.get("title"))
    if not titolo:
        problemi.append("progetto.titolo: obbligatorio")
    tema = _norm(grezzo_prog.get("tema") or grezzo_prog.get("theme")) or titolo
    preset = _norm(grezzo_prog.get("preset")) or "KORA Cinematic Identity"
    if preset not in PRESET:
        problemi.append(f"progetto.preset: «{preset}» non ammesso (usa: {', '.join(PRESET)})")
    voce = _norm(grezzo_prog.get("voce") or grezzo_prog.get("voice") or "brando").lower()
    if voce not in VOCI:
        problemi.append(f"progetto.voce: «{voce}» non ammesso (usa: {', '.join(VOCI)})")

    # «modalita» nei file v1 era la modalità di produzione (AUTO/GUIDATA):
    # non va confusa con la modalità creativa.
    grezzo_creativa = grezzo_prog.get("modalita_creativa")
    grezzo_modalita = _norm(grezzo_prog.get("modalita") or "").upper()
    if not grezzo_creativa and grezzo_modalita in MODALITA_CREATIVE:
        grezzo_creativa = grezzo_modalita
    modalita_creativa = _norm(grezzo_creativa or "").upper()
    if modalita_creativa and modalita_creativa not in MODALITA_CREATIVE:
        problemi.append(
            f"progetto.modalita_creativa: «{modalita_creativa}» non ammessa "
            f"(usa: {', '.join(MODALITA_CREATIVE)})"
        )
        modalita_creativa = ""
    if not modalita_creativa:
        modalita_creativa = "CUSTOM" if v1 else "NARRATIVE"

    produzione = _norm(
        grezzo_prog.get("produzione")
        or (grezzo_modalita if grezzo_modalita in MODALITA_PRODUZIONE else "GUIDATA")
    ).upper()
    if produzione not in MODALITA_PRODUZIONE:
        problemi.append(f"progetto.produzione: usa AUTO o GUIDATA (trovato «{produzione}»)")
        produzione = "GUIDATA"

    fps = int(_numero(grezzo_prog.get("fps"), "progetto.fps", problemi, default=FPS_DEFAULT) or FPS_DEFAULT)
    if fps not in FPS_AMMESSI:
        problemi.append(f"progetto.fps: {fps} non ammesso (usa: {', '.join(str(f) for f in FPS_AMMESSI)})")
        fps = FPS_DEFAULT
    formato_video = _norm(grezzo_prog.get("formato_video") or FORMATO_VIDEO_DEFAULT)
    if formato_video not in FORMATI_VIDEO:
        problemi.append(f"progetto.formato_video: «{formato_video}» non ammesso (usa: {', '.join(FORMATI_VIDEO)})")
        formato_video = FORMATO_VIDEO_DEFAULT

    # voiceover: se non dichiarato, deciso dalla modalità creativa
    if "voiceover_abilitato" in grezzo_prog:
        voiceover_abilitato = bool(grezzo_prog.get("voiceover_abilitato"))
    else:
        voiceover_abilitato = modalita_creativa in ("NARRATIVE", "CUSTOM")

    intro = _intro_outro(grezzo_prog.get("intro"), TIPI_INTRO, "progetto.intro", problemi, avvisi)
    outro = _intro_outro(grezzo_prog.get("outro"), TIPI_OUTRO, "progetto.outro", problemi, avvisi)

    audio_grezzo = dati.get("audio") if isinstance(dati.get("audio"), dict) else {}
    musica_grezza = dati.get("musica") if isinstance(dati.get("musica"), dict) else audio_grezzo.get("musica") or {}
    musica = {
        "brano": _norm(musica_grezza.get("brano") or ""),
        "volume": musica_grezza.get("volume"),
        "entrata": _norm(musica_grezza.get("entrata") or ""),
        "uscita": _norm(musica_grezza.get("uscita") or ""),
        "ducking": bool(musica_grezza.get("ducking", False)),
        "note": _norm(musica_grezza.get("note") or ""),
    }
    ambienti = audio_grezzo.get("ambienti") if isinstance(audio_grezzo.get("ambienti"), dict) else {}
    firma_vocale = _firma_vocale(
        audio_grezzo.get("firma_vocale") or dati.get("firma_vocale"), problemi, avvisi
    )
    # 3.7.1 — impostazioni di contrasto valide per tutti i testi del Reel
    testi_grezzo = dati.get("testi") if isinstance(dati.get("testi"), dict) else {}
    contrasto_default = _contrasto_testo(
        testi_grezzo.get("contrasto"), "testi.contrasto", problemi, avvisi
    )
    contrasto_default.setdefault("automatico", True)
    contrasto_default.setdefault("rapporto_minimo", 4.5)
    senza_audio = bool(grezzo_prog.get("senza_audio", audio_grezzo.get("senza_audio", False)))

    if fps != FPS_DEFAULT:
        limiti_render.append(
            f"Il progetto chiede {fps} fps: il render attuale lavora a {FPS_DEFAULT} fps. "
            "La richiesta resta registrata nel progetto."
        )
    if formato_video != FORMATO_VIDEO_DEFAULT:
        limiti_render.append(
            f"Il progetto chiede il formato {formato_video}: il render attuale produce 9:16 "
            f"(1080×1920). La richiesta resta registrata nel progetto."
        )
    if intro["tipo"] != "nessuna" or outro["tipo"] != "nessuna":
        note.append(
            "Intro/outro dichiarate: dal 3.7.1 sono montate come scene dedicate "
            f"({intro['tipo']} {intro['durata_secondi']} s in testa, {outro['tipo']} {outro['durata_secondi']} s in coda)."
        )
    if any(s.get("audio_originale") for s in (dati.get("scene") or []) if isinstance(s, dict)):
        note.append(
            "Audio originale delle clip: dal 3.7.1 entra nel mix con trim, volume e dissolvenze; "
            "se la clip non ha traccia audio il QC lo segnala."
        )
    if any(isinstance(s, dict) and s.get("transizione") not in (None, "", "none", "nessuna")
           for s in (dati.get("scene") or [])):
        note.append(
            "Transizioni: quelle dichiarate vengono **registrate** nel progetto e mostrate nel pannello, "
            "ma in questa versione il montaggio non le applica (nessun cross-fade fra le scene: "
            "l'unica dissolvenza è quella finale del Reel)."
        )
    if any((s.get("testi_schermo") or s.get("titolo_schermo")) for s in (dati.get("scene") or []) if isinstance(s, dict)):
        note.append(
            "Testi a schermo: dal 3.7.1 il colore è scelto misurando la luminanza dell'area sotto le lettere "
            "(avorio su fondo scuro, blu KORA su fondo chiaro) con ombra morbida e, se serve, gradiente "
            "locale. Il contrasto misurato finisce nel report QC."
        )

    scene_grezze = dati.get("scene")
    if not isinstance(scene_grezze, list) or not scene_grezze:
        raise ReelSpecError(problemi + ["scene: serve una lista con almeno una scena"])

    scene: list[dict[str, Any]] = []
    mute_senza_testo: list[str] = []
    for indice, grezza in enumerate(scene_grezze):
        percorso = f"scene[{indice}]"
        if not isinstance(grezza, dict):
            problemi.append(f"{percorso}: deve essere un oggetto")
            continue
        try:
            numero = int(grezza.get("numero", indice + 1))
        except (TypeError, ValueError):
            problemi.append(f"{percorso}.numero: serve un intero")
            continue

        # 3.7.5.1 — un blocco scritto a livello di scena (per esempio
        # `tipografia`) veniva ignorato senza dirlo: i valori sparivano e il
        # rapporto di importazione non ne parlava
        for chiave in grezza:
            if chiave in CAMPI_SCENA_LETTI:
                continue
            avvisi.append(
                f"{percorso}.{chiave}: campo di scena non riconosciuto, ignorato"
                + (
                    " (gli stili dei testi vanno scritti dentro `testi_schermo[i]`, "
                    "in forma piatta oppure nel blocco `stile`)."
                    if chiave in ("tipografia", "stile", "style", "typography", "font")
                    else f" (ammessi: {', '.join(CAMPI_SCENA_LETTI)})."
                )
            )

        durata = _numero(grezza.get("durata_secondi", grezza.get("durata")), f"{percorso}.durata_secondi", problemi)
        if durata and not (LIMITI["durata_scena_min_sec"] <= durata <= LIMITI["durata_scena_max_sec"]):
            problemi.append(
                f"{percorso}.durata_secondi: {durata:g} s fuori intervallo "
                f"({LIMITI['durata_scena_min_sec']:g}–{LIMITI['durata_scena_max_sec']:g} s)"
            )

        testo_voce = _norm(grezza.get("voce") or grezza.get("spoken_text") or grezza.get("testo_voce"))
        sottotitolo = _norm(grezza.get("sottotitolo") or grezza.get("subtitle_text") or "")
        titolo_schermo = _norm(grezza.get("titolo_schermo") or "")
        testi = _testi_schermo(grezza.get("testi_schermo"), percorso, durata, problemi, avvisi)
        for voce_testo in testi:
            contrasto_voce = dict(contrasto_default)
            contrasto_voce.update(voce_testo.get("contrasto") or {})
            voce_testo["contrasto"] = contrasto_voce
        if not testi and titolo_schermo:
            # il vecchio campo singolo diventa il primo testo temporizzato
            testi = [
                {
                    "testo": titolo_schermo,
                    "inizio": 0.0,
                    "fine": round(durata, 3),
                    "posizione": "center",
                    "font": "brand_default",
                    "animazione_ingresso": "fade_in",
                    "animazione_uscita": "fade_out",
                }
            ]

        voiceover_scena = (
            bool(grezza.get("voiceover_abilitato")) if "voiceover_abilitato" in grezza else voiceover_abilitato
        )
        if not testo_voce and not testi:
            mute_senza_testo.append(percorso)

        # trim non distruttivo: si conserva il file, si dichiara l'intervallo
        trim_in = grezza.get("trim_in")
        trim_out = grezza.get("trim_out")
        trim_in_val = _numero(trim_in, f"{percorso}.trim_in", problemi, minimo=0, default=0.0) if trim_in not in (None, "") else None
        trim_out_val = _numero(trim_out, f"{percorso}.trim_out", problemi, minimo=0.01, default=None) if trim_out not in (None, "") else None
        if trim_in_val is not None and trim_out_val is not None:
            if trim_out_val <= trim_in_val:
                problemi.append(f"{percorso}: «trim_out» ({trim_out_val:g}) deve venire dopo «trim_in» ({trim_in_val:g})")
            elif durata and trim_out_val - trim_in_val < durata - 0.05:
                avvisi.append(
                    f"{percorso}: l'intervallo scelto dura {trim_out_val - trim_in_val:g} s ma la scena "
                    f"ne chiede {durata:g}: il materiale verrà ripetuto per coprire la durata."
                )
        if durata and testo_voce:
            parole = len([p for p in testo_voce.split() if p])
            ammesse = CONSIGLI["parole_al_secondo_max"] * durata
            if parole > ammesse:
                avvisi.append(
                    f"{percorso}: {parole} parole in {durata:g} s ({parole / durata:.1f}/s), sopra il "
                    f"consiglio di {CONSIGLI['parole_al_secondo_max']}/s. Avviso, non blocco."
                )
        if len(sottotitolo) > CONSIGLI["sottotitolo_caratteri_max"]:
            avvisi.append(
                f"{percorso}.sottotitolo: {len(sottotitolo)} caratteri, oltre i "
                f"{CONSIGLI['sottotitolo_caratteri_max']} consigliati."
            )

        movimento_grezzo = grezza.get("movimento", "static_breathe")
        if _norm(movimento_grezzo).lower() in ("", "nessuno", "none"):
            movimento = "none"
        else:
            movimento = _enum(movimento_grezzo, MOVIMENTI, SINONIMI_MOVIMENTO, f"{percorso}.movimento", problemi)

        inquadratura = _enum(
            grezza.get("inquadratura", "piano_medio"),
            INQUADRATURE,
            SINONIMI_INQUADRATURA,
            f"{percorso}.inquadratura",
            problemi,
        )
        # La chiusura può essere dichiarata in due modi: `"outro": true` oppure
        # l'inquadratura `outro_logo`. Prima contava solo il primo, e un file che
        # chiudeva con il logo veniva trattato come una scena qualsiasi.
        chiusura = bool(grezza.get("outro", False)) or inquadratura == "outro_logo"

        scene.append(
            {
                "numero": numero,
                "durata_secondi": durata,
                "narrative_goal": _norm(grezza.get("obiettivo") or grezza.get("narrative_goal")) or "scena",
                "spoken_text": testo_voce,
                "subtitle_text": sottotitolo,
                "voiceover_abilitato": bool(voiceover_scena),
                "testi_schermo": testi,
                "materiale": _norm(grezza.get("materiale") or grezza.get("asset") or ""),
                "trim_in": trim_in_val,
                "trim_out": trim_out_val,
                "audio_originale": bool(grezza.get("audio_originale", False)),
                "volume_originale": _numero(
                    grezza.get("volume_originale"),
                    f"{percorso}.volume_originale",
                    problemi,
                    minimo=0,
                    default=0.65,
                )
                if grezza.get("audio_originale")
                else 0.0,
                "shot_framing": inquadratura,
                "camera_motion": movimento,
                "transition": _enum(
                    grezza.get("transizione", "cross_dissolve"),
                    TRANSIZIONI,
                    SINONIMI_TRANSIZIONE,
                    f"{percorso}.transizione",
                    problemi,
                ),
                "perche": _norm(grezza.get("perche") or grezza.get("visual_rationale") or ""),
                "sfx": _norm(grezza.get("sfx") or ""),
                "outro": chiusura,
            }
        )

    parlato = [s for s in scene if s["spoken_text"].strip()]
    if scene and not parlato and voiceover_abilitato:
        voiceover_abilitato = False
        avvisi.append(
            "Nessuna scena ha testo di voce: il voiceover è disattivato (non genero una voce non richiesta)."
        )
    elif voiceover_abilitato and mute_senza_testo:
        senza_titolo = [p for p in mute_senza_testo]
        problemi.append(
            "scene senza voce e senza testi a schermo in un Reel con voiceover: "
            + ", ".join(senza_titolo)
            + ". Scrivi la voce, aggiungi un testo a schermo, oppure disattiva il voiceover "
            "(progetto.voiceover_abilitato: false)."
        )

    numeri = [s["numero"] for s in scene]
    if len(set(numeri)) != len(numeri):
        problemi.append("scene: i numeri di scena sono ripetuti")
    if scene and sorted(numeri) != list(range(1, len(scene) + 1)):
        avvisi.append("scene: numerazione non continua da 1, la rinumero io.")
        for posizione, scena in enumerate(sorted(scene, key=lambda s: s["numero"]), start=1):
            scena["numero"] = posizione
        scene = sorted(scene, key=lambda s: s["numero"])

    if len(scene) < LIMITI["scene_min"] or len(scene) > LIMITI["scene_max"]:
        problemi.append(
            f"scene: {len(scene)} scene, KORA ne gestisce da {LIMITI['scene_min']} a {LIMITI['scene_max']}"
        )
    durata_totale = round(sum(s["durata_secondi"] for s in scene), 3)
    if durata_totale + intro["durata_secondi"] + outro["durata_secondi"] > 0 and scene:
        if not (
            LIMITI["durata_reel_min_sec"]
            <= durata_totale
            <= LIMITI["durata_reel_max_sec"]
        ):
            problemi.append(
                f"durata totale: {durata_totale:g} s, fuori intervallo "
                f"({LIMITI['durata_reel_min_sec']:g}–{LIMITI['durata_reel_max_sec']:g} s)"
            )
    if not (4 <= len(scene) <= 9):
        avvisi.append(
            f"{len(scene)} scene: fuori dai {CONSIGLI['scene_consigliate']}. "
            "Scelta dell'Art Director, non un errore."
        )

    materiali = _materiali(dati.get("materiali"), problemi, avvisi)
    if materiali["cartella"] and not materiali["ricerca_automatica"]:
        avvisi.append(
            "materiali: ricerca_automatica è spenta, si userà solo la cartella dichiarata."
        )

    if problemi:
        raise ReelSpecError(problemi)

    return {
        "progetto": {
            "formato": FORMATO_V2,
            "formato_origine": formato,
            "titolo": titolo,
            "tema": tema,
            "preset": preset,
            "voce": voce,
            "modalita_creativa": modalita_creativa,
            "produzione": produzione,
            "fps": fps,
            "formato_video": formato_video,
            "durata_secondi": durata_totale,
            "voiceover_abilitato": bool(voiceover_abilitato),
            "testi_a_schermo": any(s["testi_schermo"] for s in scene),
            "intro": intro,
            "outro": outro,
            "senza_audio": senza_audio,
            "obiettivo": _norm(grezzo_prog.get("obiettivo") or ""),
            "pubblico": _norm(grezzo_prog.get("pubblico") or ""),
            "call_to_action": _norm(grezzo_prog.get("call_to_action") or ""),
            "caption_source": "editorial",
        },
        "scene": scene,
        "musica": musica,
        "ambienti": {k: v for k, v in ambienti.items() if v not in (None, "")},
        "firma_vocale": firma_vocale,
        "testi_contrasto": contrasto_default,
        "materiali": materiali,
        "avvisi": avvisi,
        "note": note,
        "limiti_render": limiti_render,
    }


def costruisci_scene(normalizzato: dict[str, Any], fps: Optional[int] = None) -> list[Any]:
    """Crea le `StoryboardScene` vere con i tempi in frame, contigui."""
    from kora_studio.db.models import StoryboardScene

    fps = int(fps or normalizzato["progetto"].get("fps") or FPS_DEFAULT)
    scene = []
    cursore = 0
    for scena in normalizzato["scene"]:
        frame = max(1, int(round(scena["durata_secondi"] * fps)))
        inizio = cursore
        fine = cursore + frame
        testi = scena.get("testi_schermo") or []
        nuova = StoryboardScene(
                scene_number=scena["numero"],
                start_frame=inizio,
                end_frame=fine,
                duration_frames=frame,
                start_sec=round(inizio / fps, 3),
                end_sec=round(fine / fps, 3),
                duration_sec=round(frame / fps, 3),
                narrative_goal=scena["narrative_goal"],
                spoken_text=scena["spoken_text"],
                voice_id=normalizzato["progetto"]["voce"],
                subtitle_text=scena["subtitle_text"],
                visual_rationale=scena["perche"],
                shot_framing=scena["shot_framing"],
                camera_motion="none" if scena["camera_motion"] == "none" else scena["camera_motion"],
                transition="none" if scena["transition"] == "none" else scena["transition"],
                sfx_category=scena["sfx"] or None,
                music_cue="musica_cinematic" if normalizzato["musica"]["brano"] else None,
                # 3.7.5 — il titolo legacy **non** si riscrive: i testi del JSON
                # diventano elementi con identità stabile (sotto), quindi la stessa
                # frase non può più essere disegnata due volte da due rami diversi.
                title_text=None,
                is_outro=scena["outro"],
                scene_uid=uuid.uuid4().hex,
                asset_mode="outro" if scena["outro"] else "original",
                voiceover_enabled=bool(scena["voiceover_abilitato"]),
                screen_texts=testi,
                trim_in_sec=scena["trim_in"],
                trim_out_sec=scena["trim_out"],
                original_audio=bool(scena["audio_originale"]),
                original_audio_volume=float(scena["volume_originale"] or 0.0),
        )
        if testi:
            from kora_studio.agents import testi as _testi

            _testi.scrivi_elementi(
                nuova,
                _testi.da_import(
                    testi, scene_uid=nuova.scene_uid, durata_scena=float(nuova.duration_sec or 0)
                ),
            )
        scene.append(nuova)
        cursore = fine
    return scene


def limiti() -> dict[str, Any]:
    """Limiti tecnici, consigli editoriali, modalità e vocabolari del protocollo."""
    return {
        "formato": FORMATO_V2,
        "formati_accettati": list(FORMATI_ACCETTATI),
        "fps": FPS_DEFAULT,
        "fps_ammessi": list(FPS_AMMESSI),
        "formato_video_default": FORMATO_VIDEO_DEFAULT,
        "formati_video": list(FORMATI_VIDEO),
        **LIMITI,
        "consigli_non_bloccanti": CONSIGLI,
        "modalita_creative": list(MODALITA_CREATIVE),
        "preset_ammessi": list(PRESET),
        "voci_ammesse": list(VOCI),
        "inquadrature_ammesse": list(INQUADRATURE),
        "movimenti_ammessi": list(MOVIMENTI),
        "transizioni_ammesse": list(TRANSIZIONI),
        # 3.7.5.1 — la verità sullo stato: che cosa il montaggio applica davvero
        "transizioni": {
            "registrate": list(TRANSIZIONI),
            "applicate_dal_montaggio": [],
            "nota": "Le transizioni dichiarate sono registrate e mostrate, ma il montaggio "
                    "di questa versione non applica alcun cross-fade fra le scene: l'unica "
                    "dissolvenza è quella finale del Reel. L'implementazione cinematografica "
                    "è rinviata a una fase separata.",
        },
        "posizioni_testo": list(POSIZIONI_TESTO),
        "animazioni": list(ANIMAZIONI),
        # 3.7.5.1 — il vocabolario dei testi: prima non era pubblicato, e un file
        # scritto fuori indovinava i nomi dei campi (`dimensione_px`, `tipografia`)
        "testi_schermo": {
            "campo": "testi_schermo",
            "max_per_scena": LIMITI["testi_per_scena_max"],
            "campi": list(CAMPI_TESTO_LETTI),
            "stile_annidato": list(CAMPI_STILE_ANNIDATO),
            "sinonimi": dict(SINONIMI_TESTO),
            "precedenza": [
                "modifica manuale (pannello: progetto, scena, testo)",
                "valore esplicito del file importato (campo piatto o blocco `stile`)",
                "preset di progetto",
                "default del ruolo",
            ],
            "conflitti": "se un campo è dichiarato sia piatto sia dentro `stile`, vince il campo piatto "
                         "(è la forma validata dal protocollo) e il conflitto è registrato nell'elemento "
                         "in `origine.conflitti`",
            "contrasto": "il blocco `contrasto` del testo accetta: automatico, colore, rapporto_minimo, "
                         "consenti_riposizionamento, correzioni_automatiche, ombra, contorno, gradiente, sfondo",
        },
        "materiali_blocco": {
            "campo": "materiali",
            "facoltativo": True,
            "chiavi": list(MATERIALI_CHIAVI),
            "default": dict(MATERIALI_DEFAULT),
            "percorsi": "assoluti (~/Desktop/…) o relativi alla cartella del file JSON",
            "ordine_di_ricerca": [
                "materiali.cartella dichiarata nel file",
                "sottocartella «materiali» accanto al file JSON",
                "cartella che contiene il file JSON",
                "cartella principale di lavoro (Impostazioni)",
                "Media Vault, se il nome è univoco",
                "cartella scelta a mano nell'interfaccia",
            ],
            "corrispondenza": [
                "esatto",
                "senza_maiuscole",
                "normalizzato (accenti, spazi, underscore, trattini)",
                "media_vault",
            ],
        },
        "tipi_intro": list(TIPI_INTRO),
        "tipi_outro": list(TIPI_OUTRO),
        "sinonimi_accettati": {
            "inquadratura": SINONIMI_INQUADRATURA,
            "movimento": SINONIMI_MOVIMENTO,
            "transizione": SINONIMI_TRANSIZIONE,
        },
    }
