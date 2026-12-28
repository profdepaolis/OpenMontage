# RAPPORTO M01 · FASE B — Clean Build riproducibile 3.7.5.3 (2026-12-28)

- **protocollo**: kora-rapporto-m01/1
- **mandato**: M01 (2026-12-28) — FASE B «clean build riproducibile»
- **commit sorgente**: `a288240` (FASE A, branch `arena/36db4987-openmontage`)
- **ambiente**: Linux x86_64 (sandbox) · **macOS Intel NON disponibile** in questa sessione
- **firma istituzionale**: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2` — **non toccata**

> **Nessuna accettazione è dichiarata in questo documento.** FASE B dimostra
> che il sorgente consolidato si ricostruisce da zero in ambiente pulito.
> L'accettazione è solo del Product Owner su Mac Intel (FASE C).

---

## 1. Procedura eseguita (esatti comandi, da zero)

```
rm -rf /tmp/cleanB && mkdir -p /tmp/cleanB/app
git -C /home/user/OpenMontage archive a288240 | tar -x -C /tmp/cleanB/app   # 3714 file, senza .git
python3 -m venv /tmp/cleanB/app/.venv
/tmp/cleanB/app/.venv/bin/pip install --upgrade pip
/tmp/cleanB/app/.venv/bin/pip install -r requirements.txt -r requirements-dev.txt imageio-ffmpeg av watchfiles
cd /tmp/cleanB/app/kora_studio/frontend && npm ci --no-audit --no-fund && npm run build
/tmp/cleanB/app/.venv/bin/python -m pytest tests/kora_studio -q -p no:cacheprovider --tb=line
```

Criteri di verifica FASE B (mandato):

1. **`import kora_studio`** → OK (`versione 3.7.5.3`);
2. **frontend compilato** → `npm run build` **exit 0**, bundle statico rigenerato;
3. **API/health** → `GET /api/health` risponde `200` con JSON `ok:true` (dettaglio §3);
4. **suite completa** → vedi §4;
5. **macOS Intel** → NON eseguita in questa sessione (vedi §5); obbligo FASE C.

## 2. Ambiente del clean build (misurato, non dichiarato)

| Voce | Valore |
|---|---|
| Commit sorgente | `a288240` (`git archive`, **senza `.git`** ⇒ riproduce il layout distribuito) |
| Interpreti | `python3` 3.11.2 (sandbox) · `node` v22.22.3 · `npm` (lockfile) |
| venv | da zero, in `/tmp/cleanB/app/.venv` (nessun `PYTHONPATH` di sessione) |
| Dipendenze (freeze, estratto) | `fastapi==0.169.1` · `uvicorn==0.58.0` · `pydantic==2.14.4` · `jsonschema==4.26.0` · `pillow==13.0.0` · `pytest==9.2.0` · `httpx==0.29.0` · `httpx2==2.18.3` · `av==18.1.1` · `imageio-ffmpeg==0.8.2` |
| Extra oltre ai requirements | `imageio-ffmpeg` (ffmpeg reale per i test; **non** tessus 8.0.1) · `av` (PyAV) · `watchfiles` |
| `ffmpeg` sul PATH (ambiente) | sì — `imageio-ffmpeg` v9 · **NON il tessus 8.0.1** |
| `ffprobe` sul PATH | **assente** — i test che lo richiedono saltano con motivo dichiarato (FASE A) |
| Node modules | `npm ci` riproducibile (56 pacchetti, `package-lock.json`) |
| Timing (con cache di sessione calda) | archive→venv→import **~24 s** (14:32:47→14:33:11) · `npm ci`+`build` **~47 s** (14:33:45→14:34:32) · suite ~20+ min (vedi §4) |

Nota di trasparenza: la cache `pip`/`npm` di sessione era calda; una build su
host freddo aggiunge i tempi di rete per wheel/tarball, non cambia il contenuto.

## 3. Health API — prova reale HTTP (non TestClient)

- Avvio: `uvicorn kora_studio.api.app:app --host 127.0.0.1 --port 8792` (venv del clean build);
- Richiesta: `GET http://127.0.0.1:8792/api/health` → **HTTP 200**, corpo JSON:

```json
{"ok": true, "app": "KORA STUDIO", "brand": "KORA Beach Club — Policoro",
 "payoff": "The Art of Being",
 "ffmpeg": "/usr/local/bin/ffmpeg", "ffprobe": null,
 "db_schema_version": 5,
 "python": {"version": "3.11.2", "venv_attivo": true,
            "executable": "/tmp/cleanB/app/.venv/bin/python3",
            "piattaforma": "Linux-6.1.158+-x86_64-with-glibc2.36"},
 "presets": ["KORA Cinematic Identity","KORA Experience","KORA Seasonal","KORA Editorial","KORA Custom"],
 "caption_styles": [ …6 voci, incluso hyperframes… ]}
```

- Processo terminato dopo la prova (porta 8792 liberata).

## 4. Suite completa nel clean build

Comando: `.venv/bin/python -m pytest tests/kora_studio -q -p no:cacheprovider --tb=line`
(radice del clean build, nessun `assets/` distribuito — gli asset reali vivono
nel repository e **non** nel pacchetto distribuito per scelta del PO).

**Esito misurato (2026-12-28, 22:26)**: **1132 PASS · 4 FAIL · 9 SKIP**
(`/tmp/cleanB/suite_faseB.txt`). I 4 FAIL sono **esattamente** quelli pre-esistenti
della baseline `2bd8dbc` (`test_ai_engine_v27::test_qc_counts_exact_frames_and_never_estimates`,
`test_rc3_mac::test_mac01_livello_b_harness_con_fixture`,
`test_v3742_tipografia_manuale` ×2). **Zero regressioni**, allo stesso modo del
repository dopo FASE A (4 preesistenti). La fluttuazione fase0
`test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`
**non** si è manifestata in questo run (⇒ fluttuazione reale, non deterministica:
presente in due suite intere del 28/12, assente in questo; passa 3/3 in isolamento).
Gli 8 skip dichiarati di FASE A + 1 (`test_percorsi_riconosce_il_repository`,
`.git` assente nel clean build) = 9.

Attese dichiarate (da FASE A, stesso layout senza `.git`):
`test_rc51_percorsi::test_percorsi_riconosce_il_repository` salta (`.git` assente);
i test che richiedono ffprobe saltano (assente qui); gli installer-behaviour girano
nel clean build (installer presente alla radice, `.git` assente, PATH con ffmpeg reale);
i 4 FAIL pre-esistenti (ai_engine_v27, rc3_mac, v3742 ×2) restano; la fluttuazione
`test_v374_revisioni_cestino::test_un_progetto_in_produzione_non_si_puo_cestinare`
va osservata: nelle due suite intere del 28/12 (repository ed estratto FASE A) è
risultata FAIL; 3/3 in isolamento.

## 5. Limiti dichiarati

1. **macOS Intel**: nessuna build/prova qui (né Mach-O, né tessus 8.0.1, né
   `sandbox-exec`); l'intero clean build è Linux. La riproducibilità sulla Mac
   è FASE C/D sul hardware del PO.
2. Il bundle `out/` del clean build differisce da quello committato **solo** per
   il build-id Next.js (§ confronto in FASE A); il contenuto dei chunk è identico.
   Il bundle committato resta quello del Consolidato (FASE A §4 A04).
3. `ffmpeg` usato qui è `imageio-ffmpeg`, **non** tessus 8.0.1: i test mediali qui
   non sostituiscono il collaudo tessus (FASE C).
4. `ffprobe` assente ⇒ i test che lo richiedono sono saltati con motivo dichiarato.
5. Suite nel clean build ≈ suite repository con skipif `.git` (test rc51); le
   fixture JSON reali (`docs/KORA_Teaser_01_Il_Vento_v2*.json`, `esempio_reel_scuola_vela.json`)
   sono **nel clean build** (committate nel repository) e verdi; gli asset di PO
   restano fuori dal pacchetto per scelta.
6. Questo rapporto **non** consegna nulla a valle e **non** dichiara la release.

## 6. Prerequisiti per FASE C (macOS Intel, con il PO)

1. scaricare/costruire il pacchetto dalla FASE D (o il Consolidato corrente) con
   verifica SHA-256 esterna;
2. montare BACKUP-INTERNO; `shasum -a 256 -c` sul pacchetto;
3. esecuzione delle **21 verifiche** end-to-end (`prj_0614530f2c`, duplicato
   `prj_4feebe32da`), inclusi: testi attivi attesi **5/5** (fix D1/D3 del
   Consolidato), `render_graph.json`, eseguibili ffmpeg/ffprobe tracciati,
   firma istituzionale **nel mix del duplicato** (rho ≥ 0.80 indicativo, asset
   `d7d6ebae…52b2` invariato), analisi per stadi 15+ PASS, macrofase 3 JUnit
   conservata, export `revisions.json`/`export_bundle.json` valutabili,
   rete-chiusa `sandbox-exec`, rollback con avvisi classificati, DB originale
   intatto;
4. **accettazione audiovisiva** solo dal PO (mai dichiarata da questo deposito);
5. esito registrato sul Drive ufficiale (FASE D).

**Nessun pacchetto intermedio viene consegnato.**
