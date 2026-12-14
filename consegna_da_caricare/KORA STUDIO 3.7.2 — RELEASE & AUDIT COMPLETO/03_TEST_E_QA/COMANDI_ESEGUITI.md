# COMANDI ESEGUITI

Ambiente: Linux (sandbox), Python 3.11.2, FFmpeg 9.0. **Nessun comando eseguito su macOS.**

## 1. Ambiente

```bash
pip install --break-system-packages -q pytest pytest-asyncio av imageio-ffmpeg -r kora_studio/requirements_kora.txt
```

`ffprobe` ufficiale **non scaricabile** in questa sandbox → shim locale in `/usr/local/bin/ffprobe`
basato su PyAV, che riproduce le chiamate usate dal codice. **Lo shim non è nella release** e ha già
causato un falso fallimento (vedi `ESITO_SUITE_E_NOTA_SHIM.md`).

## 2. Suite

```bash
cd /home/user/OpenMontage
python3 -m pytest tests/kora_studio -q
```

```bash
python3 -m pytest tests/kora_studio/test_v372_typography_studio.py -q   # 14
python3 -m pytest tests/kora_studio/test_v371_contrast_signature.py -q  # 31
python3 -m pytest tests/kora_studio/test_v370_screen_texts.py -q        # 13
```

## 3. Collaudo end-to-end

```bash
python3 tools/collaudo_372.py --cartella /tmp/coll372full5   # 30 PASS
python3 tools/collaudo_372.py --senza-render                # 14 PASS, 3 non collaudati
```

> `collaudo_372.py` scrive **sempre** il report in `consegna_372/`, anche con `--cartella`: dopo una
> prova parziale va ripristinato (`git checkout -- consegna_372/collaudo_372_report.json`).

## 4. QA sul file esportato

```bash
python3 -c "
from pathlib import Path
from kora_studio.agents import qa_finale
import json
print(json.dumps(qa_finale.verifica_output(Path('consegna_372/prj_a9b30ccbb4_reel.mp4')), ensure_ascii=False)[:400])
"
```

## 5. Controlli statici

```bash
python3 -m py_compile kora_studio/agents/typography.py kora_studio/agents/typography_studio.py \
  kora_studio/agents/text_contrast.py kora_studio/agents/qa_finale.py tools/collaudo_372.py
bash -n 08_INSTALLAZIONE_MACOS/aggiorna_kora_3.7.2.sh
```

## 6. Integrità

```bash
sha256sum kora_studio_3.7.2_src.zip kora_studio_3.7.2_codice_solo.zip
grep -rIE "sk-[A-Za-z0-9]{20,}|API_KEY=.+|BEGIN (RSA|OPENSSH) PRIVATE KEY" . || echo "nessuna credenziale"
```

## 7. Non eseguiti, e perché

| Comando | Perché no |
|---|---|
| `bash aggiorna_kora_3.7.2.sh` sul Mac | non c'è macOS; vietato installare sul Mac dell'utente durante l'audit (eseguito su installazione simulata) |
| `npm run build` / `tsc --noEmit` | nessun `node_modules` installato in questa sessione |
| sintesi della firma sonora | credenziali assenti e spesa non autorizzata |
| screenshot del pannello | nessun browser pilotabile |
