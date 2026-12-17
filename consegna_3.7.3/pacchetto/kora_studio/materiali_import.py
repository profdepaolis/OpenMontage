"""3.6.22 — riconoscimento automatico dei materiali di un Reel.

Perché esiste: un file `kora-reel/2` scritto fuori dichiara i materiali per **nome**
(`master_01_vela.mp4`, `VELA 6.jpeg`). Finora l'importazione cercava quei nomi solo
nella cartella indicata a mano, con confronto esatto: un accento, uno spazio o una
sottocartella e il materiale risultava mancante.

Qui c'è una sola responsabilità: dato un elenco di nomi e un elenco ordinato di
cartelle, dire **quale percorso** corrisponde a ogni nome, con quale grado di
certezza, e cosa non è stato trovato. Nessuna associazione arbitraria: se due file
sono ugualmente plausibili, il nome resta «ambiguo» e lo si dice.

Ordine di ricerca (deciso dal chiamante, non qui): percorso dichiarato nel file,
sottocartella `materiali` accanto al JSON, cartella del JSON, cartella di lavoro
delle impostazioni, Media Vault, cartella scelta a mano.
"""

from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

from kora_studio.vault.media_vault import ALL_SUPPORTED_EXTS

#: oltre questa profondità non si scende: un Reel non vive a 10 livelli di distanza
PROFONDITA_MAX = 6
#: tetti di sicurezza: una cartella con 200 000 file non deve bloccare l'import
FILE_MAX = 20000
#: cartelle che non contengono materiali utente
CARTELLE_IGNORATE = {
    "node_modules",
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    "kora_data",
    "Library",
    ".Trash",
    ".Spotlight-V100",
    ".fseventsd",
}

STATI = ("trovato", "ambiguo", "mancante")


def slug(nome: str) -> str:
    """Chiave di confronto tollerante: accenti, maiuscole, spazi e underscore.

    `VELA 6.jpeg`, `vela_6.jpeg` e `Véla 6.jpeg` danno la stessa chiave. Serve solo
    come **terzo** tentativo: prima si prova il nome esatto, poi senza maiuscole.
    """
    s = unicodedata.normalize("NFKD", nome)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.casefold()
    s = re.sub(r"[\s_\-]+", "", s)
    return s


def espandi_percorso(testo: str, base: Optional[Path] = None) -> Path:
    """`~` e percorsi relativi risolti come li intende l'utente.

    `~` vale la home reale dell'utente (su macOS `/Users/<nome>`); un percorso
    relativo vale rispetto alla cartella del file JSON, se nota, altrimenti alla
    cartella di lavoro dell'app. Non si indovina altro.
    """
    grezzo = str(testo or "").strip()
    if not grezzo:
        raise ValueError("percorso vuoto")
    percorso = Path(os.path.expandvars(os.path.expanduser(grezzo)))
    if not percorso.is_absolute():
        percorso = (base or Path.cwd()) / percorso
    return percorso.resolve()


def cartella_esistente(percorso: Path) -> bool:
    try:
        return percorso.is_dir()
    except OSError:
        return False


def _iter_file(cartella: Path, ricorsiva: bool) -> Iterable[Path]:
    """File leggibili sotto `cartella`, senza seguire collegamenti e senza uscire."""
    visti = 0
    if ricorsiva:
        radice = str(cartella.resolve())
        for corrente, sottocartelle, file in os.walk(radice):
            sottocartelle[:] = [
                d
                for d in sorted(sottocartelle)
                if not d.startswith(".") and d not in CARTELLE_IGNORATE
            ]
            profondita = len(Path(corrente).relative_to(radice).parts)
            if profondita >= PROFONDITA_MAX:
                sottocartelle[:] = []
            for nome in sorted(file):
                if nome.startswith("."):
                    continue
                percorso = Path(corrente) / nome
                if not percorso.is_file():
                    continue
                visti += 1
                if visti > FILE_MAX:
                    return
                yield percorso
    else:
        try:
            voci = sorted(cartella.iterdir(), key=lambda p: p.name)
        except OSError:
            return
        for percorso in voci:
            if percorso.name.startswith(".") or not percorso.is_file():
                continue
            visti += 1
            if visti > FILE_MAX:
                return
            yield percorso


@dataclass
class Materiale:
    """Un nome richiesto dal file e ciò che il disco ne dice."""

    nome: str
    scene: list[int] = field(default_factory=list)
    stato: str = "mancante"
    percorso: Optional[Path] = None
    corrispondenza: str = ""
    origine: str = ""
    candidati: list[str] = field(default_factory=list)
    asset_id: str = ""
    percorso_vault: str = ""

    @property
    def tipo(self) -> str:
        estensione = (self.percorso.suffix if self.percorso else Path(self.nome).suffix).lower()
        if estensione in {".mp4", ".mov", ".m4v"}:
            return "video"
        if estensione in {".wav", ".mp3", ".aac"}:
            return "audio"
        if estensione == ".svg":
            return "grafico"
        return "foto"

    def come_dict(self) -> dict[str, Any]:
        return {
            "nome": self.nome,
            "stato": self.stato,
            "tipo": self.tipo,
            "percorso": str(self.percorso) if self.percorso else "",
            "corrispondenza": self.corrispondenza,
            "origine": self.origine,
            "scene": list(self.scene),
            "candidati": list(self.candidati),
            "asset_id": self.asset_id,
        }


def _indice_cartella(cartella: Path, ricorsiva: bool) -> dict[tuple[str, str], list[Path]]:
    indice: dict[tuple[str, str], list[Path]] = {}
    for percorso in _iter_file(cartella, ricorsiva):
        indice.setdefault(("n", percorso.name.casefold()), []).append(percorso)
        indice.setdefault(("s", slug(percorso.name)), []).append(percorso)
    return indice


def risolvi_materiali(
    richiesti: Iterable[tuple[str, list[int]]],
    cartelle: Iterable[Path],
    *,
    ricorsiva: bool = True,
    vault_assets: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Abbina i nomi richiesti alle cartelle, nell'ordine dato.

    `richiesti` è una sequenza di `(nome_file, numeri_di_scena)`.
    `vault_assets` sono gli asset già nel Media Vault: si usano solo se il nome è
    univoco, e solo dopo che le cartelle non hanno dato risposta.
    """
    cartelle = [c for c in cartelle if cartella_esistente(c)]
    # si indicizza tutto prima di cercare: i duplicati si vedono solo guardando
    # tutte le cartelle, non solo quella che ha risposto per prima
    indici: dict[Path, dict[tuple[str, str], list[Path]]] = {
        cartella: _indice_cartella(cartella, ricorsiva) for cartella in cartelle
    }
    materiali: list[Materiale] = []
    duplicati: list[dict[str, Any]] = []

    for nome, scene in richiesti:
        voce = Materiale(nome=nome, scene=list(scene))
        chiave_nome = nome.casefold()
        chiave_slug = slug(nome)
        # «duplicato» = lo stesso nome di file in più posti. Le varianti
        # (VELA 6 vs VELA_6) non sono copie: contano solo per l'ambiguità.
        tutte_le_copie = [
            p
            for indice in indici.values()
            for p in indice.get(("n", chiave_nome), [])
        ]

        for cartella in cartelle:
            indice = indici[cartella]

            # 1 · nome esatto, anche come sottopercorso relativo alla cartella
            diretto = cartella / nome
            try:
                if diretto.is_file():
                    voce.stato = "trovato"
                    voce.percorso = diretto
                    voce.corrispondenza = "esatto"
                    voce.origine = str(cartella)
                    break
            except OSError:
                pass

            # 2 · stesso nome a meno di maiuscole/minuscole
            # 3 · stesso nome a meno di accenti, spazi, underscore, trattini
            for chiave, tipo in ((("n", chiave_nome), "senza_maiuscole"), (("s", chiave_slug), "normalizzato")):
                candidati = indice.get(chiave, [])
                if not candidati:
                    continue
                if len(candidati) > 1:
                    voce.stato = "ambiguo"
                    voce.corrispondenza = tipo
                    voce.origine = str(cartella)
                    voce.candidati = [str(p) for p in candidati]
                    break
                voce.stato = "trovato"
                voce.percorso = candidati[0]
                voce.corrispondenza = tipo
                voce.origine = str(cartella)
                break
            if voce.stato in ("trovato", "ambiguo"):
                break

        # 4 · Media Vault: solo se il nome è univoco fra gli asset già presenti
        if voce.stato == "mancante" and vault_assets:
            omonimi = [
                a
                for a in vault_assets
                if slug(Path(str(a.get("original_path") or a.get("filename") or "")).name) == chiave_slug
                or slug(str(a.get("filename") or "")) == chiave_slug
            ]
            if len(omonimi) == 1:
                voce.stato = "trovato"
                voce.corrispondenza = "media_vault"
                voce.origine = "media_vault"
                voce.asset_id = str(omonimi[0].get("id") or "")
                voce.percorso_vault = str(omonimi[0].get("working_path") or omonimi[0].get("original_path") or "")
            elif len(omonimi) > 1:
                voce.stato = "ambiguo"
                voce.corrispondenza = "media_vault"
                voce.origine = "media_vault"
                voce.candidati = [str(a.get("id")) for a in omonimi]

        copie = sorted({str(p) for p in tutte_le_copie})
        if len(copie) > 1:
            duplicati.append({"nome": nome, "percorsi": copie})
        materiali.append(voce)

    return {
        "materiali": materiali,
        "duplicati": duplicati,
        "cartelle_consultate": [str(c) for c in cartelle],
    }


def report(
    *,
    materiali: list[Materiale],
    scene_totali: int,
    durata_secondi: float,
    cartelle: list[Path],
    cartella_usata: Optional[Path],
    duplicati: Optional[list[dict[str, Any]]] = None,
    avvisi: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Il riepilogo da mostrare **prima** di importare (e da allegare dopo)."""
    mancanti = [m for m in materiali if m.stato == "mancante"]
    ambigui = [m for m in materiali if m.stato == "ambiguo"]
    trovati = [m for m in materiali if m.stato == "trovato"]
    scene_associabili = len(
        {n for m in trovati for n in m.scene}
    )
    return {
        "richiesti": len(materiali),
        "individuati": len(trovati),
        "mancanti": [m.nome for m in mancanti],
        "ambigui": [{"nome": m.nome, "candidati": m.candidati} for m in ambigui],
        "duplicati": duplicati or [],
        "cartella_usata": str(cartella_usata) if cartella_usata else "",
        "cartelle_consultate": [str(c) for c in cartelle],
        "scene_totali": scene_totali,
        "scene_associabili": scene_associabili,
        "durata_secondi": durata_secondi,
        "avvisi": avvisi or [],
        "materiali": [m.come_dict() for m in materiali],
    }


def estensione_ammessa(nome: str) -> bool:
    return Path(nome).suffix.lower() in ALL_SUPPORTED_EXTS
