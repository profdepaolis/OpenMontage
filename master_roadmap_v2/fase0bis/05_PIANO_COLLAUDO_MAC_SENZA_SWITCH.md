# FASE 0-bis — Piano di collaudo sul Mac Intel (senza switch Git, senza comandi distruttivi)

**Documento**: 05 di 07 · **Data**: 20 dicembre 2026
**Vincoli del PO recepiti**: nessuna installazione o aggiornamento sull'installazione in uso;
collaudo su **copia isolata e separata**; nessuno switch di branch nell'installazione in uso;
nessun comando distruttivo e nessuna cancellazione automatica.

---

## 0. Regola generale

Il collaudo **non** si esegue dentro l'installazione che il PO usa. Si esegue in una copia
separata, con un interprete separato. Nell'installazione in uso non si esegue **nessun**
comando `git`: né `checkout`, né `switch`, né `reset`, né `clean`.

---

## 1. Ambiente di riferimento (misurato, non stimato)

| Voce | Valore |
|---|---|
| macOS | **15.8.1** (Sequoia) |
| Architettura | x86_64 (Intel) |
| Python | 3.12.10 |
| FFmpeg | 8.0.1-tessus |
| Node | presente, usato solo dalla suite esistente (95 collaudi d'ambiente) |

La relazione della Fase 0 riportava «19 novembre 2026» e «macOS 10.15»: entrambe le
indicazioni sono errate e sono state corrette in questa consegna (vedi documento 06).

---

## 2. Preparazione della copia isolata

Tutti i comandi sono **non distruttivi**: non cancellano nulla, non spostano l'installazione,
non toccano `kora_data` originale.

```bash
# 0. percorsi (adattare solo la prima riga alla propria installazione)
INSTALLAZIONE="$HOME/KORA"                    # cartella dell'installazione in uso
COPIA="$HOME/KORA_collaudo_0bis"              # copia isolata, separata

# 1. copia separata dell'installazione (ditto conserva i permessi; nessuna cancellazione)
ditto "$INSTALLAZIONE" "$COPIA"

# 2. interprete separato, dentro la copia (il repository sta in <installazione>/openmontage)
cd "$COPIA/openmontage"
python3 -m venv .venv_collaudo
.venv_collaudo/bin/python -m pip install --upgrade pip
.venv_collaudo/bin/python -m pip install -r requirements.txt -r requirements-dev.txt
```

Nota: `requirements*.txt` sono quelli già presenti nel repository. **Nessuna dipendenza
nuova** è stata introdotta dalla Fase 0-bis; l'installazione serve solo a ricreare
l'ambiente della copia.

---

## 3. Collaudo fuori dalla copia (sorgente puro, nessun dato reale)

```bash
cd "$COPIA/openmontage"
.venv_collaudo/bin/python -m pytest tests/kora_studio/test_fase0_*.py \
    tests/kora_studio/test_fase0bis_v*.py -q -p no:cacheprovider
```

Atteso: **165 PASS, 0 FAIL, 0 ERROR, 0 SKIP** (94 collaudi Fase 0 + 71 di Fase 0-bis).

I collaudi della firma usano **fixture sintetiche** in `tmp_path`: nessuno legge l'asset
istituzionale vero, nessuno chiama servizi a consumo. Se il collaudo viene eseguito su una
macchina con la firma reale, l'hash `d7d6ebae…52b2` non viene comunque ricalcolato.

---

## 4. Prova dell'integrità della firma reale (sola lettura)

Sulla copia, **solo lettura**, nessuna scrittura e nessuna rigenerazione:

```bash
shasum -a 256 "$COPIA/kora_data/brand/sonic_signature/kora_sonic_signature."*
```

Atteso: `d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2`.

Lo stesso comando va eseguito **prima** e **dopo** il collaudo: i due valori devono
coincidere, e devono coincidere con quello dell'installazione in uso (letto, non toccato).

---

## 5. Collaudo del percorso utente sulla copia (facoltativo, su richiesta del PO)

Solo se il PO lo autorizza, e solo **dentro la copia**:

```bash
cd "$COPIA/openmontage"
.venv_collaudo/bin/python -m uvicorn kora_studio.api.app:create_app --factory --port 8771
```

Poi, nel pannello della copia:

1. **Identità sonora** → una variante → «Approva»: deve comparire
   «Variante … approvata in libreria», e l'asset ufficiale deve restare lo stesso
   (confronto SHA-256 prima/dopo).
2. **Progetti** → aprire un Reel **della copia** e verificare che nulla cambi di aspetto:
   la Fase 0-bis non ricabla i consumatori (residuo R1).
3. Nessuna generazione TTS: il pulsante di sintesi non va usato in collaudo.

---

## 6. Cosa non si fa (elenco esplicito)

* nessun `git checkout`, `git switch`, `git reset`, `git clean` nella copia **né** nell'installazione;
* nessun `rm -rf`, nessuna cancellazione di asset, cache o progetti;
* nessuna rigenerazione della firma, nessuna chiamata Cartesia/ElevenLabs;
* nessuna migrazione del database, nessun tocco a `prj_5a32d5e07a`, `prj_4775e0f274`, `prj_0614530f2c`;
* nessun aggiornamento dell'installazione in uso: la copia si elimina **solo** con decisione
  esplicita del PO (e comunque mai da questi comandi).

---

## 7. Restituzione

Il collaudo restituisce tre cose: l'output di `pytest` (con `--junitxml` in una cartella a
scelta del PO), i due `shasum` della firma (prima/dopo) e l'eventuale elenco dei punti in cui
il comportamento reale diverge da quello atteso. Nessun file viene caricato automaticamente.
