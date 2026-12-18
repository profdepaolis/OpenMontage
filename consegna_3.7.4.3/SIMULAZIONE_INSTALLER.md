# Simulazione dell'installer — 3.7.4.3 su un'installazione isolata

Non è stato toccato nessun Mac. La prova è stata fatta su una finta installazione
in `/tmp`, costruita come il Mac dell'utente: `kora_studio/`, `assets/kora/*.ttf`,
`kora_data/`, `.venv`, `start.sh`, backend sulla porta 8020.

Ciclo completo: **3.7.4.2 → `--applica` → 3.7.4.3 → `--rollback` → 3.7.4.2**.

Registri integrali: `evidenze/installer_applica.log`,
`evidenze/installer_rollback.log`.

## 1. `--verifica` (non modifica nulla)

```
0/6 · integrità del pacchetto
  ✓ MANIFEST.sha256 verificato: ogni file è quello distribuito

Verifica (non modifica nulla)
        installazione: /tmp/kora_finta
        ✓ trovata
        ✓ start.sh
        ✓ .venv
        ✓ kora_data
        · font del Marchio nel pacchetto: 3
        · modulo delle preferenze: presente
```

## 2. `--applica`

```
1/6 · stop del backend
  ✓ porta 8020 libera
2/6 · backup del codice attuale
  ✓ 3 font del Marchio nel pacchetto
  ✓ codice salvato in /tmp/kora_home_finta/KORA_backup_3.7.4.3_20261218-002513
3/6 · installazione del codice 3.7.4.3 e dei font
  ✓ codice sostituito
  ✓ font del Marchio in /tmp/kora_finta/assets/kora
4/6 · dipendenze e interfaccia
        .venv assente: uso python3 di sistema
  ✓ interfaccia compilata inclusa nel pacchetto
5/6 · riavvio e verifica
        avviato: bash /tmp/kora_finta/start.sh
  ✓ backend attivo

Preferenze: la firma resta, la cache cambia quando deve
        ✓ firma con la voce spenta: voce False · firma True
        ✓ colore «B59A62» → #B59A62
        ✓ argomenti del montaggio: ['contrasto_auto', 'opzioni_outro',
          'rapporto_contrasto_minimo', 'screen_texts', 'tipografia']
        ✓ anteprima: 90 px → 45.0 px
  ✓ preferenze risolte in un punto solo, firma indipendente dalla voce

Tracciabilità: la scheda dice revisione, versione e cue
        ✓ revisione dichiarata: 61
        ✓ versione del motore: 3.7.4.3
        ✓ sottotitoli spiegati: {'cues': None, 'fonte': None,
          'nota': 'nessuna timeline del progetto: nessuna cue da dichiarare'}
        ✓ versione nel manifest di render: 3.7.4.3
  ✓ schede e manifest dichiarano la revisione giusta

6/6 · collaudo di avvio
        versione dichiarata: 3.7.4.3 · PID 30004 · avviato 2026-12-18T00:25:14+00:00
        ✓ kora_studio.agents.preferenze: il processo usa il file su disco
        ✓ kora_studio.agents.cinematic_editor: il processo usa il file su disco
        ✓ kora_studio.agents.director: il processo usa il file su disco
        ✓ kora_studio.agents.export_manager: il processo usa il file su disco
        ✓ kora_studio.agents.render_state: il processo usa il file su disco
        ✓ kora_studio.agents.typography: il processo usa il file su disco
        ✓ kora_studio.agents.text_overlay: il processo usa il file su disco
        ✓ kora_studio.agents.sonic_signature: il processo usa il file su disco
        · kora_studio.api.app: non dichiarato dal processo
        schema 5 · progetti 0 (dati intatti)
  ✓ collaudo di avvio superato
```

`kora_studio.api.app` è il file delle rotte stesse: non compare nell'elenco dei
moduli di `/api/versione` (l'elenco riguarda i moduli del motore, non il server).
Non è un errore e non blocca nulla.

## 3. `--rollback`

```
Ripristino del codice precedente
        fermo il backend (PID 30004)…
  ✓ backend fermato
  ✓ codice ripristinato da /tmp/kora_home_finta/KORA_backup_3.7.4.3_20261218-002513

Riavvio
        avviato: bash /tmp/kora_finta/start.sh
  ✓ backend riavviato · {"ok":true,"versione":"3.7.4.2","etichetta":"Arena 3.7.4.2", …}
```

La versione torna a **3.7.4.2**: il rollback è reale, non nominale.

## 4. Che cosa la simulazione ha già corretto

* `--porta` non arrivava a `start.sh` (difetto noto dalla 3.7.4.2): ora il porta
  serve solo a fermare il processo e a interrogare `/api/versione`; l'avvio usa
  il `start.sh` dell'installazione, che ha la sua porta.
* Le verifiche pre-apply rifiutano un pacchetto senza `preferenze.py` o senza i
  font: sono le due cose senza le quali la release non corregge nulla.
* Gli hash dei moduli sono confrontati **nel processo**: se il backend riparte con
  codice vecchio in memoria, lo script lo dice invece di dichiarare successo.

## 5. Cosa la simulazione **non** copre

* macOS: permessi, `launchd`, Gatekeeper, percorsi `~/Documents/Kora Studio Light`.
* `pip` con `.venv` reale (qui `.venv/bin/pip` era assente per scelta: nessuna
  installazione di pacchetti durante la prova).
* Il collaudo end-to-end è stato saltato (`--salta-collaudo`) in questa
  simulazione: è già stato eseguito in sandbox (13/13) e va rifatto sul Mac.
