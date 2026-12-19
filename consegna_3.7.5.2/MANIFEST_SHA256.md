# MANIFEST SHA-256 — consegna 3.7.5.2

Correzione della firma sonora (decisione canonica a tre stati, comando per progetto,
libreria predisposta) sulla baseline **3.7.5 verificata su Mac Intel**
(tag `v3.7.5-mac-intel-baseline`, motore `96ab6d5`) · motore di questa consegna: commit
`c423926` · ramo `arena/36db4987-openmontage`.

Le impronte qui sotto sono quelle dei file **di questa cartella**. Il commit del motore è
fisso di proposito: un manifest che cita il proprio commit cambierebbe ogni volta che lo si
rigenera, e non sarebbe più verificabile.

Per verificare, dalla cartella `consegna_3.7.5.2`:

```
shasum -a 256 -c <(grep -E '^[0-9a-f]64  ' MANIFEST_SHA256.md)
```

I file elencati: 18.

```
cd38858ba6992680cfdcc7405365674fe5ad970e059b0bdaeb7946ebb3284a6d  ./00_LEGGIMI.md
c687eab148dc268099acd6b97358a0c650f8bb1514b00589ec2f1c9596fa38a6  ./01_RELAZIONE_TECNICA.md
8e639f0b8ea5171c48272d78097932a23d8885803b5b89afd9b605dc7ed462d0  ./02_MATRICE_COLLAUDI.md
6cc8c3883b5cc4c54586d1f5427f3f61e071b185421224f7a26d27f6f4da5d40  ./04_GUIDA_MAC_TEASER02.md
412a2270ff5052667c8099de9a104bbf42dfd0456a9384cab4c82439a3e173b0  ./05_INSTALLER_E_ROLLBACK.md
a7be0ea8f0fcb0175850fa0cd6026ad5d273692e9ecf3f29d572b5f719218d20  ./KORA_3.7.5.2_aggiornamento_macOS_Intel.zip
54f1f67d61da624b319e4909f7c9ce30847d5c2e482ad6788037269e9968fe80  ./KORA_3.7.5.2_aggiornamento_macOS_Intel.zip.sha256
a48812a978e4de421b21289506aa3379c3d59766aca41bb3a2b923f801504b46  ./LINK_DRIVE.md
156ce8d16294f975746330f750ec8024ceea3585b124b4db9db60fee1bd80389  ./SPEC_JSON_3.7.5.2.md
de78badc63d8c9363e9cf5f5b4f9ff3cfd9ec4b75d226603ee0c46204fb75e0d  ./aggiorna_kora_3.7.5.2.sh
d50d9efca649527eabe395e2ed285c49af4ad4538a153fa868d221070afd9251  ./evidenze/attiva_firma_dry_run.txt
d7287ef2031cb84468c244ad5e443febdbf14f186d18e35c854c71b5f3b9cb0a  ./evidenze/collaudo_firma.json
0e4d33432a53cfb67ff190549ddc9fb7311ea4ca58ae0adcb29e22113907abb6  ./evidenze/collaudo_firma.txt
2d8c24e604b42de391497107280f3cf723cde58fc25cfdb2b2513887a9d3ba78  ./evidenze/diagnosi_demo.json
27c385e2606b58716ea2320da4a50fd9ecdbcb5c893e9f7fd5dea6fcae1cf727  ./evidenze/diagnosi_demo.txt
74cc63bc567664d190d8ef4c98c3eec8eeb4e23d724f3a1f27f335d43b2e8dfb  ./evidenze/git_3.7.5.2.txt
35e0f02d369491dfcf93a3b80f517ec1e86ae97713282b1b8e96ebbf451766fa  ./evidenze/suite_completa_3752.txt
c0593ffc76fe16d528fe37742f4c63d442c1ad374d73ce7f1a4f24f623db2324  ./evidenze/suite_v3752_firma.txt
```
