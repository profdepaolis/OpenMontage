"""Fase 0 — Core Architecture di KORA Studio (F0.1–F0.4).

Quattro componenti, un solo scopo: dare al resto dell'applicazione un fondamento
condiviso e verificabile.

* ``impronte``  (F0.1) — impronte per nodo, invalidazione selettiva, propagazione.
* ``manifest_export`` (F0.1) — tracciabilità fra progetto, preview, mix, render ed export.
* ``firma_resolver`` (F0.2) — un solo resolver per le firme sonore, con protezione
  dell'asset istituzionale.
* ``timeline`` (F0.3) — unica base temporale, identificativi stabili, timecode coerenti.
* ``elemento_testo`` (F0.4) — contratto canonico versionato degli elementi testuali.

Regola comune: questi moduli **non** disegnano pixel, **non** chiamano servizi a
consumo, **non** modificano i progetti esistenti e **non** importano motori esterni.
Ricevono dati già raccolti e restituiscono strutture pure (dict serializzabili).
"""

from __future__ import annotations

__all__ = [
    "elemento_testo",
    "firma_resolver",
    "impronte",
    "manifest_export",
    "timeline",
]

#: Versione complessiva del nucleo della Fase 0.
VERSIONE_CORE = "fase0/1"
