# MANIFEST SHA-256 — consegna 3.7.5

Baseline **3.7.5 verificata su Mac Intel** · tag `v3.7.5-mac-intel-baseline` ·
motore (codice `kora_studio/`): commit `96ab6d5` · ramo
`arena/36db4987-openmontage`.

Le impronte qui sotto sono quelle dei file **di questa cartella**. Il commit del
motore è fisso di proposito: un manifest che cita il proprio commit cambierebbe
ogni volta che lo si rigenera, e non sarebbe più verificabile.

Per verificare, dalla cartella `consegna_3.7.5`:

    sha256sum -c <(sed -n '/^```$/,/^```$/p' MANIFEST_SHA256.md | grep -v '^```')     # Linux
    shasum -a 256 -c <(sed -n '/^```$/,/^```$/p' MANIFEST_SHA256.md | grep -v '^```')  # macOS

(il primo blocco recintato del documento **sono** le impronte: è per questo che
qui sopra non ci sono altri blocchi).

(righe: hash, due spazi, percorso. Il manifest non elenca sé stesso: cambierebbe
ogni volta che lo si riscrive.)

```
379c32547e2dfed80a04248067f0e48df7a95ae1c5daa648d0379983480f5f82  ./00_LEGGIMI.md
99a545c7236bedfc6c0e010ccf9b52bbdb8e61fedee80125f94da0cc8ca29349  ./01_esito.md
772f5d6796307d453fc6298bcb0ea524d022bfa029915741b6569269f76c827b  ./02_piano.md
2478ec20a6055b0bd416c8847989beaabad4efde5325e4b30d63527e0e032754  ./03_migrazione.md
2dec3391f32462ad16980c375862382e8a3adcff9453a5d9b14eaedef4dc6eac  ./04_collaudo_32_prove.md
83118aac7e20cd7d3e87baa88a459eda927560552c29d2b860e4c8c622ca9939  ./05_misure.md
1c000d99aafc23d5bfe70a3b4139416aba4574e2b6813e8ce21eb39ea5435e5e  ./06_suite_e_limiti.md
f7234666f18c6d3f33ef979215bd8c45cffa10d3c794278ffbcf796ce1ea6dad  ./07_AGGIORNAMENTO_MAC_INTEL.md
8fac16e5a438bdce1d50da3ef88fa034c1e74bf4b097bb91c86c0ae97f24fa8a  ./08_COLLAUDO_REALE_MAC_INTEL.md
f14963e6d51f876c8bfc88f0d75c2c81564f1c29ac02c09efd365e9b8563e4e0  ./09_BASELINE_3.7.5_MAC_INTEL.md
8df8e2c7c17599cb8a2cb36156e39f57e860b4ec7df303d30ae965666cbdf223  ./10_AUDIT_IMPORTAZIONE_TIPOGRAFIA.md
5b149ecac4127364397f2160462861f523d3262ec4edd8665447d2721803480d  ./KORA_3.7.5_aggiornamento_macOS_Intel.zip
2df15f04a18cb45bf2d6e126b0c7bba073d3433262952c25054fa41426171a99  ./KORA_3.7.5_aggiornamento_macOS_Intel.zip.sha256
4e9fbbc93a62e38d21c6630d3fcba26568f49683ce6f337bb4d2450a9cf027c5  ./LINK_DRIVE.md
e288687484cd2ad4a2c08d15e100a2015c1315c92b13a15799d1ae7cddf6b7b5  ./aggiorna_kora_3.7.5.sh
a21cb113d56743c5463017ae0feedf605a5d8aa3688f80b21eae9fbc1992532e  ./evidenze/fotogrammi/anteprima_540_t06.png
1b6e68862b330a74f1782938ed6f87a7c03da32a7f9fb68c2c23649ef7bbb406  ./evidenze/fotogrammi/produzione_t12.png
61f6298ce653a3a1fd2750fdf237021b2b59fa6ee670b5ca0f49c7ae05df1f57  ./evidenze/fotogrammi/produzione_ultimo.png
b29b6a61e5452c1ef1beefc78b939ccb87e0940d65f2b920e6a7216ff233adfb  ./evidenze/json/collaudo_3743_su_375.json
ec517b57f90f29afb966912ee1620fc25dd8ffaa6c540a181e979ba26ea61420  ./evidenze/json/collaudo_375_su_3743.json
6c3c07432bede655103bf2fdf7fc9cc14743a099e408519361ba0ec0daecfb6f  ./evidenze/json/collaudo_375_su_375.json
738367863f405d53e4a303758db86e1d3c13390e0c3deeab4dec1522f46e8a4a  ./evidenze/json/diagnosi_import_teaser01_ufficiale.json
7cfea77fa332a06e77cc8219b6c9f7a9c644003994f95b0ab2ee53a4bcf436b8  ./evidenze/json/diagnosi_import_teaser02_blocco_scena.json
737649e21d3239cac62d6c3db1abf5f9f83ab2261fa45595453ab94278c01bfa  ./evidenze/json/diagnosi_import_teaser02_contratto.json
b01903978e4bdc284cef67b63e7a41dfdfc98bf7520eba3bba8ed36af99812fd  ./evidenze/json/diagnosi_import_tipografia.txt
a3a1f6aa49b059f5c9632bacba268d864174a2b5d230b57e802c34695f79ab07  ./evidenze/json/matrice_originale_375.json
cf191693091110f7561aa7955e9ba47708b20d6a3c97e2e714531a4ad9131970  ./evidenze/json/misure_anteprima_375.json
fa1f2155f18e4dc459b8b6568d5b788dc8e49989eb12a33427cea226952091f3  ./evidenze/json/misure_anteprima_540_375.json
39450eff5316266b23f21d301d7a7418172978a18fffa50ed9b3536ced76f11c  ./evidenze/json/misure_dissolvenza_375.json
781c933874a4f7fadfc4a66f9bb9ee23bfeb2636be6b4f4ea8219fd0b12aa703  ./evidenze/json/precedenza_livelli.txt
e7e428ae487d4187cc9dd8a0bafc64df3d224a6c7db91135827719e1c514c7e1  ./evidenze/json/rehearsal_aggiornamento_375.txt
a039307a179836651271e27210b74300e4bcccc3c1d9771d87f3ca1d2329c169  ./evidenze/json/rehearsal_cli_375.txt
1d654d4308c31b7e8b952bfb2854dbe1e00f14fe74b10a4de9f03c5de217bd99  ./evidenze/json/suite_375.log
0f9fe36dc33cf585f5ab53307c1abbeb8d0b3719353d4c836b24f6cdab953f97  ./evidenze/json/suite_confronto.json
ec8205f82687e5a47520d0b5465a8c61e06e2a26b0df7d0bb564ba9fb3c677d9  ./evidenze/riproduzione/teaser02_blocco_scena.json
1864ab342f32590af5daa1513bbbf69f27d4874ef8b6319c79ca302ebb8e8434  ./evidenze/riproduzione/teaser02_contratto.json
7e2bf687204ce8c14e142729d3d52aaa53f36e4370078558a1475f12a86f3032  ./evidenze/strumenti/collaudo_375.py
d85afccfed5c212fcab1f44c162aed0e71ba5c7ee95be72f43937ce93d8a73f2  ./evidenze/strumenti/misura_dissolvenza_375.py
c1fa3601978e87d22931bf2cdcb19989026968ecc33e1845c89a7dcf7c832a88  ./evidenze/strumenti/misura_fotogrammi_375.py
b0847b5784704ba7de958637fd698af945a160f9fefdd0a68175ae708886bac9  ./evidenze_375.zip
339e1887ca49d31cd86f9df1730dc8c746684a36c0c2524e1d8bd20b62408124  ./pacchetto_3.7.5.zip
```
