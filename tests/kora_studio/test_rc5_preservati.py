"""RC5 · ciò che **non** doveva cambiare, verificato perché non cambi.

Tre contratti che una release correttiva può rompere senza accorgersene:

* A-RC4-10 — il «doppio fps» è dichiarato nel codice e nel documento: non si
  rimuove alla cieca qualcosa che non è stato dimostrato difettoso;
* F0 — il manifest di export conserva i suoi campi obbligatori (il blocco
  `eseguibili` è **aggiuntivo**, non un rimpiazzo);
* A — il contratto della firma istituzionale non è stato toccato.
"""

from __future__ import annotations

from pathlib import Path

from kora_studio.core import firma_resolver, manifest_export
import pytest

RADICE = Path(__file__).resolve().parents[2]

# gli installer-behaviour test richiedono il contesto di build (repository o
# pacchetto): sulla copia prodotto l'installer NON e' installato per progetto.
_RADICE_BUILD = RADICE / "aggiorna_kora_3.7.5.3.sh"
if not _RADICE_BUILD.is_file():
    pytest.skip(
        "contesto di build assente: l'installer del pacchetto non e' parte dell'installazione prodotto "
        "(RADICE=%s). Si esegue nel repository o nel pacchetto estratto con i percorsi corretti." % RADICE,
        allow_module_level=True,
    )


def test_la_versione_dichiarata_e_quella_del_collaudo():
    assert (RADICE / "VERSIONE").read_text(encoding="utf-8").strip() == "3.7.5.3"
    installer = (RADICE / "aggiorna_kora_3.7.5.3.sh").read_text(encoding="utf-8")
    assert "3.7.5.3" in installer


def test_il_contratto_a_della_firma_non_e_stato_toccato():
    """L'impronta ufficiale resta quella: se cambia, il livello B non prova più nulla."""
    assert firma_resolver.SHA_ISTITUZIONALE == (
        "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
    )


def test_f0_il_manifest_di_export_conserva_il_contratto():
    obbligatori = set(manifest_export.CAMPI_OBBLIGATORI)
    assert obbligatori == {"protocollo", "export", "revisioni", "impronte", "asset"}, (
        "il blocco eseguibili è aggiuntivo: i campi obbligatori non si riducono"
    )
    assert manifest_export.PROTOCOLLO == "kora-export-manifest/1"


def test_a_rc4_10_il_doppio_fps_resta_dichiarato_e_documentato():
    """Il fps è applicato una volta per clip e una volta al concat, ed è scritto.

    Il doppio passaggio non è stato dimostrato difettoso (A-RC4-10): la release
    correttiva lo lascia com'è e lo dichiara, invece di rimuoverlo «per pulizia».
    """
    sorgente = (RADICE / "kora_studio" / "agents" / "cinematic_editor.py").read_text(encoding="utf-8")
    assert "concat=n={n_clips}:v=1:a=0,fps={fps}[vcat]" in sorgente, "il fps del concat resta"
    assert 'f"fps={fps},scale={width}:{height},format=yuv420p"' in sorgente, "il fps della clip resta"

    # i documenti del repository non viaggiano nel pacchetto distribuito: sulla
    # copia/installazione il controllo non è eseguibile (l'asserzione di codice
    # sopra resta però vincolante ovunque). Sul repository il test gira per intero.
    if not (RADICE / "master_roadmap_v2").is_dir():
        pytest.skip(
            "documenti del repository assenti dal layout distribuito: "
            "la declaratoria A-RC4-10 è nel sorgente (vedi cinematic_editor.py); "
            "il controllo documentale gira solo nel repository"
        )

    documenti = list((RADICE / "master_roadmap_v2").rglob("*.md"))
    dichiarato = [
        documento
        for documento in documenti
        if "A-RC4-10" in documento.read_text(encoding="utf-8", errors="ignore")
        or "doppio fps" in documento.read_text(encoding="utf-8", errors="ignore").lower()
    ]
    assert dichiarato, "il doppio fps deve restare documentato, non solo tollerato"
