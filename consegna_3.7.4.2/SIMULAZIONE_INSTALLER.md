# Simulazione dell'installer — 3.7.4.2 su copia isolata

Non si è installato niente sul Mac: la prova è stata fatta su una **copia** di
un'installazione 3.7.4.1 ricostruita dal tag `v3.7.4.1` (`git archive`), in
`/tmp/finta3742`, con la porta 8020 come sul Mac. Il registro completo è in
`SIMULAZIONE_INSTALLER.log`.

## 1. `--verifica` (non modifica nulla)

```
0/6 · integrità del pacchetto
  ✓ MANIFEST.sha256 verificato: ogni file è quello distribuito
        ✓ trovata · start.sh · .venv · kora_data
        · font del Marchio nel pacchetto: 3
Pacchetto integro e installazione individuata. Per aggiornare:
  bash aggiorna_kora_3.7.4.2.sh --applica
```

## 2. `--applica`

```
1/6 · stop del backend        ✓ porta 8020 libera
2/6 · backup del codice       ✓ codice salvato in ~/KORA_backup_3.7.4.2_<data>
3/6 · installazione           ✓ codice sostituito · ✓ font del Marchio
4/6 · dipendenze              ✓ dipendenze allineate · ✓ interfaccia compilata inclusa nel pacchetto
6/6 · riavvio e verifica      ✓ backend attivo
```

Controlli nuovi di questa release:

```
Font del Marchio: la dimensione arriva ai pixel?
        ✓ a 70 px il testo è alto 51 px (soglia 28)
        ✓ a 90 px il testo è alto 65 px (soglia 36)

Typography Studio: la modalità manuale è manuale?
        ✓ colore manuale su fondo chiaro: scrim acceso False
        · strategie con un interruttore: 6/8
        · i limiti dei rinforzi si applicano: opacità 5 → 1.0, margine -999 → 0.0
        ✓ pannello: «Completamente manuale»
        ✓ pannello: «correzioni automatiche»
        ✓ pannello: «Sfondo e scrim»
        ✓ pannello: «Durata»
  ✓ in manuale il motore non impone scrim, e i controlli sono nel pannello
```

E il collaudo di avvio:

```
versione dichiarata: 3.7.4.2 · PID … · avviato …
  ✓ text_overlay · render_state · mixer · voce_diretta · text_contrast · fonts
    · typography · typography_studio: il processo usa il file su disco
schema 5 · progetti 0 (nel cestino 0) · ✓ colonne del cestino presenti
```

## 3. `--rollback`

```
Ripristino del codice precedente
        fermo il backend (PID …)…   ✓ backend fermato
        ✓ codice riprodotto da ~/KORA_backup_3.7.4.2_<data>
        ✓ backend riavviato · {"ok":true,"versione":"3.7.4.1", …}
Progetti, materiali, impostazioni e firma sonora non sono stati toccati.
```

Il file `kora_studio/__init__.py` dopo il rollback dichiara di nuovo `3.7.4.1`:
il ripristino è reale, non solo dichiarato.

## Che cosa è stato corretto durante la simulazione

La simulazione ha trovato **due difetti dell'installer della 3.7.4.1**, entrambi
corretti prima della consegna:

1. il controllo dei font importava `kora_studio` con il `python3` **di sistema**
   invece che con l'interprete dell'applicazione: senza `python-dotenv` il
   controllo falliva anche a installazione riuscita, e l'utente vedeva
   «il testo non arriva alla dimensione richiesta» (falso allarme). Ora usa
   l'interprete dell'installazione;
2. `start.sh` di un'installazione con porta diversa da 8020 non riceveva la
   porta: il riavvio restava in attesa su una porta che nessuno occupava. Il
   default resta 8020 (quello del Mac); l'opzione `--porta` va usata solo con
   un `start.sh` che la rispetti.

## Cosa la simulazione **non** copre

* macOS vero: percorsi, font di sistema, `ffprobe` (qui assente), avvio da
  LaunchAgent. I due controlli d'ambiente restano dichiarati.
* La spesa: nessuna chiamata di rete, nessuna sintesi, zero € — il collaudo A/B
  è stato saltato in questa simulazione (`--salta-collaudo`); gira comunque a
  parte con `collaudo_ab.py`.
