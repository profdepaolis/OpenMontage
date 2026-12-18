# Materiali depositati — KORA Studio 3.7.4.3 (pipeline di produzione)

Cartella Drive: `1UGouN_MqZrrIvlEj_SBnqnUu9PHjHe76`
Data: 19 novembre 2026 · tag `v3.7.4.3` · base 3.7.4.2 (`861a494`)

## Da scaricare per aggiornare il Mac

| File | ID Drive | Cos'è |
|---|---|---|
| `KORA_Studio_3.7.4.3.zip` | `1hCnM-CHLTuOqI5PTZmb7HTTTPt6Iq3nK` | pacchetto (1.455.404 byte) — SHA-256 `88ed415276b72be9bb0bc0d75c1ff69db4aec215741f40104dd7dc9d7e911b63` |

Dentro lo zip: `aggiorna_kora_3.7.4.3.sh`, `kora_studio/` con il nuovo
`agents/preferenze.py` e i moduli corretti (`cinematic_editor.py`, `director.py`,
`export_manager.py`, `render_state.py`, `text_overlay.py`, `typography.py`,
`typography_studio.py`, `api/app.py`), `frontend/out/` già compilato, i font del
Marchio, `collaudo_3743.py`, i test (`tests/kora_studio/`, compresi i 11 nuovi),
`requirements.txt`, `MANIFEST.sha256` e i documenti qui sotto.

## Lettura

| File | ID Drive | Cos'è |
|---|---|---|
| `KORA_3.7.4.3_RELAZIONE.md` | `1niF3_S8q30Ve6baRbr2THUXyLzxtbFOy` | cosa cambia, come è verificato, come si installa, limiti |
| `KORA_3.7.4.3_MATRICE_ACCETTAZIONE.md` | `1ycCMvGHbFOP3hBQul2uLguNtF-TJ5148` | A1–A5, vincoli, non-regressioni, ciò che resta aperto |
| `KORA_3.7.4.3_DIAGNOSI_PROGETTO_REALE.md` | `18TuhZmh95CGTMtlhcfKkW-h6BOCUJ7LJ` | i cinque difetti misurati su `prj_5a32d5e07a` rev. 61 |
| `KORA_3.7.4.3_COLLAUDO.md` | `1zUNoh18JCFVyOQAQvLckPla6MR7quKSu` | i 13 controlli dagli endpoint, con i numeri |
| `KORA_3.7.4.3_SIMULAZIONE_INSTALLER.md` | `1xsutCNl3oF00NI_CYqzVNXVKE3ra1wAu` | `--verifica`, `--applica`, `--rollback` su copia isolata |
| `KORA_3.7.4.3_ROLLBACK.md` | `1ooi9uULmFZ4ygwER18KVlcQ6CU2Uy-Qf` | tornare indietro e chiudere il collaudo sul Mac |
| `KORA_3.7.4.3_RAPPORTO_PER_CHATGPT.md` | `1gJ7to2yKimS_Io59RM08Jd0lxT3bKFnd` | rapporto strutturato (canale «KORA Agent Bridge»: non esiste in questo ambiente) |

## Evidenze

| File | ID Drive | Contenuto |
|---|---|---|
| `KORA_3.7.4.3_collaudo_3743.json` | `1rmANMgdlGOcjUiCIosXj_gT7dXPTpspS` | 13/13 · 100 s · misure per scena, firma, scheda, pixel d'oro |
| `KORA_3.7.4.3_pytest_completa.txt` | `1VbjCydAYpvTqQk5bcycLVZMoV6NdMu1f` | suite intera: 665 passati · 5 fallimenti d'ambiente · 5 saltati |
| `KORA_3.7.4.3_installer_applica.log` | `1rU5NcASoNN5xEKckPLQC1odU6xH5TTyS` | log integrale di `--applica` |
| `KORA_3.7.4.3_installer_rollback.log` | `1txU6fghoURfz0_bUBqzwWJuMCQpATGY3` | log integrale di `--rollback` (versione tornata a 3.7.4.2) |

## Materiali della versione precedente (già esaminati)

Cartella 3.7.4.2 — zip `1tcmbnaGblTmQwZw1vrql-FU8JFQX9YCi`, relazione
`1vctRJBSZ918O7qkkP5dpZ1d0g0bhJRno`, matrice `1nsYRQOKj4cWeeUAwNHXSkQ48PTpBm1Kn`,
diagnosi `1KiC8ojdHHd2BXauzXiKhCOETuMrz8EVf`.

## Nota di stato

Il pacchetto è pronto per l'installazione (`--verifica` prima, `--applica` dopo).
**Il collaudo reale sul Mac dell'utente non è stato eseguito**: finché i punti del
`KORA_3.7.4.3_ROLLBACK.md` §4 non sono stati fatti sul progetto
`prj_5a32d5e07a`, il collaudo non è concluso.
