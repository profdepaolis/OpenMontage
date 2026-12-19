# MANIFEST SHA-256 — consegna 3.7.5.1

Sviluppo dell'importazione tipografica sulla baseline **3.7.5 verificata su Mac Intel**
(tag `v3.7.5-mac-intel-baseline`, motore `96ab6d5`) · motore di questa consegna: commit
`c3c8efa` · ramo `arena/36db4987-openmontage`.

Le impronte qui sotto sono quelle dei file **di questa cartella**. Il commit del motore è
fisso di proposito: un manifest che cita il proprio commit cambierebbe ogni volta che lo si
rigenera, e non sarebbe più verificabile.

Per verificare, dalla cartella `consegna_3.7.5.1`:

```
shasum -a 256 -c <(grep -v '^#' MANIFEST_SHA256.md | grep -v '^$' | grep -v '^```')
```

I file elencati: 19.

```
26506dea2ec8378afb2a7f96dc951d878ed6069c7cf355360794380ab2c68a08  ./00_LEGGIMI.md
70dbf1ea2c790dc83e91521594971ac006ebc82f6590ebc3187acb03a568ad6f  ./01_esito.md
63b43d4e3975de8f7b504c982ce8b5b97dd924cd0f65fadcea6d28dcbb78caaf  ./02_importazione_e_precedenze.md
d85b119eae474162c4a8e694cb1e3074dccf7cb28d93f9f4f362fde8b35daf92  ./03_contrasto_e_trasparenza.md
8d4661c2ea3c45701af98a355b71f960875ba7dd57dbc520659ddb49ac7c3c69  ./04_collaudo_32_prove.md
e19cb68479030c367fd1da780aaa3a225df733fa75bb95d2bb3dd58ff78f2eb9  ./05_evidenze_e_misure.md
c20496d4b9101c58f67ca463ff6eda37185bd32905ba7244f5f329235eb13276  ./06_suite_e_limiti.md
137c5036411361ccaa581c6e64fc6b6c683d39abcae70961e2a623660fd87396  ./07_SPEC_CHATGPT_3.7.5.1.md
7a5ecbc88df5e0632d477bdbb32c360de061b17b435b5958a5f9b659e751170e  ./08_COLLAUDO_SUL_MAC.md
d0ababe0e9acc7d5fec019dbab112e9e0dba7b0d41abc8a91c12cd8cc335c721  ./LINK_DRIVE.md
08bcbd6a285a117e7ad0421a78cc91786abb7d1f40120992248d1f1b0b373608  ./evidenze/collaudo_3751.json
d3a1b4676644b611c7c1e55a3650561075bea5478b339aba7cba9d80d48e4e89  ./evidenze/collaudo_baseline_375.json
69788c5cb0a33ed02b990cf33612ab2e880f95093f2f659a0fb5e2016b5934ad  ./evidenze/fotografia_3751.json
f7105b2d24fdd4cf4b09c89eb86888c30d0a294caa7823d827b3448f3fe407b7  ./evidenze/scena2_bottom60_riferimento.png
6b166f5ec83b1c8c693335ba98cb643325a37da74a8f488cc07fe27bd8cf9692  ./evidenze/scena2_bottom73.png
a01331cb4efeb4fbfca814ee900c576b06651a421c6c5b0294a9efba7bba9832  ./evidenze/scena4_top80.png
ce8aba2a9d901961564d76990ed1f951cae1abff4341fd580c9bd1f8a04ad533  ./evidenze/suite_3751_head.log
46bf04f97122380f6a7c66ca4106ff648ac9a36bdcce3b1afe2e632624dc26bb  ./evidenze/suite_375_baseline.log
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  ./evidenze/suite_confronto_diff.txt
```
