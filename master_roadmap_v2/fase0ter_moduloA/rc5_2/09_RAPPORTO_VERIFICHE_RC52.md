# RC5.2 · Rapporto delle verifiche della consegna

Data dell'esecuzione: 2026-12-24 (UTC, orologio dell'ambiente di esecuzione). Ambiente: sandbox Linux, non Mac Intel.

## 1. Selezione RC5.1/RC5.2

Comando eseguito dalla radice del repository:

```bash
PYTHONPATH=/home/user/OpenMontage .venv/bin/python -m pytest \
  tests/kora_studio/test_rc51_*.py tests/kora_studio/test_rc52_*.py -q
```

Esito: **75 passed in 17.97s**. L'output completo è in
`evidenze/06_TEST_RC51_RC52_75.txt`.

La selezione include le tre prove dell'audit pre-rollback su fixture SQLite
sintetiche. Esse verificano anche che un job diverso sia rifiutato e che i campi
identità assenti producano `NOT_TESTED`, senza copiare il messaggio grezzo del job.

## 2. Compatibilità Bash 3.2

Comando:

```bash
.venv/bin/python tools/collaudo_3753/verifica_bash32_3753.py \
  --cartella . --json
```

Esito: **55 file controllati, 0 violazioni**. L'output JSON è in
`evidenze/07_VERIFICA_BASH32_55.txt`.

`bash -n` è terminato con exit 0 sui wrapper `audit_pre_rollback_3753.sh`,
`collaudo_isolamento_3753.sh` e `collaudo_cumulativo_3753.sh`. Il controllo non
è un'esecuzione delle sonde `sandbox-exec` su macOS.

## 3. Compilazione e integrità del diff

`py_compile` è terminato con exit 0 sui cinque strumenti Python modificati/nuovi e sui
cinque file di test toccati. `git diff --check` è terminato con exit 0.

## 4. Suite completa e limiti

La suite completa non viene presentata come verde. I run di raccolta producono
166 errori, identici alla baseline pulita `450f482`; il dettaglio e l'attribuzione
sono in `08_RAPPORTO_RACCOLTA_ERRORI_RC52.md` e
`evidenze/08_RACCOLTA_ERRORI_RC52.json`.

## 5. Evidenze non reali sul prodotto Mac

Non ci sono nuove evidenze Mac reali per fotogrammi, audio, rete o rollback.
I fixture sintetici, i proxy e i test storici non sono prove sul prodotto reale.
Il pacchetto diagnostico è destinato a leggere le evidenze RC5.1 già presenti;
non dichiara un nuovo PASS per quelle voci.
