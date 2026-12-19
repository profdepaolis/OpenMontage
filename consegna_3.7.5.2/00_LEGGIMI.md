# 3.7.5.2 — la firma sonora: una decisione, tre stati, un comando per progetto

Consegna di sviluppo sulla baseline **3.7.5** (che resta l'installazione ufficiale
finché il Product Owner non la valida sul Mac Intel). Il pacchetto 3.7.5.1 non si
tocca: la sua consegna resta sigillata, il suo archivio non viene ricostruito.

## Che cosa cambia, in una riga

Prima la domanda «questo Reel monta la firma?» aveva tre risposte diverse a
seconda di chi la leggeva: il pannello Voce guardava l'asset del brand, il Mixer
leggeva `preferences.firma_vocale`, il preflight leggeva `reel_spec.firma_vocale`
e il montaggio ricadeva sulla voce. Ora la risposta è **una sola**, calcolata in
un solo posto (`kora_studio/agents/firma.py`), con **tre stati dichiarati** e con
la provenienza scritta accanto.

## Cosa trovi qui

| File | Contenuto |
|---|---|
| `00_LEGGIMI.md` | questo foglio: cosa cambia, cosa devi fare tu |
| `01_RELAZIONE_TECNICA.md` | cause, regole, file toccati, cosa **non** è stato fatto |
| `02_MATRICE_COLLAUDI.md` | i 13 collaudi del mandato, con esito e comando per rifarli |
|  `SPEC_JSON_3.7.5.2.md` | la specifica aggiornata dei blocchi `firma_vocale` |
| `04_GUIDA_MAC_TEASER02.md` | come accendere la firma sul Teaser 02 senza reimportare il JSON |
| `05_INSTALLER_E_ROLLBACK.md` | installer conservativo, prove fatte, rollback |
| `MANIFEST_SHA256.md` | impronte di ogni file di questa consegna |
| `evidenze/` | le prove: collaudo, suite, diagnosi, dry-run, git |

## Le regole della decisione (A.3, A.4)

1. `preferences.firma_vocale.stato` — se il progetto ha dichiarato qualcosa,
   **vince**: `attiva` monta, `disattivata` non monta.
2. Altrimenti `preferences.reel_spec.firma_vocale` — la dichiarazione del JSON
   importato. **Non si butta più**: è la causa per cui il Teaser 02 usciva muto.
3. Altrimenti la **predefinita del brand**
   (`kora_data/brand/firma_impostazioni.json`, accesa di default): si monta la
   firma istituzionale **approvata**, senza generare nulla.

`non_specificata` non è «spenta»: è «decidi tu». La differenza si vede nel
Mixer, nel preflight e nella diagnosi.

## Cosa devi fare tu, sul Mac

1. **Non installare adesso**: leggi `05_INSTALLER_E_ROLLBACK.md` e lancia prima
   `bash aggiorna_kora_3.7.5.2.sh` (senza `--applica`): è la verifica, non scrive.
2. Solo dopo, `bash aggiorna_kora_3.7.5.2.sh --applica`.
3. Il Teaser 02 si accende con un comando esplicito, non da solo:
   `attiva_firma_progetto.py --progetto prj_4775e0f274` (dry-run) e poi
   `--applica`. Vedi `04_GUIDA_MAC_TEASER02.md`.

## Cosa **non** è stato fatto, di proposito

* **Nessuna chiamata a Cartesia** in tutta questa fase, in nessuno dei percorsi:
  la firma si riusa, non si rigenera. `chiamate_api` vale 0 ovunque.
* **Nessun progetto esistente modificato**: nessuna migrazione, nessun
  riallineamento automatico, nessun `UPDATE` al database durante l'installazione
  (l'installer confronta l'impronta del database prima e dopo).
* **Nessun Sonic Signature Studio**: solo architettura e libreria
  (`agents/signature_library.py`), con la sintesi **spenta**.
