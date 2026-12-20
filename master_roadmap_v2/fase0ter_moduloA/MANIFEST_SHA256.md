# MANIFEST SHA-256 — fase0ter_moduloA

Fase 0-ter e Modulo A della release **3.7.5.3** (manutenzione e affidabilità) sulla
baseline 3.7.5.2 verificata su Mac Intel · motore di questa consegna: commit `bf808cd`
· ramo `arena/36db4987-openmontage`.

Le impronte qui sotto sono quelle dei file **di questa cartella**. Il commit del motore è
fisso di proposito: un manifest che cita il proprio commit cambierebbe ogni volta che lo
si rigenera, e non sarebbe più verificabile.

Verifica (la stessa espressione regolare con cui le righe sono state prodotte):

```
grep -E '^[0-9a-f]{64}  \./' MANIFEST_SHA256.md | shasum -a 256 -c
```

Righe valide attese: 9 · righe scritte: 9.

```
8261b0b3c3c35e4ddaee54f39bb70c7ca9f6f0b3b1861e812b43cb14f555ede1  ./00_LEGGIMI.md
fa5bca7dd8c19bfb7fa10623461be5518e15b21de42487d25437ca7549f70367  ./01_RAPPORTO_FASE_0_TER.md
dd06e578de8e600f4b4585e206d066b7829f33519c40695f4fb549db72a50a60  ./02_RAPPORTO_MODULO_A.md
3ee396d7714493500b4d69e3ce77f28c7f4d0a77e35f21d9c800f205db99f81d  ./03_MATRICE_REQUISITI_COLLAUDI.md
b5fd784773b0ea000e3b0ca46c12f960bfac5a4fc5114bb80190f3ae15c7f95b  ./04_CONFRONTO_PER_IDENTITA.md
bfb244040fb88caf7d550e7754987817dd3d6fbc27cf9c6c833613680ad821b5  ./05_ANOMALIE_RESIDUE.md
270afe7a02ee4d6cebd0ab80af71499e30086ce634e523e2349a56f8aff2a4ef  ./06_ADDENDUM_E_PROCEDURE.md
5ea45050d29d758125dba00a2c300c150619a77ebfcc0bed72611bcbb4eb8b94  ./evidenze/head_3.7.5.3.xml
99c2c3375c8e8bc01b57eb8434bfc439de824f9caa6e6353ad57ec6db9b5ad1d  ./evidenze/pre_a68ac49.xml
```
