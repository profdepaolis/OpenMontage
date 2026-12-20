# MANIFEST SHA-256 — addendum_rc

Fase 0-ter e Modulo A della release **3.7.5.3** (manutenzione e affidabilità) sulla
baseline 3.7.5.2 verificata su Mac Intel · motore di questa consegna: commit `374123c`
· ramo `arena/36db4987-openmontage`.

Le impronte qui sotto sono quelle dei file **di questa cartella**. Il commit del motore è
fisso di proposito: un manifest che cita il proprio commit cambierebbe ogni volta che lo
si rigenera, e non sarebbe più verificabile.

Verifica (la stessa espressione regolare con cui le righe sono state prodotte):

```
grep -E '^[0-9a-f]{64}  \./' MANIFEST_SHA256.md | shasum -a 256 -c
```

Righe valide attese: 12 · righe scritte: 12.

```
b824f920161690423bda3439d48dff665a44f912acdd9a77c4e8be065716a6b8  ./07_ADDENDUM_CORRETTIVO_RC.md
e72e86d4889cd1e077555f128a7a74557e030f765c966dc350b96d2d622b5a33  ./evidenze/confronto_finale.md
059e1dd9672e74b66ce6592fe9ff86912b7e9215e9fc6a80af5064f9ab957350  ./evidenze/head_definitivo_finale.xml
cc358f0b7fb7906e4c21e5a70b2dc245d4db22677cff6855006b1c35cdb8ec71  ./evidenze/isolamento_test_stato.md
1f5a4dcd696447f30e0bbea5561a0be6c9acfc2f43a63d1e27fd0196ba6f63f7  ./evidenze/pre_a68ac49_finale.xml
16d4046ea45b1eff0ac72432769d8165cdf8bb9dd967a0d38b5217e7c568328f  ./evidenze/prova_copia_isolata/applica.log
a455193063e04ce5a96fdb28fcf58251540a80f69135bba7cff0ce12a53717d4  ./evidenze/prova_copia_isolata/applica_senza_porta.log
a6c30f5eccdd1dd1c7967d404aabb25354d5e479faa98b2c6b21561fe032c37a  ./evidenze/prova_copia_isolata/prova.json
df58bfe053b3e874716b0e5afbcfc432cb6eb821e2f4b232f9d92e01b8c9f770  ./evidenze/prova_copia_isolata/prova.log
226aef451d1fe2095fdb137ebefbf4d0e7f0e305444cde2af827f3a7861bad1c  ./evidenze/prova_copia_isolata/rollback.log
9bac2af355780c8071c3124bf596ef76ec101eef79afa96ae797f14791471a56  ./evidenze/verifica_pacchetto_originale.json
5ce58636104fec48f00d8961616ee2fce739153287258f9abf27646e94e2f460  ./evidenze/verifica_pacchetto_rc2.json
```
