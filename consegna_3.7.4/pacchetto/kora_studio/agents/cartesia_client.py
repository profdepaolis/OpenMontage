"""3.7.0 — adapter Cartesia unico per KORA Studio.

Perché esiste: in 3.6.x la chiamata a Cartesia era scritta a mano dentro
`agents/cartesia_tts.py` (una `requests.post`, un `write_bytes`, nessun retry,
nessuna cache, nessun controllo della durata). Il riferimento ReelFactoryAI
dimostra che serve altro: errori tipizzati, retry controllati, scrittura atomica,
verifica della durata, cache SHA-256, diagnostica.

Qui c'è **un solo** client Cartesia: tutto il resto dell'applicazione (voce,
anteprima, diagnostica) passa da qui. Il modulo `agents/cartesia_tts.py` resta
come facciata con i nomi storici, ma non parla più con la rete da solo.

Contratto HTTP (verificato sul riferimento e sulla documentazione Cartesia):
  POST {base}/tts/bytes   corpo JSON, risposta audio/mpeg
  GET  {base}/voices      elenco voci dell'account
Intestazioni: `X-API-Key`, `Cartesia-Version`, `Content-Type`, `Accept`.

Regole di sicurezza:
- la chiave non viene mai scritta nei log, nei manifest o nei nomi dei file;
- nessuna rete all'import;
- gli errori non si traducono mai in un'altra voce o in un altro motore: il
  chiamante riceve `CartesiaError` e decide (il fallback lo decide la catena vocale,
  non questo modulo).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional

_re = re

API_BASE_DEFAULT = "https://api.cartesia.ai"

#: versione dell'API per modello. Cartesia la vuole esplicita nell'intestazione.
VERSIONI_API = {
    "sonic-3.6": "2026-08-14",
    "sonic-3": "2025-04-16",
    "sonic-2": "2024-06-10",
}
VERSIONE_API_DEFAULT = "2024-06-10"
MODELLO_DEFAULT = "sonic-3"

#: voci di riferimento ReelFactoryAI (solo documentazione: nessuna associazione
#: automatica ai profili KORA).
VOCE_RIFERIMENTO_ALESSIO = "c8403b5c-6465-4396-9065-a440d376528a"

#: limiti reali dell'API: la velocità fuori da questo intervallo viene rifiutata
SPEED_MIN, SPEED_MAX = 0.6, 1.5

#: dimensioni minime di un MP3 utilizzabile (sotto è un errore, non una voce corta)
BYTE_MINIMI = 1000


class ErroreCartesia(str, Enum):
    """Natura dell'errore, per decidere se un retry ha senso senza leggere il testo."""

    CONFIG = "config"          # chiave mancante o palesemente sbagliata
    AUTH = "auth"              # 401 / 403
    QUOTA = "quota"            # 402
    VOICE = "voice"            # 404: voce inesistente o non accessibile
    VALIDATION = "validation"  # 400 / 422: payload rifiutato
    RATE_LIMIT = "rate_limit"  # 429
    SERVER = "server"          # 5xx
    NETWORK = "network"        # DNS, connessione, timeout
    AUDIO = "audio"            # risposta non audio o audio illeggibile
    UNKNOWN = "unknown"


class CartesiaError(RuntimeError):
    """Errore Cartesia con messaggio in italiano e metadati leggibili."""

    def __init__(
        self,
        messaggio: str,
        *,
        tipo: ErroreCartesia = ErroreCartesia.UNKNOWN,
        stato: Optional[int] = None,
        dettaglio: str = "",
        riprova: bool = False,
        attendi: Optional[float] = None,
    ) -> None:
        super().__init__(messaggio)
        self.tipo = tipo
        self.stato = stato
        self.dettaglio = dettaglio
        self.riprova = riprova
        self.attendi = attendi

    def come_dict(self) -> dict[str, Any]:
        return {
            "messaggio": str(self),
            "tipo": self.tipo.value,
            "stato": self.stato,
            "dettaglio": self.dettaglio,
            "riprova": self.riprova,
            "attendi": self.attendi,
        }


# --------------------------------------------------------------------------- #
# Impostazioni
# --------------------------------------------------------------------------- #
def _env_float(nome: str, default: float) -> float:
    try:
        return float((os.environ.get(nome) or "").strip() or default)
    except ValueError:
        return default


def _env_int(nome: str, default: int) -> int:
    try:
        return int(float((os.environ.get(nome) or "").strip() or default))
    except ValueError:
        return default


def modello_disponibile_configurato() -> str:
    return (os.environ.get("KORA_CARTESIA_MODEL") or MODELLO_DEFAULT).strip() or MODELLO_DEFAULT


def versione_api_per(model_id: Optional[str] = None) -> str:
    modello = (model_id or modello_disponibile_configurato()).strip()
    return VERSIONI_API.get(modello, VERSIONE_API_DEFAULT)


@dataclass
class CartesiaSettings:
    """Configurazione effettiva dell'adapter (tutti i campi hanno un default sicuro)."""

    api_key: str = ""
    base_url: str = API_BASE_DEFAULT
    model: str = MODELLO_DEFAULT
    language: str = "it"
    timeout: float = 90.0
    connect_timeout: float = 10.0
    max_retries: int = 2
    retry_backoff: float = 0.6
    retry_jitter: float = 0.35
    emotion: str = ""
    speed: float = 1.0
    sample_rate: int = 44100
    bit_rate: int = 128000
    container: str = "mp3"

    @classmethod
    def da_ambiente(cls, api_key: Optional[str] = None) -> "CartesiaSettings":
        chiave = api_key if api_key is not None else os.environ.get("CARTESIA_API_KEY", "")
        return cls(
            api_key=(chiave or "").strip(),
            base_url=(os.environ.get("KORA_CARTESIA_BASE_URL") or API_BASE_DEFAULT).strip().rstrip("/"),
            model=modello_disponibile_configurato(),
            language=(os.environ.get("KORA_CARTESIA_LANGUAGE") or "it").strip() or "it",
            timeout=_env_float("KORA_CARTESIA_TIMEOUT", 90.0),
            connect_timeout=_env_float("KORA_CARTESIA_CONNECT_TIMEOUT", 10.0),
            max_retries=max(0, _env_int("KORA_CARTESIA_RETRIES", 2)),
            emotion=(os.environ.get("KORA_CARTESIA_EMOTION") or "").strip(),
            speed=_env_float("KORA_CARTESIA_SPEED", 1.0),
        )

    def normalizzato(self) -> "CartesiaSettings":
        copia = CartesiaSettings(**{**self.__dict__})
        copia.speed = clamp_speed(copia.speed)
        copia.max_retries = max(0, min(int(copia.max_retries), 5))
        copia.timeout = max(5.0, float(copia.timeout))
        return copia

    @property
    def output_format(self) -> dict[str, Any]:
        return {
            "container": self.container,
            "sample_rate": int(self.sample_rate),
            "bit_rate": int(self.bit_rate),
        }


# --------------------------------------------------------------------------- #
# Funzioni pure (verificabili senza rete)
# --------------------------------------------------------------------------- #
def clamp_speed(valore: Any) -> float:
    """Velocità Cartesia: 0.6–1.5. Accetta anche `"+8%"` e `"-5%"`."""
    if valore in (None, ""):
        return 1.0
    try:
        grezzo = str(valore).strip()
        numero = 1.0 + float(grezzo[:-1]) / 100.0 if grezzo.endswith("%") else float(grezzo)
    except (TypeError, ValueError):
        return 1.0
    if numero != numero or numero in (float("inf"), float("-inf")):  # NaN / infinito
        return 1.0
    return round(min(SPEED_MAX, max(SPEED_MIN, numero)), 4)


def valida_chiave(api_key: Optional[str]) -> str:
    """Controlla la forma della chiave prima di chiamare la rete."""
    chiave = (api_key or "").strip()
    if not chiave:
        raise CartesiaError(
            "Cartesia richiede una API key (inizia con «sk_car_»): aprila su "
            "play.cartesia.ai/keys e incollala in KORA → Provider AI → «Cartesia Voice API».",
            tipo=ErroreCartesia.CONFIG,
        )
    if chiave.startswith("sk_car_"):
        return chiave
    if _sembra_uuid(chiave):
        raise CartesiaError(
            "Nel campo chiave c'è un ID voce (UUID), non una API key: la chiave Cartesia "
            "inizia con «sk_car_». L'ID voce va in KORA → Motori → voce del profilo.",
            tipo=ErroreCartesia.CONFIG,
        )
    raise CartesiaError(
        "La API key Cartesia non sembra valida: deve iniziare con «sk_car_».",
        tipo=ErroreCartesia.CONFIG,
    )


def _sembra_uuid(valore: str) -> bool:
    try:
        uuid.UUID(valore)
        return len(valore) == 36
    except ValueError:
        return False


#: Tag SSML che Cartesia Sonic interpreta davvero.
#: Fonte: documentazione Cartesia, «SSML Tags» (sonic-3 e successivi):
#: `<break time>`, `<speed ratio 0.6–1.5>`, `<volume ratio 0.5–2.0>`,
#: `<emotion value>`, `<spell>`. Nessun altro tag viene inoltrato.
TAG_SSML_AMMESSI = ("break", "speed", "volume", "emotion", "spell")

#: limiti dichiarati dal contratto del modello
RAPPORTO_VELOCITA = (0.6, 1.5)
RAPPORTO_VOLUME = (0.5, 2.0)

#: Cartesia limita le pause a 30 s: oltre, si taglia e lo si dice.
PAUSA_MASSIMA_SEC = 30.0
PAUSA_MINIMA_SEC = 0.05

_RE_TAG_QUALSIVOGLIA = _re.compile(r"<\s*(/?)\s*([A-Za-z][A-Za-z0-9]*)\b([^<>]*?)(/?)\s*>")
_RE_ATTRIBUTO = _re.compile(
    r"""([A-Za-z][A-Za-z0-9_-]*)\s*=\s*"([^"]*)"|([A-Za-z][A-Za-z0-9_-]*)\s*=\s*'([^']*)'"""
)
#: forma canonica dei tag ammessi (già normalizzati): serve a proteggerli
#: durante la pulizia di markdown e caratteri estranei.
_RE_TAG_CANONICO = _re.compile(
    r"</spell>|<spell>|<break\s+time=\"[0-9.]+s\"/>|<speed\s+ratio=\"[0-9.]+\"/>"
    r"|<volume\s+ratio=\"[0-9.]+\"/>|<emotion\s+value=\"[a-z ]+\"/>"
)


def _attributi(grezzo: str) -> dict[str, str]:
    attributi: dict[str, str] = {}
    for trovato in _RE_ATTRIBUTO.finditer(grezzo or ""):
        nome = (trovato.group(1) or trovato.group(3) or "").strip().lower()
        valore = trovato.group(2) if trovato.group(1) else trovato.group(4)
        if nome:
            attributi[nome] = (valore or "").strip()
    return attributi


def _secondi_pausa(valore: str) -> Optional[float]:
    """`"0.6s"`, `"600ms"`, `"0.6"` → secondi. `None` se non è un tempo valido."""
    testo = (valore or "").strip().lower().replace(" ", "")
    if not testo:
        return None
    trovato = _re.fullmatch(r"([0-9]*\.?[0-9]+)(ms|s)?", testo)
    if not trovato:
        return None
    numero = float(trovato.group(1))
    secondi = numero / 1000.0 if (trovato.group(2) or "s") == "ms" else numero
    return round(min(PAUSA_MASSIMA_SEC, max(PAUSA_MINIMA_SEC, secondi)), 3)


def _numero_rapporto(valore: str, limiti: tuple[float, float]) -> Optional[float]:
    try:
        numero = float((valore or "").strip())
    except (TypeError, ValueError):
        return None
    minimo, massimo = limiti
    return round(min(massimo, max(minimo, numero)), 3)


def normalizza_ssml(testo: str) -> tuple[str, list[str]]:
    """Lascia passare solo i tag che Cartesia supporta, con attributi validi.

    Restituisce il testo e l'elenco delle correzioni fatte (da mostrare all'utente,
    mai da nascondere): tag sconosciuti rimossi, valori fuori scala riportati.
    """
    note: list[str] = []
    spell_aperto = False

    def sostituisci(trovato: "_re.Match[str]") -> str:
        nonlocal spell_aperto
        chiusura = trovato.group(1) == "/"
        nome = trovato.group(2).lower()
        if nome not in TAG_SSML_AMMESSI:
            note.append(f"tag <{nome}> non supportato da Cartesia: rimosso")
            return " "
        attributi = _attributi(trovato.group(3))

        if nome == "spell":
            if chiusura:
                if not spell_aperto:
                    note.append("</spell> senza <spell>: rimosso")
                    return ""
                spell_aperto = False
                return "</spell>"
            if spell_aperto:  # <spell> annidato: non ha senso
                note.append("<spell> annidato: rimosso")
                return ""
            spell_aperto = True
            return "<spell>"

        if chiusura:  # </break>, </speed>… non esistono: sono tag auto-chiusi
            note.append(f"chiusura </{nome}> senza senso: rimossa")
            return " "

        if nome == "break":
            grezzo = attributi.get("time", "")
            secondi = _secondi_pausa(grezzo)
            if secondi is None:
                note.append("tag <break> senza un tempo valido: rimosso")
                return " "
            atteso = (grezzo or "").strip().lower().replace(" ", "")
            canonico = f"{secondi:g}s"
            if atteso not in (canonico, f"{int(secondi * 1000)}ms"):
                note.append(f"pausa «{grezzo}» riportata a {canonico}")
            return f'<break time="{canonico}"/>'

        if nome in ("speed", "volume"):
            limiti = RAPPORTO_VELOCITA if nome == "speed" else RAPPORTO_VOLUME
            grezzo = attributi.get("ratio", "")
            valore = _numero_rapporto(grezzo, limiti)
            if valore is None:
                note.append(f"tag <{nome}> senza «ratio» valido: rimosso")
                return " "
            if (grezzo or "").strip() and float(grezzo) != valore:
                note.append(
                    f"{nome} {grezzo} fuori dall'intervallo {limiti[0]}–{limiti[1]}: riportato a {valore:g}"
                )
            return f'<{nome} ratio="{valore:g}"/>'

        # emotion
        valore = attributi.get("value", "").strip().lower()
        valore = _re.sub(r"[^a-z ]", "", valore).strip()
        if not valore:
            note.append("tag <emotion> senza un valore leggibile: rimosso")
            return " "
        return f'<emotion value="{valore}"/>'

    pulito = _RE_TAG_QUALSIVOGLIA.sub(sostituisci, testo or "")
    if spell_aperto:
        pulito += "</spell>"
        note.append("<spell> non chiuso: chiuso in fondo al testo")
    # una sola riga per tipo di correzione
    uniche: list[str] = []
    for voce in note:
        if voce not in uniche:
            uniche.append(voce)
    return pulito, uniche


def _proteggi_tag(testo: str) -> tuple[str, list[str]]:
    """Sostituisce i tag ammessi con segnaposto: la pulizia non deve toccarli."""
    tag: list[str] = []

    def sostituisci(trovato: "_re.Match[str]") -> str:
        tag.append(trovato.group(0))
        return f"\x00K{len(tag) - 1}\x00"

    return _RE_TAG_CANONICO.sub(sostituisci, testo), tag


#: valori di emozione leggibili: lettere e spazi, come negli esempi Cartesia
#: (`<emotion value="angry"/>`). Il controllo è in beta: resta una guida.
_RE_EMOZIONE = _re.compile(r"[^a-z ]+")


def valore_emozione(emozione: str) -> str:
    """Riduce l'emozione scritta in interfaccia a un valore di tag valido."""
    return _re.sub(r"\s+", " ", _RE_EMOZIONE.sub(" ", (emozione or "").lower())).strip()


def prepara_testo(
    testo: str, *, emozione: str = "", velocita: Optional[Any] = None
) -> dict[str, Any]:
    """Come il testo arriverà davvero a Cartesia + cosa è stato corretto.

    Velocità ed emozione viaggiano **nel testo**, con i tag documentati per
    sonic-3 e successivi (`<speed ratio="0.6–1.5"/>`, `<emotion value="…"/>`).
    Non si usa `generation_config`: la scala di quel campo cambia con la
    versione dell'API (nella 2025-04-16 è -1…+1 con 0 = normale) e il campo
    `emotion` non esiste. Un tag nel testo ha un solo significato possibile.

    `pulisci_testo` resta il nome storico e restituisce solo la stringa; questa
    funzione è quella che l'interfaccia usa per mostrare il testo inviato.
    """
    originale = testo or ""
    normalizzato, note = normalizza_ssml(originale)
    protetto, tag = _proteggi_tag(normalizzato)

    protetto = _re.sub(r"```.*?```", " ", protetto, flags=_re.S)
    protetto = _re.sub(r"[#*_>`~]+", " ", protetto)
    protetto = _re.sub(r"https?://\S+", " ", protetto)
    protetto = _re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", protetto)
    # parentesi angolari rimaste: non sono tag supportati, non vanno lette
    if _re.search(r"[<>]", protetto):
        note.append("parentesi angolari non riconosciute: rimosse")
        protetto = _re.sub(r"[<>]", " ", protetto)

    for indice, valore in enumerate(tag):
        protetto = protetto.replace(f"\x00K{indice}\x00", valore)
    finale = _re.sub(r"\s+", " ", protetto).strip()

    # Controlli espressivi: si aggiungono in testa, dopo la pulizia, così la
    # pulizia non li può toccare. Non si duplicano se sono già nel testo.
    prefisso: list[str] = []
    if velocita is not None:
        rapporto = clamp_speed(velocita)
        if abs(rapporto - 1.0) > 0.005:
            if _re.search(r"<speed\b", finale, _re.I):
                note.append("velocità già indicata nel testo con un tag: quella dell'interfaccia non viene aggiunta")
            else:
                prefisso.append(f'<speed ratio="{rapporto:g}"/>')
    emozione_pulita = valore_emozione(emozione)
    if emozione_pulita:
        if _re.search(r"<emotion\b", finale, _re.I):
            note.append("emozione già indicata nel testo con un tag: quella dell'interfaccia non viene aggiunta")
        else:
            prefisso.append(f'<emotion value="{emozione_pulita}"/>')
            note.append(
                f'emozione «{emozione_pulita}» espressa con il tag <emotion> (Cartesia: controllo in beta)'
            )
    if prefisso:
        finale = " ".join(prefisso) + " " + finale
    # spazi attorno ai tag di controllo: Cartesia non li richiede. Davanti a
    # <spell> invece lo spazio resta: è parte della frase («spelled <spell>Bob</spell>»).
    # (solo se il tag segue una parola: tra due tag lo spazio resta, così restano
    # leggibili e non si incollano l'uno all'altro)
    finale = _re.sub(r"(?<![>/])\s+(<(?:break|speed|volume|emotion)\b)", r"\1", finale)
    finale = _re.sub(r"(/>|</spell>)\s+", r"\1 ", finale).strip()
    return {
        "testo": finale,
        "originale": originale,
        "note": note,
        "tag": tag,
        "modificato": finale != originale.strip(),
    }


def pulisci_testo(testo: str) -> str:
    """Toglie markdown, URL ed emoji, **conservando** i tag SSML supportati."""
    return str(prepara_testo(testo)["testo"])


def chiave_cache(
    *,
    testo: str,
    voice_id: str,
    model: str,
    language: str,
    speed: float,
    emotion: str,
    version: str,
    container: str,
    sample_rate: int,
    bit_rate: int,
) -> str:
    """SHA-256 del contratto completo: cambia un parametro e la cache non vale più."""
    materiale = json.dumps(
        {
            "t": testo,
            "v": voice_id,
            "m": model,
            "l": language,
            "s": round(float(speed), 4),
            "e": emotion,
            "ver": version,
            "c": container,
            "sr": int(sample_rate),
            "br": int(bit_rate),
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(materiale.encode("utf-8")).hexdigest()


def durata_audio(percorso: Path) -> float:
    """Durata reale misurata sul file (ffprobe; ripiego su ffmpeg -i)."""
    from kora_studio.media_tools import probe_media

    try:
        dato = probe_media(Path(percorso))
    except Exception:
        return 0.0
    formati = dato.get("format") or {}
    try:
        durata = float(formati.get("duration") or 0.0)
    except (TypeError, ValueError):
        durata = 0.0
    if durata > 0:
        return round(durata, 3)
    for stream in dato.get("streams") or []:
        if stream.get("codec_type") != "audio":
            continue
        try:
            return round(float(stream.get("duration") or 0.0), 3)
        except (TypeError, ValueError):
            continue
    return 0.0


def scrivi_atomico(destinazione: Path, dati: bytes) -> None:
    """Scrittura atomica: un render interrotto non lascia un MP3 a metà."""
    destinazione = Path(destinazione)
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    temporaneo = destinazione.with_name(f".{destinazione.name}.{os.getpid()}.part")
    try:
        temporaneo.write_bytes(dati)
        os.replace(temporaneo, destinazione)
    finally:
        if temporaneo.exists():
            temporaneo.unlink(missing_ok=True)


# --------------------------------------------------------------------------- #
# Risultato
# --------------------------------------------------------------------------- #
@dataclass
class RisultatoSintesi:
    percorso: Path
    durata: float
    voce: str
    modello: str
    da_cache: bool = False
    stato: int = 200
    richiesta_id: str = ""
    parole: list[dict[str, Any]] = field(default_factory=list)

    def come_dict(self) -> dict[str, Any]:
        return {
            "percorso": str(self.percorso),
            "durata": self.durata,
            "voce": self.voce,
            "modello": self.modello,
            "da_cache": self.da_cache,
            "stato": self.stato,
            "richiesta_id": self.richiesta_id,
            "parole": self.parole,
        }


class CartesiaClient:
    """Unico client Cartesia di KORA Studio."""

    def __init__(
        self,
        settings: Optional[CartesiaSettings] = None,
        *,
        session: Any = None,
        dormi: Callable[[float], None] = time.sleep,
        casuale: Callable[[], float] = lambda: 0.5,
        cache_dir: Optional[Path] = None,
    ) -> None:
        self.settings = (settings or CartesiaSettings.da_ambiente()).normalizzato()
        self._session = session
        self._dormi = dormi
        self._casuale = casuale
        self._cache_dir = cache_dir

    # ----------------------------------------------------------- infrastruttura
    def _sessione(self) -> Any:
        if self._session is None:
            import requests

            self._session = requests.Session()
        return self._session

    @property
    def cache_dir(self) -> Path:
        if self._cache_dir is not None:
            return self._cache_dir
        return Path(os.environ.get("KORA_CARTESIA_CACHE_DIR", "")) if os.environ.get(
            "KORA_CARTESIA_CACHE_DIR"
        ) else _cache_predefinita()

    def intestazioni(self) -> dict[str, str]:
        chiave = valida_chiave(self.settings.api_key)
        # Cartesia documenta `Authorization: Bearer`; `X-API-Key` resta
        # accettata ed è quella usata dalle integrazioni storiche. Se ne
        # mandano entrambe: una in più non fa danno, una mancante sì.
        return {
            "Authorization": f"Bearer {chiave}",
            "X-API-Key": chiave,
            "Cartesia-Version": versione_api_per(self.settings.model),
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }

    def _attesa_retry(self, tentative: int, attendi: Optional[float]) -> float:
        if attendi is not None:
            return max(0.0, min(float(attendi), 60.0))
        base = max(0.0, float(self.settings.retry_backoff))
        return base * (2 ** tentative) + max(0.0, float(self.settings.retry_jitter)) * self._casuale()

    @staticmethod
    def _dettaglio(risposta: Any) -> str:
        try:
            corpo = (risposta.text or "").strip()
        except Exception:
            return ""
        if not corpo:
            return ""
        try:
            dati = json.loads(corpo)
        except (ValueError, TypeError):
            return corpo[:300]
        if isinstance(dati, dict):
            for chiave in ("error", "message", "detail", "title"):
                if dati.get(chiave):
                    return str(dati[chiave])[:300]
        return corpo[:300]

    def _errore_http(self, stato: int, risposta: Any = None) -> CartesiaError:
        dettaglio = self._dettaglio(risposta) if risposta is not None else ""
        coda = f" Dettaglio: {dettaglio}" if dettaglio else ""
        attendi = None
        if risposta is not None:
            try:
                grezzo = (risposta.headers.get("retry-after") or "").strip()
                attendi = max(0.0, min(float(grezzo), 60.0)) if grezzo else None
            except Exception:
                attendi = None
        if stato in (401, 403):
            return CartesiaError(
                "Cartesia: API key non valida o senza permessi (401/403)." + coda,
                tipo=ErroreCartesia.AUTH, stato=stato, dettaglio=dettaglio,
            )
        if stato == 402:
            return CartesiaError(
                "Cartesia: credito esaurito o piano insufficiente (402)." + coda,
                tipo=ErroreCartesia.QUOTA, stato=stato, dettaglio=dettaglio,
            )
        if stato == 404:
            return CartesiaError(
                "Cartesia: voce o endpoint non trovato (404). Controlla l'ID voce del profilo "
                "in KORA → Motori." + coda,
                tipo=ErroreCartesia.VOICE, stato=stato, dettaglio=dettaglio,
            )
        if stato == 429:
            return CartesiaError(
                "Cartesia: troppe richieste (429)." + coda,
                tipo=ErroreCartesia.RATE_LIMIT, stato=stato, dettaglio=dettaglio,
                riprova=True, attendi=attendi,
            )
        if stato in (400, 422):
            return CartesiaError(
                f"Cartesia ha rifiutato la richiesta (HTTP {stato})." + coda,
                tipo=ErroreCartesia.VALIDATION, stato=stato, dettaglio=dettaglio,
            )
        if stato >= 500:
            return CartesiaError(
                f"Cartesia ha risposto HTTP {stato} (errore temporaneo)." + coda,
                tipo=ErroreCartesia.SERVER, stato=stato, dettaglio=dettaglio,
                riprova=True, attendi=attendi,
            )
        return CartesiaError(
            f"Cartesia ha risposto HTTP {stato}." + coda,
            tipo=ErroreCartesia.UNKNOWN, stato=stato, dettaglio=dettaglio,
        )

    def _richiesta(self, metodo: str, url: str, **kwargs: Any) -> Any:
        tentativi = int(self.settings.max_retries) + 1
        ultimo: Optional[CartesiaError] = None
        for tentativo in range(tentativi):
            try:
                risposta = self._sessione().request(
                    metodo, url, headers=self.intestazioni(), timeout=self.settings.timeout, **kwargs
                )
            except Exception as exc:  # rete, DNS, timeout
                ultimo = CartesiaError(
                    f"Cartesia non raggiungibile: {exc}", tipo=ErroreCartesia.NETWORK, riprova=True
                )
                if tentativo + 1 < tentativi:
                    self._dormi(self._attesa_retry(tentativo, None))
                    continue
                raise ultimo from exc
            stato = int(getattr(risposta, "status_code", 0) or 0)
            if stato < 400:
                return risposta
            errore = self._errore_http(stato, risposta)
            ultimo = errore
            if errore.riprova and tentativo + 1 < tentativi:
                self._dormi(self._attesa_retry(tentativo, errore.attendi))
                continue
            raise errore
        raise ultimo or CartesiaError("Cartesia: richiesta fallita.")

    # ------------------------------------------------------------------ voci
    def voci(self, *, limite: int = 100) -> list[dict[str, Any]]:
        risposta = self._richiesta(
            "GET",
            f"{self.settings.base_url}/voices",
            params={"limit": max(1, min(int(limite), 100))},
        )
        try:
            corpo = risposta.json()
        except Exception as exc:
            raise CartesiaError(
                "Cartesia ha restituito un elenco voci non leggibile.", tipo=ErroreCartesia.AUDIO
            ) from exc
        elenco = corpo.get("data") if isinstance(corpo, dict) else corpo
        if not isinstance(elenco, list):
            raise CartesiaError(
                "Formato elenco voci inatteso: manca la lista delle voci.",
                tipo=ErroreCartesia.AUDIO,
            )
        voci: list[dict[str, Any]] = []
        for voce in elenco:
            if not isinstance(voce, dict):
                continue
            identificativo = str(voce.get("id") or "").strip()
            if not identificativo:
                continue
            voci.append(
                {
                    "id": identificativo,
                    "nome": str(voce.get("name") or "").strip(),
                    "genere": str(voce.get("gender") or "").strip().lower(),
                    "lingua": str(voce.get("language") or "").strip(),
                    "descrizione": str(voce.get("description") or "").strip()[:160],
                    "pubblica": voce.get("is_public"),
                    "anteprima": str(voce.get("preview_file_url") or voce.get("preview_url") or ""),
                }
            )
        return voci

    def voce_esiste(self, voice_id: str) -> bool:
        """L'ID è davvero nella Voice Library dell'account? (404 = non lo è)."""
        atteso = (voice_id or "").strip()
        if not atteso:
            return False
        return any(v["id"] == atteso for v in self.voci())

    def stato(self, *, leggi_voci: bool = True) -> dict[str, Any]:
        """Diagnostica che non solleva: pronta per `GET /api/tts/cartesia`."""
        dati: dict[str, Any] = {
            "ok": True,
            "configurata": bool(self.settings.api_key),
            "raggiungibile": False,
            "modello": self.settings.model,
            "versione_api": versione_api_per(self.settings.model),
            "lingua": self.settings.language,
            "voci": [],
            "errore": "",
            "suggerimento": "",
            "cache": str(self.cache_dir),
        }
        try:
            valida_chiave(self.settings.api_key)
        except CartesiaError as exc:
            dati["suggerimento"] = str(exc)
            dati["errore"] = exc.tipo.value
            return dati
        if not leggi_voci:
            return dati
        try:
            dati["voci"] = self.voci()
            dati["raggiungibile"] = True
        except CartesiaError as exc:
            dati["errore"] = str(exc)
            dati["suggerimento"] = (
                "Verifica che la chiave sia attiva, che l'account abbia credito e che la voce "
                "sia accessibile."
            )
        return dati

    # ------------------------------------------------------------------ cache
    def _percorso_cache(self, chiave: str) -> Path:
        return self.cache_dir / chiave[:2] / f"{chiave}.mp3"

    def _leggi_cache(self, chiave: str) -> Optional[tuple[Path, float]]:
        percorso = self._percorso_cache(chiave)
        if not percorso.is_file() or percorso.stat().st_size < BYTE_MINIMI:
            return None
        durata = 0.0
        meta = percorso.with_suffix(".json")
        if meta.is_file():
            try:
                durata = float(json.loads(meta.read_text("utf-8")).get("durata") or 0.0)
            except Exception:
                durata = 0.0
        if durata <= 0:
            durata = durata_audio(percorso)
        return (percorso, durata) if durata > 0 else None

    def _scrivi_cache(self, chiave: str, origine: Path, meta: dict[str, Any]) -> None:
        destinazione = self._percorso_cache(chiave)
        try:
            destinazione.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origine, destinazione)
            destinazione.with_suffix(".json").write_text(
                json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass  # la cache non deve mai far fallire una sintesi riuscita

    def svuota_cache(self, *, giorni: Optional[int] = None) -> int:
        """Prune della cache: senza `giorni` svuota tutto. Ritorna i file tolti."""
        import time as _time

        if not self.cache_dir.exists():
            return 0
        limite = _time.time() - giorni * 86400 if giorni else None
        rimossi = 0
        for percorso in self.cache_dir.rglob("*"):
            if not percorso.is_file():
                continue
            if limite is None or percorso.stat().st_mtime < limite:
                percorso.unlink(missing_ok=True)
                rimossi += 1
        return rimossi

    # -------------------------------------------------------------- sintesi
    def payload(
        self,
        testo: str,
        *,
        voice_id: str,
        speed: Optional[float] = None,
        emotion: Optional[str] = None,
    ) -> dict[str, Any]:
        trascrizione = prepara_testo(
            testo,
            emozione=(self.settings.emotion if emotion is None else str(emotion)),
            velocita=(self.settings.speed if speed is None else speed),
        )["testo"]
        if not trascrizione:
            raise CartesiaError(
                "Testo del voiceover vuoto dopo la pulizia.", tipo=ErroreCartesia.VALIDATION
            )
        if not (voice_id or "").strip():
            raise CartesiaError(
                "Nessun ID voce Cartesia impostato per questo profilo: aprilo in KORA → Motori.",
                tipo=ErroreCartesia.CONFIG,
            )
        return {
            "model_id": self.settings.model,
            "transcript": trascrizione,
            "voice": {"mode": "id", "id": (voice_id or "").strip()},
            "language": self.settings.language,
            "output_format": self.settings.output_format,
        }

    def sintetizza(
        self,
        testo: str,
        destinazione: Path,
        *,
        voice_id: str,
        speed: Optional[float] = None,
        emotion: Optional[str] = None,
        usa_cache: bool = True,
    ) -> RisultatoSintesi:
        """Genera l'MP3, verifica la durata e restituisce il risultato misurato."""
        destinazione = Path(destinazione)
        payload = self.payload(testo, voice_id=voice_id, speed=speed, emotion=emotion)
        speed_finale = clamp_speed(self.settings.speed if speed is None else speed)
        emozione = valore_emozione(self.settings.emotion if emotion is None else str(emotion))
        chiave = chiave_cache(
            testo=payload["transcript"],
            voice_id=payload["voice"]["id"],
            model=self.settings.model,
            language=self.settings.language,
            speed=speed_finale,
            emotion=emozione,
            version=versione_api_per(self.settings.model),
            container=self.settings.container,
            sample_rate=self.settings.sample_rate,
            bit_rate=self.settings.bit_rate,
        )

        if usa_cache:
            trovata = self._leggi_cache(chiave)
            if trovata is not None:
                percorso_cache, durata = trovata
                destinazione.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(percorso_cache, destinazione)
                return RisultatoSintesi(
                    percorso=destinazione,
                    durata=durata,
                    voce=payload["voice"]["id"],
                    modello=self.settings.model,
                    da_cache=True,
                )

        risposta = self._richiesta(
            "POST", f"{self.settings.base_url}/tts/bytes", json=payload
        )
        contenuto = getattr(risposta, "content", b"") or b""
        tipo = str(getattr(risposta, "headers", {}).get("content-type") or "").lower()
        if "json" in tipo or "text" in tipo:
            raise CartesiaError(
                f"Cartesia ha restituito una risposta non audio: {contenuto[:200]!r}",
                tipo=ErroreCartesia.AUDIO,
            )
        if len(contenuto) < BYTE_MINIMI:
            raise CartesiaError(
                f"Cartesia ha restituito {len(contenuto)} byte: non è audio utilizzabile.",
                tipo=ErroreCartesia.AUDIO,
            )
        scrivi_atomico(destinazione, contenuto)
        durata = durata_audio(destinazione)
        if durata <= 0:
            # un file che non si riesce a misurare non deve restare sul disco:
            # il montaggio potrebbe usarlo e produrre un Reel muto.
            destinazione.unlink(missing_ok=True)
            raise CartesiaError(
                "L'audio Cartesia scritto non è leggibile (durata 0): file scartato.",
                tipo=ErroreCartesia.AUDIO,
            )
        meta = {
            "durata": durata,
            "voce": payload["voice"]["id"],
            "modello": self.settings.model,
            "lingua": self.settings.language,
            "velocita": speed_finale,
            "emozione": emozione,
            "caratteri": len(payload["transcript"]),
            "versione_api": versione_api_per(self.settings.model),
        }
        if usa_cache:
            self._scrivi_cache(chiave, destinazione, meta)
        intestazioni = getattr(risposta, "headers", {}) or {}
        richiesta_id = str(intestazioni.get("cartesia-request-id") or intestazioni.get("x-request-id") or "")
        return RisultatoSintesi(
            percorso=destinazione,
            durata=durata,
            voce=payload["voice"]["id"],
            modello=self.settings.model,
            stato=int(getattr(risposta, "status_code", 200) or 200),
            richiesta_id="".join(c for c in richiesta_id if c.isprintable())[:120],
        )

    def anteprima(
        self,
        *,
        voice_id: str,
        testo: str = "KORA Beach Club. Il vento, il mare, il tempo che rallenta.",
        destinazione: Optional[Path] = None,
        speed: Optional[float] = None,
        emotion: Optional[str] = None,
    ) -> RisultatoSintesi:
        """Breve campione per scegliere la voce: usa la cache come qualsiasi sintesi."""
        percorso = Path(destinazione) if destinazione else (
            self.cache_dir / "anteprime" / f"{voice_id or 'voce'}.mp3"
        )
        return self.sintetizza(
            testo, percorso, voice_id=voice_id, speed=speed, emotion=emotion, usa_cache=True
        )


def _cache_predefinita() -> Path:
    try:
        from kora_studio.config import CACHE_DIR

        return Path(CACHE_DIR) / "cartesia"
    except Exception:  # pragma: no cover - ambiente senza configurazione
        return Path.home() / ".kora" / "cache" / "cartesia"
