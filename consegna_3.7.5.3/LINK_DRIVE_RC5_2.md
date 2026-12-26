# Materiali depositati — KORA Studio 3.7.5.3 RC5.2 (consegna consolidata)

Cartella Drive ufficiale: `1eFLI_WOkdm7lKhW2llsBxxPKZ_G_i6E2`
Cartella di questa consegna: `RC5.2 — 3.7.5.3 (2026-12-26)` — `1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo`
<https://drive.google.com/drive/folders/1QUHwbQgf6Drfkpx8EAbzNOTVxFuRycpo>

Data: 26 dicembre 2026 · **Motore applicativo:** commit `2fe1f6c` (P1–P8 applicati) · **Distribuzione (pacchetto):** commit `00117a2` · ramo `arena/36db4987-openmontage` (pushato)
Base operativa: 3.7.5.2 · Baseline intatta · firma istituzionale SHA-256 `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` non toccata.

**Questa consegna autorizza il collaudo Mac Intel — NON la promozione in produzione.**
Nessun PASS audiovisivo è dichiarato qui.

## Da scaricare per il collaudo (unico comando)

| File | ID Drive | Cos'è |
|---|---|---|
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip` | `1QVUQ6wKVwAttXf9vho1YfRNc94UdesT_` | pacchetto completo (4 266 877 byte, 1221 voci, 1119 file nel manifesto) — SHA-256 `81fc4cfa6622a8012fd9741b0ef58f2c81f9e2e2de61194eec2c46ac51823854` |
| `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip.sha256` | `1aBpMgMhTVxL-l50Pqwitpb6OJ-pgW6O6` | la stessa impronta, verificabile con `shasum -a 256 -c` |
| `aggiorna_kora_3.7.5.3.sh` | _non depositato — limite di caricamento Arena (da caricare in un giro seguente)_ | installer/updater da solo (identico a quello dentro lo ZIP; md5 `13bdba7f1e6c35b36c82d87e710fda8c`) |
| `verifica_pacchetto_RC5_2.json` | _non depositato — limite di caricamento Arena (da caricare in un giro seguente)_ | esito di `verifica_pacchetto.py` sullo ZIP: `"ok": true`, `app/` 1044/1044 identici a HEAD, commit `00117a2` accettato |

Dentro lo ZIP (prefisso `KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2/`): `app/` con il codice
(interfaccia **già compilata**, test, strumenti), `collaudo/` con gli strumenti 3752/3753/RC5.x
e l'**unico comando** `collaudo_mac_intel_rc52.sh`, `documenti/` con Fase 0 → Modulo A → RC4/RC5/
RC5.1/RC5.2 (`00`–`21`, prefisso `rc52_`), `VERSIONE` = 3.7.5.3, `SHA256SUMS` (1119) e
`MANIFEST_SHA256.md` (1120 con il conteggio), `aggiorna_kora_3.7.5.3.sh`.

## Come verificare il pacchetto (una riga)

```bash
mkdir -p "$HOME/KORA_verifica_RC5_2" && cd "$HOME/KORA_verifica_RC5_2" && \
unzip -oq "$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip" && \
python3 "KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2/collaudo/verifica_pacchetto.py" \
  --zip "$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip"
```

## Come collaudare sul Mac Intel (unico comando, da incollare in Terminal)

```bash
cd "$HOME/Downloads" && rm -rf KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2 && \
unzip -oq KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip && \
bash "KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2/collaudo/collaudo_mac_intel_rc52.sh" \
  --zip "$HOME/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2.zip"
```

Ambiente atteso: **Mac Intel x86_64** · **Python 3.12.10** (python.org) ·
**FFmpeg/FFprobe 8.0.1** · ≥ 10 Gi liberi. Il comando: verifica prerequisiti e integrità
dello ZIP; **sigilla** l'installazione operativa (`~/Documents/Kora Studio Light`, 3.7.5.2,
porta 8020) con un SHA-256 completo e la **riverifica a fine collaudo**; lavora solo su una
copia isolata (porta **8021**, HOME dedicata, rete chiusa, credenziali escluse); installa
solo sulla copia; esegue la suite completa; duplica `prj_0614530f2c`; esegue il render reale
dalla pipeline normale dell'app; analisi indipendente per stadi (PyAV); export del pacchetto
Reel; rollback nell'ambiente isolato; infine **apre il Reel** per l'approvazione audiovisiva
del Product Owner. L'installazione operativa **non viene mai toccata**.

## Anomalie residue e impatto (per il collaudo)

| voce | impatto | dove |
|---|---|---|
| 7 failure preesistenti (ambientali) singolarmente elencate | bloccano il collaudo se rosse sul Mac pinnato; nessun impatto noto sul prodotto | `documenti/rc52_19_REGISTRO_ANOMALIE_RESIDUE_RC5.2.md` §1 |
| `test_un_progetto_in_produzione_non_si_puo_cestinare` timing-dipendente | flaky sotto pressione disco | idem §2 |
| Lock P4 esteso (anteprime/export/duplicazione) | novità; coperto dalla Fase 5 del comando unico | idem §3 |
| Lock orfani: rimozione manuale vietata | procedura manuale documentata | idem §3 |
| Causa radice troncamento (H-A/H-B/H-D) non dimostrata | rischio residuo accettabile solo dopo collaudo + approvazione PO | idem §4 R1 |
| Fixture autentiche Teaser 01/02 mai fabbricate | confronto visivo delegato al PO | idem §4 R4 |

Dettaglio completo: `documenti/rc52_18_RELEASE_NOTES_RC5.2.md` · `documenti/rc52_19_…` ·
`documenti/rc52_21_UNICO_COMANDO_COLLAUDO_MAC_INTEL_RC5.2.md` (anche il §6 con l'aggiornamento
operativo, **NON eseguibile ora**).

## Nota di stato

Nessun PASS audiovisivo è dichiarato; nessuna promozione in produzione; nessun aggiornamento
della baseline; nessuna chiamata a provider AI; nessuna attenuazione del QC; firma
istituzionale intatta. Prossimo passo obbligato: **collaudo Mac Intel** → **approvazione
audiovisiva del PO sul Reel duplicato** → solo allora il comando unico di aggiornamento
operativo (separato, con backup verificato e rollback pronto).
