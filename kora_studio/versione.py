"""La versione del motore, in un punto solo.

3.7.5 — prima la versione era scritta a mano in sei posti (pacchetto, API,
manifest, export, strumenti di collaudo, `package.json`) e ogni consegna
costava una caccia ai valori rimasti indietro. Da qui in poi **questo** file è
la fonte autorevole: tutto il resto la legge, e
`tests/kora_studio/test_v375_consolidamento.py` fallisce se un punto diverge.

I protocolli sono versionati separatamente dalla versione del prodotto: un
piano di composizione prodotto ieri resta leggibile oggi, e il numero serve a
dichiararlo — non a impedirlo.
"""

from __future__ import annotations

#: la versione del prodotto (una sola, per tutta l'applicazione)
#:
#: 3.7.5.3 — manutenzione e affidabilità: un solo resolver della firma per tutti i
#: consumatori (Fase 0-ter), contratti del core nei percorsi operativi, revisioni
#: solo quando cambia qualcosa, diagnosi e manifest verificabili (Modulo A).
VERSIONE = "3.7.5.3"

#: protocollo del Piano Effettivo di Composizione (`piano_composizione`)
PROTOCOLLO_PEC = "kora-piano-composizione/1"

#: protocollo dello stato iniziale materializzato dal JSON
PROTOCOLLO_STATO = "kora-stato-iniziale/1"

#: protocollo dei comandi di manutenzione (`kora_studio.manutenzione`)
PROTOCOLLO_MANUTENZIONE = "kora-manutenzione/1"


def versione() -> str:
    """La versione del motore, come stringa."""
    return VERSIONE


def etichetta() -> str:
    """Il nome leggibile, per log, manifest e schermate."""
    return f"KORA Studio {VERSIONE}"
