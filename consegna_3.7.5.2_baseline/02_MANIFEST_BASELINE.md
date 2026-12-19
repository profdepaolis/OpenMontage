# MANIFEST DELLA BASELINE 3.7.5.2

**KORA Studio — Mac Intel** · data di accettazione: 19 dicembre 2026

---

## 1. Identità

| Campo | Valore |
|---|---|
| Tag | `v3.7.5.2-mac-intel-baseline` (annotato, oggetto `672241d1…a785`) |
| Commit | `c84ee02424f214dd9df017ed6978bbf955545ee7` |
| Albero | `5b263b62a0f71b194efeed8d0a85813afac60137` |
| Ramo | `arena/36db4987-openmontage` |
| Baseline precedente, conservata | `v3.7.5-mac-intel-baseline` → `32b5aa3` |

Dettaglio e verifica: `01_COMMIT_STABILE.md`.

## 2. Pacchetto ufficiale collaudato

| Campo | Valore |
|---|---|
| Nome | `KORA_3.7.5.2_aggiornamento_macOS_Intel.zip` |
| Dimensione | 3 642 444 byte · 978 file + `SHA256SUMS` |
| SHA-256 | `a7be0ea8f0fcb0175850fa0cd6026ad5d273692e9ecf3f29d572b5f719218d20` |
| Installer | `aggiorna_kora_3.7.5.2.sh` · 65 377 byte |
| Firma istituzionale | `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` |
| MP4 collaudato | `f566f9c9d166e809ebbe79ed94dc67c0b4b99d8e36214954236974cfa6fd0597` |

Il pacchetto **non** è stato ricostruito per questa baseline: è lo stesso del
collaudo. Riferimenti Drive: `03_RIFERIMENTI_PACCHETTO.md`.

## 3. Documenti di questo fascicolo

Impronte SHA-256 dei file **di questa cartella**:

```
3599710756330e853a3399c477a09cbc2792ad65d019efb24ac56d916c29282b  ./00_VERBALE_ACCETTAZIONE.md
85d4dffaba002b90ac6727d06f4f5d031a3d20fd322f50b8161088f673958984  ./01_COMMIT_STABILE.md
241bdf0f4d8c121add07da6707837da7483a8aed4652212ebb2c270ab0aec806  ./03_RIFERIMENTI_PACCHETTO.md
9b5210aa57086a3ea7ad604456726592ebb5000f16b87079932db4127d9564ec  ./04_PROCEDURA_RIPRISTINO.md
b126bf754140c78458f04d8231e7cd152b2196fc585aa30e895ee443811f5db6  ./05_REGISTRO_ANOMALIE_RESIDUE.md
9e184e1d4a72157d50db0e7667f2de160b74881467b16e9e114142477ff08b4f  ./06_BACKUP_MAC.md
49fdc6f2e552674849fca8567274d370c39f1816a0ab9824968f97f547bb95d3  ./07_PROPOSTA_3.8.0_SONIC_SIGNATURE_STUDIO.md
```

Nota: il manifest non elenca sé stesso (sarebbe un'impronta che modifica il file
che la contiene) né `LINK_DRIVE.md`, generato dopo il deposito.

Verifica, dalla cartella di questo fascicolo:

```bash
grep -E '^[0-9a-f]{64}  \./' 02_MANIFEST_BASELINE.md | shasum -a 256 -c
```

## 4. Codice accettato — impronte di riferimento

SHA-256 del **contenuto al tag** (non del file di lavoro):

```
77bf4cf24b446e391754c87af31f07d7e12d8c2dadbce40cdf6836e01d01ebbb  VERSIONE
331940d4a0723fb0fe9b4dabf628bcbdc3dfa4388829e13ba9bf9a2f22889fd3  kora_studio/agents/firma.py
91d77b1a29c51e33e01d3e6b74f99bfb6b0e0c3670df47aaa554120dd8db8332  kora_studio/agents/signature_library.py
fe2b4098932af01f3f0d72948d948b76c21d0d41537a911a713e64a5fef547c7  kora_studio/agents/mixer.py
500dc0eedf16946dbf2025be5a333a40d43bd487a25c2481f9cf2e839eaf7e61  kora_studio/api/app.py
b89775e0b56aa04a740efc9eb7c55c5cc27718332c024ca29c78674bc8714b04  kora_studio/frontend/src/components/MixerPanel.tsx
cfb279fc064fc958313f5d87761730c5bf4c1dec9a6931b79c6a447f4addbc8f  kora_studio/frontend/out/index.html
de78badc63d8c9363e9cf5f5b4f9ff3cfd9ec4b75d226603ee0c46204fb75e0d  aggiorna_kora_3.7.5.2.sh
```

Verifica, da un clone del repository:

```bash
git checkout v3.7.5.2-mac-intel-baseline
git rev-parse HEAD                            # c84ee02424f214dd9df017ed6978bbf955545ee7
shasum -a 256 kora_studio/agents/firma.py     # 331940d4a0723fb0…
shasum -a 256 kora_studio/api/app.py          # 500dc0eedf16946d…
```

## 5. Strumento di consolidamento del backup

```
2daa92aa85e6f4bfdb1bf1053c7a1c8f7c520adb7789267c5df1910de798fb37  tools/baseline_3752/consolida_backup_3752.sh
```

Uso e output atteso: `06_BACKUP_MAC.md`. Non fa parte del tag né del pacchetto:
è uno strumento operativo, in sola lettura sull'installazione.

## 6. Allineamento pacchetto ↔ commit

| Esito | File |
|---|---|
| Identici | 962 |
| Fuori confronto (documenti propri del pacchetto) | 16 |
| Escluso e dichiarato (`tsconfig.tsbuildinfo`, cache di compilazione) | 1 |
| **Totale file nel pacchetto** | **979** |

Nessun file del pacchetto è estraneo al commit; nessuna modifica post-collaudo è
entrata nel tag. Dettaglio in `01_COMMIT_STABILE.md` §3.
