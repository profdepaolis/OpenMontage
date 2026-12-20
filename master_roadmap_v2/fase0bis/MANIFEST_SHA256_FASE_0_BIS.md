# FASE 0-bis — Manifest SHA-256

**Documento**: verifica · **Data**: 20 dicembre 2026
**Commit**: `434fac8` (codice e collaudi) · `3578595` (documenti ed evidenze) · branch `arena/36db4987-openmontage`
**Base**: `19e57fc` (Fase 0 consegnata) · **Baseline**: `c84ee02`

Verifica, dalla radice del repository:

```bash
grep -E '^[0-9a-f]{64}  \./' MANIFEST_SHA256_FASE_0_BIS.md | shasum -a 256 -c
```

I percorsi sono relativi alla radice del repository e iniziano con `./`. Questo file non può
contenere il proprio hash: la sua integrità si verifica ricreando l'elenco con i comandi
indicati in fondo.

**Nota.** I documenti della Fase 0 sono inclusi qui perché in questa consegna sono stati
corretti (data e piano Mac). Il deposito su Drive della Fase 0 **non** viene riscritto: le
impronte della versione depositata restano nel `MANIFEST_SHA256_FASE_0.md` di quella cartella,
con la nota che le collega a questa.

---

## Codice dei contratti — kora_studio/core/

```
bd02100d08ca44748acb41b901299887721dcf7b2f75c9bde8c0649c4eb2ebbc  ./kora_studio/core/__init__.py
3eee92e027f761597a7333cb62901555a363feb3b62f832cbb22bcea49739058  ./kora_studio/core/elemento_testo.py
4aed59929402cee060d69ab36307a7b5eef48915189a9bcdd46b39518fe78472  ./kora_studio/core/firma_resolver.py
a1e9c3bc1b1086c1c77363eaad7f27a81528419fa9f9273f9fae56e931b21a44  ./kora_studio/core/impronte.py
456e7158f703240a733ba2f5f4186b0b55a14de7031fa1aea1ef39b8691732e8  ./kora_studio/core/manifest_export.py
94b0ef3eedea519453ff0ebed87f2ea22f01e63da206c181f9edc363323ff5a1  ./kora_studio/core/timeline.py
```

## Percorso utente e adattatore — agents / api / frontend

```
26efead49f21ae7ac33fac68df5d5f4345d4261e7d4e5e5026940d3372899690  ./kora_studio/agents/sonic_signature.py
7a22db831acca53444406e95745be3fe2ad10c11f6d7d7d0e3e7696ccb8d4319  ./kora_studio/api/app.py
b1c96672ed2ebe5f0bdd2b539b834277203a66200fa98578246801ceaff0c962  ./kora_studio/frontend/src/components/VoiceDirectorPanel.tsx
```

## Collaudi di accettazione Fase 0-bis

```
aa2bba030fce68ebeb78862c82d1555d1a4bf16d69659f809828ca685fe66864  ./tests/kora_studio/test_fase0bis_v01.py
a9a9a4e021711aef16f5dacc75da8015537ca31a908f17f67ee3c6102531cc9e  ./tests/kora_studio/test_fase0bis_v02.py
ccfd33d74bd121bb93186d0fb3066d286d756f69a97f1c81a56bc1acbdca21b2  ./tests/kora_studio/test_fase0bis_v03.py
892e6f754272261672ab46087a4dcadaa97a770ce0f9574e695dc6d0ca8e045f  ./tests/kora_studio/test_fase0bis_v04.py
52c6fb58e670965e3fec038ad381b3d40957e72f65843582f05cfeeea0891d0a  ./tests/kora_studio/test_fase0bis_v05.py
c3d61290d345fb4a35ea6f9145e607212d61168f4bd052b9291cfaddf73c0de6  ./tests/kora_studio/test_fase0bis_v06.py
e2339ae11d13d88e05c9b660e63753908d3b12c9047b9702229a7af0795c2aed  ./tests/kora_studio/test_fase0bis_v07.py
8db1ce2675ed9f6f3b1cb5c53e580d124f1766f18de002e36caae5d8748967a6  ./tests/kora_studio/test_fase0bis_v08.py
53bf811143f75f0435f06d5b22003b61ae5a642eaaa8cc8d46998cf0e3af4d35  ./tests/kora_studio/test_fase0bis_v09.py
58f1327a7a3f715241bc5c40602826e342807838a702ce8ac8aaa1f1e003fffd  ./tests/kora_studio/test_fase0bis_v10.py
```

## Collaudo della Fase 0 modificato (dichiarato)

```
237083c1f459fceed96262bced0566f2ff23f532a34c452adbb93902050ef104  ./tests/kora_studio/test_fase0_elemento_testo.py
```

## Documenti della consegna 0-bis

```
5c56d5cdd2d1d9b6df3f6e6c0d4acbc91789b7419f6b5776b163b6f8638b020d  ./master_roadmap_v2/fase0bis/00_RAPPORTO_TECNICO_FASE_0_BIS.md
2135b1ebf9d4e07714b604eef6dd81928661ea7caa1e0e8f8ad4dfb2e1ce49e8  ./master_roadmap_v2/fase0bis/01_ELENCO_MODIFICHE.md
aee3149da99336d4be94f34b86ad79ccfd861173e693c379a92e46b283880efa  ./master_roadmap_v2/fase0bis/02_MATRICE_V01_V10.md
34d7f8b002f94a03bebd7bb0a4a2f018f9bfe495e81a43556028ed3e510efbfd  ./master_roadmap_v2/fase0bis/03_RISULTATI_E_CONFRONTI.md
aac5a04f1bdc1740235ee99b06f314f69d3a3933abdf6914cd51550a17921985  ./master_roadmap_v2/fase0bis/04_REGISTRO_RESIDUI_E_RICHIESTE.md
6e8616335656548f902f92f3ef497e1e7e48c940c4c4c0986fd08721f2d21657  ./master_roadmap_v2/fase0bis/05_PIANO_COLLAUDO_MAC_SENZA_SWITCH.md
e77b56871a5622f267d86e474c96498a1a2ff9eebbaf2d0956477881822c338d  ./master_roadmap_v2/fase0bis/06_INTEGRITA_FIRMA_E_ASSET.md
```

## Evidenze (JUnit XML e confronto)

```
f2c7d87214b6d6be1f76d5e267f7c0204e46fb4ee521ebb7737bcab571e6ffa0  ./master_roadmap_v2/fase0bis/evidenze/junit_pre_accettazione.xml
f7ca3acd40cd063f2b6857cec2daed0430d53b6ea4abf326de396137ddc9aff2  ./master_roadmap_v2/fase0bis/evidenze/junit_head_accettazione.xml
97e4f7447c238e1d87bbc155be7ad8d80952b5c71ad200b6884e41202c7b678b  ./master_roadmap_v2/fase0bis/evidenze/junit_pre_suite.xml
f7ccf803a48e4c6bd17300e63dcb4428084d318b46a79a07725c8fbde1b9fcda  ./master_roadmap_v2/fase0bis/evidenze/junit_head_suite.xml
1e1f78b16e25139ee70d7e00bc67c8b727289877fbd0aa430ab71e5e69724e87  ./master_roadmap_v2/fase0bis/evidenze/confronto_per_identita.md
```

## Documenti della Fase 0 corretti in questa consegna

```
2ec186a9c947a379516a0e4c52cd86f2dbd9d4f6f85b90cf6aeefb1cd05222f1  ./master_roadmap_v2/fase0/00_RAPPORTO_TECNICO_FASE_0.md
2b44a537a29424a0648028d63b96e37eb70dd53e0fdafa4dfe28372bca58573c  ./master_roadmap_v2/fase0/01_ELENCO_MODIFICHE.md
96a88e3602563fd87ce76969f6fcba6e23738b7e2192c00ca0902f7af88bf26d  ./master_roadmap_v2/fase0/02_SPECIFICA_CONTRATTI.md
e1f025aa927ad47e31c4c0bca3e5ec25513301a27baf54b5e0357ab8ef718da7  ./master_roadmap_v2/fase0/03_MATRICE_REQUISITI_TEST.md
a301640d910003f376d5aa6461277f36c4a836ef03fff1c5a200fd0f8889732f  ./master_roadmap_v2/fase0/04_RISULTATI_COMPARATIVI.md
a79f364c46676d9fe733087d8e5ded9ec1a9ed305211c645c85190747b80485d  ./master_roadmap_v2/fase0/05_REGISTRO_ANOMALIE_RESIDUE.md
18cbe7b4f82cb425d71d1a23528b8deab37b27272f634dee87b95063adbe443e  ./master_roadmap_v2/fase0/06_PIANO_COLLAUDO_MAC_INTEL.md
07e73ac202da07dfb6a976ccbce7c82f8f43c34b402f6b371d297ba2bf369862  ./master_roadmap_v2/fase0/07_ROLLBACK.md
2918f8202575f3ad055a513bb1a1690aac8d4e979836906dc9b9c31e0075a384  ./master_roadmap_v2/fase0/LINK_DRIVE_FASE_0.md
0a5252dc8a4b1148ab044f7586948ed2bba44023b8ef011179d02c87e78817a0  ./master_roadmap_v2/fase0/MANIFEST_SHA256_FASE_0.md
```

---

## Come si rigenera questo elenco

```bash
cd <radice del repository>
{ for f in kora_studio/core/*.py kora_studio/agents/sonic_signature.py kora_studio/api/app.py \
    kora_studio/frontend/src/components/VoiceDirectorPanel.tsx \
    tests/kora_studio/test_fase0bis_v*.py tests/kora_studio/test_fase0_elemento_testo.py \
    master_roadmap_v2/fase0bis/*.md master_roadmap_v2/fase0bis/evidenze/* \
    master_roadmap_v2/fase0/[0-7]_*.md master_roadmap_v2/fase0/LINK_DRIVE_FASE_0.md \
    master_roadmap_v2/fase0/MANIFEST_SHA256_FASE_0.md; do
  [ "$(basename "$f")" = "MANIFEST_SHA256_FASE_0_BIS.md" ] && continue
  [ "$(basename "$f")" = "LINK_DRIVE_FASE_0_BIS.md" ] && continue
  printf '%s  ./%s\n' "$(shasum -a 256 "$f" | cut -d' ' -f1)" "$f"
done; } | shasum -a 256 -c
```

## Cosa questo manifest **non** copre

* i file non elencati (il resto del repository);
* il proprio hash e quello di `LINK_DRIVE_FASE_0_BIS.md` (contengono identificativi del
  deposito e si verificano leggendoli);
* gli asset sotto `kora_data` (non sono in Git: la loro integrità si verifica sul Mac, con il
  comando di sola lettura del documento 05);
* gli artefatti compilati del frontend (residuo R2).
