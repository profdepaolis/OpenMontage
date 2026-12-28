"""Modulo A · V22 — installer verificabile e interfaccia ricompilata.

Tre cose che prima non si potevano dimostrare:

* lo script di aggiornamento 3.7.5.3 esegue la diagnosi «prima» con il codice del
  pacchetto nuovo e confronta i campi in modo esplicito (A.1, A.2, A.3);
* il bundle servito dal backend contiene le correzioni del pannello (A.4, A.7):
  non basta modificare i sorgenti, il file che l'utente carica deve contenerle;
* la versione del prodotto è una sola in tutti i punti dichiarati.
"""

from __future__ import annotations

import json
import pathlib
import subprocess

import pytest

from kora_studio import versione

RADICE = pathlib.Path(__file__).resolve().parents[2]
AGGIONA = RADICE / "aggiorna_kora_3.7.5.3.sh"
if not AGGIONA.is_file():
    # nel pacchetto distribuito l'installer e' nella radice del pacchetto (un livello sopra app/)
    AGGIONA = RADICE.parent / "aggiorna_kora_3.7.5.3.sh"
BUNDLE = RADICE / "kora_studio" / "frontend" / "out"
SORGENTI = RADICE / "kora_studio" / "frontend" / "src"


# --------------------------------------------------------------------------- #
# A.1 / A.2 / A.3 — lo script di aggiornamento
# --------------------------------------------------------------------------- #


def test_lo_script_di_aggiornamento_e_sintatticamente_valido() -> None:
    esito = subprocess.run(["bash", "-n", str(AGGIONA)], capture_output=True, text=True)
    assert esito.returncode == 0, esito.stderr


def test_lo_script_dichiara_la_versione_e_il_pacchetto() -> None:
    testo = AGGIONA.read_text(encoding="utf-8")
    assert 'VERSIONE="3.7.5.3"' in testo
    assert "KORA_3.7.5.3_aggiornamento_macOS_Intel.zip" in testo
    assert "3.7.5.2" in testo, "la baseline 3.7.5.2 resta citata come provenienza"


def test_la_diagnosi_prima_usa_il_codice_del_pacchetto_nuovo() -> None:
    testo = AGGIONA.read_text(encoding="utf-8")
    assert "tools/collaudo_3753/diagnosi_progetti_tipografia.py" in testo
    # RC4: l'aspettativa cambia perché cambia il codice, non perché la prova è
    # stata indebolita. Prima si verificava un *ordine* di ricerca (3753 prima
    # del 3752) perché il ripiego esisteva; adesso il ripiego sulla diagnosi
    # del 3.7.5.2 è stato rimosso — era lui a dire «tre progetti da
    # reimportare» con zero testi senza stile. L'invariante nuovo è più forte:
    # quel percorso non deve comparire affatto nell'installer.
    assert "tools/collaudo_3752/diagnosi_progetti_tipografia.py" not in testo, (
        "la diagnosi tipografica non deve poter ripiegare sullo strumento 3.7.5.2"
    )


def test_il_confronto_e_per_campo_non_booleano() -> None:
    testo = AGGIONA.read_text(encoding="utf-8")
    assert "confronta_rapporti.py" in testo
    assert 'print("identici" if prima == dopo else "diversi")' not in testo


def test_il_riepilogo_usa_il_verdetto_della_regola() -> None:
    testo = AGGIONA.read_text(encoding="utf-8")
    assert "verdetto_tipografia" in testo
    # MAC-06 (3.7.5.3): anche il valore di riserva dell'installer segue la regola nuova
    assert "tipografia a posto (nessuna perdita effettiva di stile)" in testo


def test_nessun_manifest_con_il_filtro_sbagliato() -> None:
    for percorso in (RADICE / "tools/collaudo_3753").glob("*.py"):
        testo = percorso.read_text(encoding="utf-8")
        # il difetto era il **comando** di verifica, non la parola nel commento
        assert "grep -v '^#' MANIFEST" not in testo, f"{percorso.name} usa ancora il filtro sbagliato"


# --------------------------------------------------------------------------- #
# A.4 / A.7 — il bundle servito contiene le correzioni dell'interfaccia
# --------------------------------------------------------------------------- #


def _bundle_contiene(testo: str) -> bool:
    for file in BUNDLE.rglob("*.js"):
        try:
            if testo in file.read_text(encoding="utf-8", errors="ignore"):
                return True
        except OSError:  # pragma: no cover
            continue
    return False


def test_il_bundle_e_ricompilato_con_le_correzioni() -> None:
    assert (SORGENTI / "components" / "MixerPanel.tsx").is_file()
    assert _bundle_contiene("accesa per eredità"), "il bundle servito non contiene A.7"
    assert _bundle_contiene("il file esportato contiene la revisione"), "il bundle non contiene A.4"


def test_i_sorgenti_dichiarano_le_correzioni() -> None:
    mixer = (SORGENTI / "components" / "MixerPanel.tsx").read_text(encoding="utf-8")
    assert 'stato.firma.origine === "progetto"' in mixer
    revisioni = (SORGENTI / "components" / "RevisioniPanel.tsx").read_text(encoding="utf-8")
    assert "revisioni_export" in revisioni
    api = (SORGENTI / "lib" / "api.ts").read_text(encoding="utf-8")
    assert "revisioni_export" in api


# --------------------------------------------------------------------------- #
# versione unica
# --------------------------------------------------------------------------- #


def test_la_versione_del_prodotto_e_3_7_5_3_ovunque() -> None:
    assert versione.VERSIONE == "3.7.5.3"
    pacchetto = json.loads(
        (RADICE / "kora_studio/frontend/package.json").read_text(encoding="utf-8")
    )
    assert pacchetto["version"] == versione.VERSIONE
    assert (RADICE / "kora_studio/installer/VERSIONE").read_text(encoding="utf-8").strip() == versione.VERSIONE
