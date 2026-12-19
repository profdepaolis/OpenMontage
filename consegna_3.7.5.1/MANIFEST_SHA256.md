# MANIFEST SHA-256 — consegna 3.7.5.1

Sviluppo dell'importazione tipografica sulla baseline **3.7.5 verificata su Mac Intel**
(tag `v3.7.5-mac-intel-baseline`, motore `96ab6d5`) · motore di questa consegna: commit
`4472e69` · ramo `arena/36db4987-openmontage`.

Le impronte qui sotto sono quelle dei file **di questa cartella**. Il commit del motore è
fisso di proposito: un manifest che cita il proprio commit cambierebbe ogni volta che lo si
rigenera, e non sarebbe più verificabile.

Per verificare, dalla cartella `consegna_3.7.5.1`:

```
shasum -a 256 -c <(grep -v '^#' MANIFEST_SHA256.md | grep -v '^$' | grep -v '^```')
```

I file elencati: 32.

```
d0b3db9c743892c503dd84b2a6e47c009f47e7fc42b53eb60996cbd5090e4e4d  ./00_LEGGIMI.md
70dbf1ea2c790dc83e91521594971ac006ebc82f6590ebc3187acb03a568ad6f  ./01_esito.md
63b43d4e3975de8f7b504c982ce8b5b97dd924cd0f65fadcea6d28dcbb78caaf  ./02_importazione_e_precedenze.md
d85b119eae474162c4a8e694cb1e3074dccf7cb28d93f9f4f362fde8b35daf92  ./03_contrasto_e_trasparenza.md
8d4661c2ea3c45701af98a355b71f960875ba7dd57dbc520659ddb49ac7c3c69  ./04_collaudo_32_prove.md
e19cb68479030c367fd1da780aaa3a225df733fa75bb95d2bb3dd58ff78f2eb9  ./05_evidenze_e_misure.md
c20496d4b9101c58f67ca463ff6eda37185bd32905ba7244f5f329235eb13276  ./06_suite_e_limiti.md
137c5036411361ccaa581c6e64fc6b6c683d39abcae70961e2a623660fd87396  ./07_SPEC_CHATGPT_3.7.5.1.md
7a5ecbc88df5e0632d477bdbb32c360de061b17b435b5958a5f9b659e751170e  ./08_COLLAUDO_SUL_MAC.md
a4f38bfa55348cf3df04e6e6e57c228cd514105fcd3fc541457494040e67b27c  ./09_PACCHETTO_DI_AGGIORNAMENTO_3.7.5.1.md
be3f899eb9aa507fcd7476cbf8529ce4841d72eb62f4e520424c5bab62209ded  ./10_PROTOCOLLO_COLLAUDO_REALE.md
24c40280734e65b198a4c5e8ad9568f097554c64002b46813271a0deb93f7151  ./11_TEASER02_E_PROGETTI_ESISTENTI.md
35ddfe393e633a5d027dacefb14bb8f718672277d07a42752dd43c2e8f83de18  ./KORA_3.7.5.1_aggiornamento_macOS_Intel.zip
05d66be144522bd9bbb49f4b755448177729ea5e3ce18b7b62fa76ac07566a9c  ./KORA_3.7.5.1_aggiornamento_macOS_Intel.zip.sha256
bf5a6f9a3290cbf09f8c3daa73bb079e932f2548a539ff268b384fd557104728  ./LINK_DRIVE.md
267d8595e50188b0991ef2c9477340b6164a67f68f1329c430b2fdd1534875e0  ./SPEC_JSON_3.7.5.1.md
8f38060b2e5ef3de8861ecaafd41549fc9117e2269f14c6c23d67a820675d2b6  ./aggiorna_kora_3.7.5.1.sh
08bcbd6a285a117e7ad0421a78cc91786abb7d1f40120992248d1f1b0b373608  ./evidenze/collaudo_3751.json
d3a1b4676644b611c7c1e55a3650561075bea5478b339aba7cba9d80d48e4e89  ./evidenze/collaudo_baseline_375.json
69788c5cb0a33ed02b990cf33612ab2e880f95093f2f659a0fb5e2016b5934ad  ./evidenze/fotografia_3751.json
da15aeb2d7f79349a4f49808f63886f81d4b0fe6b5a37586e962eacc147f3a0d  ./evidenze/pacchetto/applica_finta.log
7de12e9b6873b69f7d09ac40e9d1cec11d7963128216cd22aa833c812a030a83  ./evidenze/pacchetto/prova_finta_completa.txt
6b7953f565580224507e347635ee1674d795fdc1b0b39afd92f06021f0b5cd06  ./evidenze/pacchetto/rollback_finta.log
48139b36724b998b7312f9c260e2b07aa6fc93fec059d3287b1acba0ffc04a76  ./evidenze/pacchetto/suite_installata.log
6b3d14d1f177fc36a9bd97119f54eec52d67f4f571adcb6da8e454491a6ad7f5  ./evidenze/pacchetto/verifica_archivio.txt
22094296c480fa784c52a078ddef57608a3adb5c96a797b37451e1042b862fa8  ./evidenze/pacchetto/verifica_finta.log
f7105b2d24fdd4cf4b09c89eb86888c30d0a294caa7823d827b3448f3fe407b7  ./evidenze/scena2_bottom60_riferimento.png
6b166f5ec83b1c8c693335ba98cb643325a37da74a8f488cc07fe27bd8cf9692  ./evidenze/scena2_bottom73.png
a01331cb4efeb4fbfca814ee900c576b06651a421c6c5b0294a9efba7bba9832  ./evidenze/scena4_top80.png
ce8aba2a9d901961564d76990ed1f951cae1abff4341fd580c9bd1f8a04ad533  ./evidenze/suite_3751_head.log
46bf04f97122380f6a7c66ca4106ff648ac9a36bdcce3b1afe2e632624dc26bb  ./evidenze/suite_375_baseline.log
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  ./evidenze/suite_confronto_diff.txt
```
