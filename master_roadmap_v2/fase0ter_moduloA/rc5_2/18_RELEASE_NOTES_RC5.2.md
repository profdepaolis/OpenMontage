# KORA STUDIO 3.7.5.3 — Release notes (RC5.2 · pacchetto di consegna)

**Data:** 2026-12-26 · **Ramo:** `arena/36db4987-openmontage` · **Baseline operativa:** 3.7.5.2 · **VERSIONE del pacchetto:** 3.7.5.3
**Motore applicativo:** commit `2fe1f6c` (P1–P8 applicati) · **Documentazione e strumenti RC5.2:** commit `f238a7b`, `44cfa0e`, `7ef1e08`, `2fe1f6c`
**Distribuzione (pacchetto consolidato):** il commit che contiene questo file — registrato nell'intestazione di `MANIFEST_SHA256.md` e in `consegna_3.7.5.3/LINK_DRIVE_RC5_2.md`.
**Nome del pacchetto:** `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip`

Questa consegna è un **aggiornamento consolidato** per Mac Intel (x86_64) della linea 3.7.5.x:
contiene **Fase 0 → Modulo A → RC5 → RC5.1 → RC5.2**, con l'interfaccia **già compilata**.
Non introduce funzionalità dei Moduli B, C, D. Non modifica la baseline 3.7.5.2, i progetti
originali, il database, il Vault, né la firma sonora istituzionale.

**Consegnare questo pacchetto autorizza il collaudo — non la promozione in produzione.**
La produzione si apre solo dopo il collaudo Mac Intel superato **e** l'approvazione
audiovisiva esplicita del Product Owner; l'aggiornamento operativo richiede un comando unico
separato (§«Aggiornamento operativo» più sotto), mai automatico.

---

## 1. Cosa contiene il pacchetto

| parte | contenuto |
|---|---|
| `app/kora_studio/` | motore applicativo 3.7.5.3 (fonte identica al commit del motore) |
| `app/kora_studio/frontend/out/` | interfaccia **compilata** (Next.js, export statico) |
| `app/tests/kora_studio/` | suite completa di release (1116 PASS / 7 ambientali su Linux; attesi sul Mac: verde) |
| `app/tools/collaudo_3752/`, `app/tools/collaudo_3753/` | collaudi e diagnostica (3752 storici, 3753/RC5.x attuali) |
| `collaudo/` | strumenti piatti del collaudo + fixture (`prj_5a32d5e07a_estratto.json`, `LOGO KORA.PNG`) |
| `collaudo/collaudo_mac_intel_rc52.sh` | **unico comando** per il collaudo Mac Intel (vedi `21_…`) |
| `documenti/` | Fase 0-ter e Modulo A (00–07), RC4/RC5/RC5.1/RC5.2 (00–21) |
| `aggiorna_kora_3.7.5.3.sh` | installer/updater (Bash 3.2, modalità `--verifica`, `--applica`, `--migra`, `--collaudo`, `--rollback`) |
| `VERSIONE` · `SHA256SUMS` · `MANIFEST_SHA256.md` | versione, impronte di ogni file, manifesto verificabile |

## 2. Cosa NON contiene (vincoli vincolanti)

- nessuna funzionalità dei Moduli B, C, D; nessun cambio a `composizione.py`, `text_overlay.py`,
  filtri `enable=`, `repeatlast`, `tpad`, al piano, alla timeline, alle durate, alle scene;
- nessun aggiornamento automatico delle dipendenze (nessuna modifica a `requirements.txt`);
- nessuna chiamata a provider AI in collaudo (le chiavi sono escluse dall'ambiente della copia);
- nessuna rigenerazione della firma sonora (`d7d6ebae…52b2` intatta);
- nessun artificio di padding di fotogrammi; nessuna attenuazione del QC;
- nessuna installazione sull'installazione operativa (`~/Documents/Kora Studio Light`);
- nessun artefatto con segreti, credenziali, venv Linux, dati personali.

## 3. Cosa cambia rispetto alla 3.7.5.2 (sintesi tecnica)

1. **Firma sonora risolta in un punto solo** (`core/firma_resolver.py`); mixer, director,
   piano di composizione, anteprima, render, QC e manifest usano la stessa risoluzione con
   hash verificato. L'asset istituzionale non viene mai rigenerato né toccato.
2. **P1–P8 (RC5.2)**: `stdin=DEVNULL` e `-nostdin` nel mux; pre-misura e stabilità garantita
   degli input prima del montaggio; log forense del montaggio con identità di processo;
   **lock di produzione esteso all'intero ciclo** (clip → montaggio → anteprima → export),
   `O_EXCL`, rilascio garantito, stale solo con PID assente **e** età > 2×timeout, mai
   rimozione automatica; duplicazione con ri-derivazione **validata** dei riferimenti
   assoluti (backup, riverifica, nessun REPLACE cieco); allarme di deriva del montaggio
   (solo testo diagnostico); **8 nuovi test** (`test_rc52_processo_render.py`).
3. **P4 esteso agli export e alle anteprime**, autorizzato subordinatamente al collaudo
   funzionale (mandato PO): il lock copre anche `export_bundle`/`export-to` e le anteprime.
4. **Collaudo**: copia isolata con HOME dedicata; riallocazione verificata dei percorsi;
   credenziali escluse per nome; rete chiusa (proxy su 127.0.0.1:9); suite completa;
   render reale del duplicato di `prj_0614530f2c`; analisi indipendente per stadi;
   rollback verificabile una volta sola.

## 4. Numeri della suite (Linux, stesso codice)

| tree | PASS | FAIL | SKIP | Note |
|---|---|---|---|---|
| baseline `fdcb0d3` | 1108 | 7 | 4 | i 7 preesistenti, ambientali |
| RC5.2 (`2fe1f6c`) | 1116 | 7 | 4 | **+8** nuovi test; **0 regressioni**; le 7 stesse identiche |

I 7 fallimenti preesistenti sono identificati singolarmente in
`19_REGISTRO_ANOMALIE_RESIDUE_RC5.2.md` — non sono stati soppressi né «colorati di verde»,
e sono da rieseguire sul Mac Intel (FFmpeg/FFprobe 8.0.1, Python 3.12.10) tramite il
collaudo, che misura e **ferma** il rollout in caso di FAIL.

## 5. Dipendenze e toolchain

- Target: **macOS Intel x86_64**, **Python 3.12.10** (python.org o Homebrew), **FFmpeg/FFprobe
  8.0.1** (tessus x86_64, «SHA storico corrispondente» verificato dal collaudo sul Mac);
- `.venv` dell'installazione esistente riusata così com'è: il collaudo **non installa e non
  aggiorna dipendenze**; moduli richiesti importabili come condizione dell'aggiornamento
  (l'installer segnala, l'operatore decide);
- Bash 3.2 compatibile: tutti gli script del pacchetto passano `verifica_bash32_3753.py`.

## 6. Limiti dichiarati

- Il PASS tecnico Linux non equivale al PASS audiovisivo Mac: serve il collaudo
  (`21_UNICO_COMANDO_COLLAUDO_MAC_INTEL_RC5.2.md`) e poi l'approvazione del PO.
- La causa radice del troncamento misurato sul Mac (H-A/H-B/H-D) è **non dimostrata**:
  il pacchetto è difensivo per costruzione; l'evidenza forense resterebbe da acquisire
  **solo** se emergesse un nuovo impedimento bloccante (mandato: non riaprire i cicli
  diagnostici chiusi).
- `test_un_progetto_in_produzione_non_si_puo_cestinare` è **timing-dipendente** (auto-start
  del job alla creazione): verde in isolamento e nella run finale; nessuna forzatura.
- Bundle `.tmp` orfani sotto `.tmp/` sono tracciabili ma **il lock stale non si rimuove
  automaticamente**: procedura manuale obbligatoria (`19_…` §4).

## 7. Aggiornamento operativo (NON eseguire ora)

Solo dopo collaudo superato **e** ordine scritto del PO, il comando unico di aggiornamento
operativo (copia di backup verificata + applica su `~/Documents/Kora Studio Light` +
collaudo post-installazione + rollback pronto) è documentato in
`21_UNICO_COMANDO_COLLAUDO_MAC_INTEL_RC5.2.md` §6. Non viene preparato come eseguibile
finché il collaudo non ha esito.

## 8. Contatti e riferimenti

- Procedura di collaudo: `21_UNICO_COMANDO_COLLAUDO_MAC_INTEL_RC5.2.md` (unico comando)
- Procedura di rollback: `14_ROLLBACK_VERIFICABILE_RC5.2.md` (nel pacchetto)
- Registro anomalie residue: `19_REGISTRO_ANOMALIE_RESIDUE_RC5.2.md` (nel pacchetto)
- Matrice requisiti → test → esito: `02_MATRICE_REQUISITO_TEST_ESITO.md`
- Indice ufficiale dei documenti: `16_INDICE_DOCUMENTI_UFFICIALI_RC5.2.md` (§F per la consegna)
