# 06 — Suite completa, regressioni, limiti

## Suite del repository

Comando: `pytest tests/kora_studio -q` (770 test raccolti, 5 saltati dichiarati).

| motore | esito | nota |
| --- | --- | --- |
| **3.7.4.3** (`b6a78b1`, checkout pulito) | **665 passati, 5 falliti, 5 saltati** | i 5 fallimenti sono d'ambiente: `ffprobe`/PyAV assenti (verifica esatta dei fotogrammi) e registro provider |
| **3.7.5** (questo ramo) | **692 passati, 5 falliti, 5 saltati** | gli **stessi 5** fallimenti d'ambiente del punto di partenza: nessuna regressione |

Nota onesta sulla stabilità: nella prima esecuzione completa la prova
`test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`
è fallita (una volta su tre esecuzioni). Isolata passa (10/10) e non si
riproduce nemmeno in coppia con la produzione e2e: è una prova che dipende dai
job in background, non dalle modifiche della 3.7.5 — ma resta annotata.

I 25 test in più sono le prove nuove (`test_v375_pec.py`, 27 casi) meno le due
prove riscritte perché il loro presupposto è cambiato con la 3.7.5:

- `test_il_montaggio_da_interfaccia_riceve_gli_argomenti_dello_studio` (3.7.4.3)
  verificava che al disegnatore arrivasse **una copia** dei dizionari; ora arriva
  **il** piano, quindi la prova verifica la catena: il piano ricevuto è lo
  stesso (impronta) e la scena 3 esce a 70 px con provenienza `scena`;
- `test_la_chiave_della_scena_finale_dipende_dal_payoff` (3.7.3) verificava che
  il payoff invalidasse la clip dell'outro. In 3.7.5 la clip incide **solo il
  logo** e il payoff è un elemento del piano: la prova ora verifica che la clip
  **non** si rigeneri e che sia il piano a cambiare.

Nessun'altra prova è stata modificata. `test_reel_import` è stata aggiornata su
un solo punto: il testo importato nasce come elemento, `title_text` non si
riscrive.

## Collaudo formale

`collaudo_375.py`: **32/32** su 3.7.5, **0/32** su 3.7.4.3 (`04_collaudo_32_prove.md`).

Collaudo precedente, rieseguito sul motore nuovo per escludere regressioni:
`tools/audit_3743/collaudo_3743.py` → **13/13 OK** (`evidenze/json/collaudo_3743_su_375.json`),
comprese «anteprima: i testi editoriali sono disegnati con gli override» e
«video finale: l'oro dell'outro è nei pixel, non solo nel manifest».

## Limiti dichiarati

1. **Nessuna installazione sul Mac.** Il pacchetto è pronto e collaudato in
   sandbox; l'installazione richiede l'autorizzazione esplicita.
2. **Firma sonora**: mai rigenerata, mai sostituita. SHA-256 atteso
   `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`;
   il collaudo monta un tono locale e lo dichiara non integro.
3. **Nessuna chiamata Cartesia**, in nessun passaggio: `chiamate_api: 0` nel
   piano audio e nell'esito del collaudo.
4. **Interfaccia**: il pannello Tipografia ora legge e scrive elementi (id,
   `testi_eliminati`, override per id). La build del frontend non è stata
   eseguita in questa sandbox (nessun `node_modules`): le modifiche TypeScript
   sono di tre righe di payload e vanno verificate con `npm run build` sul Mac.
5. **Misure**: fatte su un progetto di collaudo con materiali e logo di prova,
   non sul progetto reale dell'utente (che non è stato toccato).
6. **Migrazione**: non è stata applicata a nessun database reale. Dry-run e
   applicazione sono state provate su una copia in memoria e su un database
   temporaneo.

## Cosa serve per chiudere la fase sul Mac

1. autorizzazione esplicita all'installazione;
2. backup verificato (`migrazione_testi.backup_verificato`) del database, delle
   configurazioni e dei progetti;
3. dry-run sul progetto reale (`analizza`) e lettura del rapporto: scene da
   migrare, elementi da creare, titoli da verificare;
4. applicazione con giornale su file, e verifica che gli **elementi editoriali
   distinti** per scena siano gli stessi;
5. anteprima di una scena e confronto con il video: nessuna banda a 60%, testi
   nella stessa posizione del montaggio.
