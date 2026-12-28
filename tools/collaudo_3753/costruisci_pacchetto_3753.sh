#!/usr/bin/env bash
# Costruisce il pacchetto di AGGIORNAMENTO 3.7.5.3 per macOS Intel.
#
#   bash tools/collaudo_3753/costruisci_pacchetto_3753.sh [/destinazione]
#
# Produce, nella destinazione (default: <repo>/consegna_3.7.5.3):
#   aggiorna_kora_3.7.5.3.sh                        lo script, da solo (per il Drive)
#   KORA_3.7.5.3_aggiornamento_macOS_Intel.zip      il pacchetto completo
#   KORA_3.7.5.3_aggiornamento_macOS_Intel.zip.sha256
#
# Dentro lo zip, prefisso KORA_3.7.5.3_aggiornamento_macOS_Intel/:
#   app/          il codice da mettere al posto del vecchio: interfaccia compilata,
#                 test (tests/kora_studio), strumenti di collaudo (3752 e 3753)
#   collaudo/     collaudo dell'installazione, diagnosi, confronto esplicito, fixture
#   documenti/    la documentazione della consegna
#   VERSIONE      3.7.5.3
#   SHA256SUMS    impronte di ogni file del pacchetto
#   MANIFEST_SHA256.md  lo stesso elenco nella forma verificabile con la regex (A.8)
set -uo pipefail

RADICE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST="${1:-$RADICE/consegna_3.7.5.3}"
mkdir -p "$DEST"
DEST="$(cd "$DEST" && pwd)"   # assoluto: il pacchetto si costruisce in una tmp dir
# il nome si può cambiare (es. «_rc2» per la ricostruzione dell'addendum correttivo)
NOME="${KORA_PACCHETTO:-KORA_3.7.5.3_aggiornamento_macOS_Intel}"
LAVORO="$(mktemp -d "${TMPDIR:-/tmp}/pkg3753.XXXXXX")"
PKG="$LAVORO/$NOME"

sha256() { if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'; else sha256sum "$1" | awk '{print $1}'; fi; }

echo "pacchetto: $NOME"
mkdir -p "$PKG/app" "$PKG/collaudo/fixtures" "$PKG/documenti"

# --- 1. codice da installare -------------------------------------------------
# niente dati, niente .venv, niente node_modules; il frontend compilato (out/) viaggia
( cd "$RADICE" && tar -cf - \
    --exclude='__pycache__' --exclude='*.pyc' --exclude='.pytest_cache' \
    --exclude='kora_studio/frontend/node_modules' --exclude='kora_studio/frontend/.next' \
    --exclude='*.map' \
    kora_studio lib tools pipeline_defs schemas skills styles tests \
    start.sh setup.sh verifica.sh requirements.txt requirements-dev.txt README.md \
  2>/dev/null ) | tar -xf - -C "$PKG/app"

# A01 — fixture JSON reali referenziate dalla suite di regressione distribuita
for fixture in KORA_Teaser_01_Il_Vento_v2.json KORA_Teaser_01_Il_Vento_v2_FOTO.json esempio_reel_scuola_vela.json; do
  [ -f "$RADICE/docs/$fixture" ] && mkdir -p "$PKG/app/docs" && cp "$RADICE/docs/$fixture" "$PKG/app/docs/$fixture"
done
find "$PKG/app" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
find "$PKG/app" -name '*.pyc' -delete 2>/dev/null || true
echo "file di codice: $(find "$PKG/app" -type f | wc -l | tr -d ' ')"

# --- 2. collaudo e fixture ----------------------------------------------------
for f in collaudo_installazione_3752.py collaudo_firma_3752.py diagnosi_firma_3752.py \
         attiva_firma_progetto.py diagnosi_progetti_tipografia.py; do
  cp "$RADICE/tools/collaudo_3752/$f" "$PKG/collaudo/"
done
cp "$RADICE/tools/collaudo_3753/diagnosi_progetti_tipografia.py" "$PKG/collaudo/"
cp "$RADICE/tools/collaudo_3753/confronta_rapporti.py" "$PKG/collaudo/"
cp "$RADICE/tools/collaudo_3753/aggiorna_manifest.py" "$PKG/collaudo/"
# addendum correttivo RC: verifica del pacchetto e prova della copia isolata
cp "$RADICE/tools/collaudo_3753/verifica_pacchetto.py" "$PKG/collaudo/"
cp "$RADICE/tools/collaudo_3753/prova_copia_isolata_3753.sh" "$PKG/collaudo/"
# RC3 (MAC-01, MAC-02): i due livelli del collaudo firma e l'attesa esplicita
for f in collaudo_firma_3753.py collaudo_asset_autentico_3753.py collaudo_installazione_3753.py; do
  cp "$RADICE/tools/collaudo_3753/$f" "$PKG/collaudo/"
done
# RC5 — il collaudo cumulativo (una fase, un comando) viaggia nel pacchetto
cp "$RADICE/tools/collaudo_3753/collaudo_cumulativo_3753.sh" "$PKG/collaudo/"
cp "$RADICE/tools/collaudo_3753/collaudo_render_3753.py" "$PKG/collaudo/"
cp "$RADICE/tools/collaudo_3753/confronta_junit.py" "$PKG/collaudo/"
# RC5.1 — gli strumenti dell'addendum correttivo
for strumento in percorsi_3753.py sessione_collaudo_3753.py ambiente_python_3753.py \
                 collaudo_render_reale_3753.py collaudo_isolamento_3753.sh; do
  [ -f "$RADICE/tools/collaudo_3753/$strumento" ] && cp "$RADICE/tools/collaudo_3753/$strumento" "$PKG/collaudo/"
done
# RC5.2 — gli strumenti che separano prodotto, collaudo e ambiente
for strumento in verifica_bash32_3753.py analisi_stadi_3753.py firma_diagnostica_3753.py \
                 rilocalizza_3753.py rete_chiusa_3753.py; do
  [ -f "$RADICE/tools/collaudo_3753/$strumento" ] && cp "$RADICE/tools/collaudo_3753/$strumento" "$PKG/collaudo/"
done
# RC5.2 — il comando unico del collaudo Mac Intel va in collaudo/ accanto agli altri
[ -f "$RADICE/tools/collaudo_3753/collaudo_mac_intel_rc52.sh" ] \
  && cp "$RADICE/tools/collaudo_3753/collaudo_mac_intel_rc52.sh" "$PKG/collaudo/" \
  && chmod +x "$PKG/collaudo/collaudo_mac_intel_rc52.sh"
# C08/C10 — il collaudo definitivo (BACKUP-INTERNO, 11 macrofasi, PID/log/exit code)
[ -f "$RADICE/tools/collaudo_3753/collaudo_definitivo_3753.sh" ] \
  && cp "$RADICE/tools/collaudo_3753/collaudo_definitivo_3753.sh" "$PKG/collaudo/" \
  && chmod +x "$PKG/collaudo/collaudo_definitivo_3753.sh"
# C08/C10 — launcher a doppio click per il Product Owner (accanto a VERSIONE)
[ -f "$RADICE/KORA_Collaudo_3753.command" ] \
  && cp "$RADICE/KORA_Collaudo_3753.command" "$PKG/KORA_Collaudo_3753.command" \
  && chmod +x "$PKG/KORA_Collaudo_3753.command"
# HOTFIX1 — risoluzione verificata dei binari FFmpeg/FFprobe (incluso dal collaudo)
[ -f "$RADICE/tools/collaudo_3753/risolvi_binari_3753.sh" ] \
  && cp "$RADICE/tools/collaudo_3753/risolvi_binari_3753.sh" "$PKG/collaudo/" \
  && chmod +x "$PKG/collaudo/risolvi_binari_3753.sh"
chmod +x "$PKG/collaudo/verifica_bash32_3753.py" "$PKG/collaudo/analisi_stadi_3753.py" \
         "$PKG/collaudo/firma_diagnostica_3753.py" "$PKG/collaudo/rilocalizza_3753.py" 2>/dev/null

chmod +x "$PKG/collaudo/prova_copia_isolata_3753.sh" "$PKG/collaudo/collaudo_cumulativo_3753.sh" \
         "$PKG/collaudo/collaudo_isolamento_3753.sh" "$PKG/collaudo/percorsi_3753.py" \
         "$PKG/collaudo/sessione_collaudo_3753.py" "$PKG/collaudo/ambiente_python_3753.py" \
         "$PKG/collaudo/collaudo_render_reale_3753.py" 2>/dev/null
chmod +x "$PKG/collaudo/attiva_firma_progetto.py" "$PKG/collaudo/collaudo_firma_3752.py" \
         "$PKG/collaudo/collaudo_firma_3753.py" "$PKG/collaudo/collaudo_asset_autentico_3753.py" \
         "$PKG/collaudo/collaudo_installazione_3753.py"
cp "$RADICE/tests/kora_studio/fixtures/prj_5a32d5e07a_estratto.json" "$PKG/collaudo/fixtures/" 2>/dev/null || true
cp "$RADICE/assets/kora/logo/LOGO KORA.PNG" "$PKG/collaudo/fixtures/" 2>/dev/null || true

# Launcher per il Product Owner (doppio clic): start/stop/stato/backup senza terminale
if [ -d "$RADICE/launcher" ]; then
  cp -R "$RADICE/launcher" "$PKG/launcher"
  chmod 755 "$PKG/launcher/KORA Studio.command" 2>/dev/null || true
fi

# --- 2b. fixture test del verificatore pacchetto (da eseguire nel repository/estratto)
if [ -d "$RADICE/collaudo_tests" ]; then
  mkdir -p "$PKG/collaudo/fixture_tests"
  for t in "$RADICE"/collaudo_tests/test_*.py; do
    [ -f "$t" ] && cp "$t" "$PKG/collaudo/fixture_tests/$(basename "$t")"
  done
fi

cat >"$PKG/collaudo/LEGGIMI.txt" <<'TXT'
Collaudo dell'installazione KORA 3.7.5.3 — sola lettura.

Va eseguito con l'interprete dell'installazione, esplicitamente:

    "$HOME/Documents/Kora Studio Light/.venv/bin/python" \
        collaudo_installazione_3752.py \
        --cartella "$HOME/Documents/Kora Studio Light" \
        --fixtures ./fixtures --out collaudo.json

oppure, dalla cartella dell'installazione:

    bash aggiorna_kora_3.7.5.3.sh --verifica

Che cosa cambia nella 3.7.5.3 (Fase 0-ter + Modulo A):

* la firma si risolve in un punto solo (`core/firma_resolver.py`): mixer,
  director, piano di composizione, anteprima, render, QC e manifest usano
  quella risoluzione, con l'hash verificato e nessun ripiego silenzioso;
* lo strumento del Teaser monta una **firma di libreria**, non una copia
  dell'asset ufficiale: l'istituzionale non viene toccato;
* timeline, elementi testuali e impronte del core sono calcolati **dentro** il
  render e scritti in `manifest_core.json`;
* la diagnosi «prima» gira con il codice del pacchetto nuovo e dichiara sé
  stessa (`versione_diagnosi`, `strumento_sha256`);
* il confronto prima/dopo è per campo: identico · cambiato · non confrontabile;
* «da reimportare» vale solo se ci sono testi senza stile;
* i salvataggi identici non creano più revisioni, e il salvataggio dice cosa ha
  prodotto;
* il manifest della consegna si verifica con la stessa regex con cui è scritto.

diagnosi_progetti_tipografia.py (3753) è la diagnosi tipografica con la regola
esplicita; confronta_rapporti.py è il confronto per campo; aggiorna_manifest.py
scrive e verifica il manifest senza filtri improvvisati.

Addendum correttivo RC (documento 07):

    python verifica_pacchetto.py --zip ../KORA_3.7.5.3_aggiornamento_macOS_Intel.zip

verifica manifest interno, SHA256SUMS e corrispondenza al commit dichiarato;

    bash prova_copia_isolata_3753.sh --zip ../KORA_3.7.5.3_aggiornamento_macOS_Intel.zip

prova, su una copia finta, la non interferenza con la porta 8020, l'applicazione
con --no-avvio sulla porta 8021 e il rollback verificato byte per byte. Nessuna
delle due tocca l'installazione in uso.

RC3 — firma sonora, due livelli (MAC-01):

    python collaudo_firma_3753.py --cartella "<installazione>" --out livelloA.json

livello A: le diciannove prove del 3.7.5.2 su fixture sintetica, con la costante
attesa sostituita SOLO in memoria e SOLO nel processo di prova (il codice di
produzione non cambia), e ripristino verificato alla fine;

    python collaudo_asset_autentico_3753.py --cartella "<installazione>" \
        --out livelloB.json

livello B: l'MP3 approvato della copia d'installazione, su copia byte-identica,
con SHA-256 prima e dopo, senza distribuirlo e senza caricarlo da nessuna parte.
Se l'asset non c'è, dichiara NOT_TESTED ed esce con 2: non è un PASS.

    python collaudo_installazione_3753.py --versione-attesa 3.7.5.3 \
        --cartella "<installazione>" --fixtures ./fixtures --out collaudo.json

MAC-02: l'attesa di versione viene dal parametro o dal VERSIONE del pacchetto,
mai dall'installazione verificata; tutti i controlli del 3.7.5.2 restano.

Codici di uscita dei tre strumenti: 0 PASS · 2 PASS con WARN (o NOT_TESTED) · 1 FAIL.
TXT
cat >>"$PKG/collaudo/LEGGIMI.txt" <<'RC52TXT'

RC5.2 — UNICO comando di collaudo Mac Intel:

    bash collaudo_mac_intel_rc52.sh --zip ~/Downloads/KORA_3.7.5.3_aggiornamento_macOS_Intel_RC5.2_HOTFIX1.zip

Verifica il pacchetto e i prerequisiti (macOS Intel, Python 3.12.10, FFmpeg/FFprobe
8.0.1, disco), sigilla l'installazione operativa (SHA-256 dell'albero + firma
d7d6ebae…52b2) e la riverifica a fine collaudo, crea la copia isolata (porta 8021,
Home dedicata, rete chiusa, credenziali escluse), installa SOLO sulla copia,
esegue la suite completa, duplica prj_0614530f2c, esegue il render reale dalla
pipeline normale dell'app, l'analisi indipendente per stadi, l'export del pacchetto
Reel, il rollback nell'ambiente isolato, e infine apre il Reel per l'approvazione
audiovisiva del Product Owner. L'installazione operativa NON viene mai toccata.
HOTFIX1 (RC5.2) — risolvi_binari_3753.sh, incluso dal comando unico:
il collaudo non confronta piu' le versioni con stringhe secche. I binari
FFmpeg/FFprobe vengono selezionati in automatico: prima quelli di
<installazione>/.venv, poi il PATH, poi i percorsi noti; un candidato passa
solo se, risolti i collegamenti simbolici, e' Mach-O x86_64 (verificato con
`file`, oppure con `lipo -archs` su macOS) e la sua versione base e' 8.0.1
(8.0.1 / 8.0.1-tessus). Una build 7.1 (es. ~/.local/bin) non puo' prevalere.
Nessun controllo e' aggirato: --consenti-ffmpeg resta una scelta esplicita.
Istruzioni complete: documenti/rc52_21_UNICO_COMANDO_COLLAUDO_MAC_INTEL_RC5.2.md
(superseded per il validatore FFmpeg da documenti/rc52_22_HOTFIX1_VALIDATORE_FFMPEG_RC5.2.md)
RC52TXT

cat >>"$PKG/collaudo/LEGGIMI.txt" <<'RCTXT'

RELEASE CANDIDATE (2026-12-26) — KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate.zip

Correzioni rispetto a HOTFIX1 (solo strumenti e consegna; motore invariato):
il verificatore del pacchetto non va piu' in traceback fuori da un repository:
manifest+SHA256SUMS restano vincolanti; il confronto col commit e' dichiarato
NON_APPLICABILE se il repository non e' raggiungibile. Launcher per il Product
Owner in launcher/KORA Studio.command (Avvio/Arresto/Stato/Apri/Log/Backup).
Test fixture del verificatore in fixture_tests/ (Linux, non Mac Intel).
Leggere: documenti/rc52_23_RAPPORTO_VERIFICHE_RELEASE_CANDIDATE.md,
documenti/rc52_24_INDICE_BONIFICA_SSD.md, documenti/rc52_25_SPEC_JSON_3.7.5.3_RELEASE_CANDIDATE.md
RCTXT
cat >>"$PKG/collaudo/LEGGIMI.txt" <<'RC53TXT'

CONSOLIDATA (2026-12-26) — KORA_Studio_3.7.5.3_macOS_Intel_Release_Candidate_Consolidato.zip

Nasce dal collaudo tecnico reale sul Mac Intel (sessione
KORA_COLLAUDO_20261226T213106Z_9af926). Motore invariato; correzioni a
duplicazione, misura dei testi e collaudo:
la copia materializza i testi creativi (subtitles/ e preview/subtitles/) con
verifica byte per byte invece di chiedere la copia manuale; la misura dei
testi legge gli stessi elementi che il renderer disegna; il grafo richiesto
per tracciabilita' e' render_graph.json; l'asset firma si verifica per
SHA-256 d7d6ebae…52b2 dentro l'installazione; il collaudo esegue le sonde di
rete (rete_chiusa_3753.py --sonde) sulla copia e dichiara NOT_TESTED fuori
macOS; ogni macrofase mai raggiunta si registra come NOT_TESTED, mai come
PASS; gli avvisi del rollback si acquisiscono e si classificano. Nessun PASS
audiovisivo dichiarato dal deposito: lo dichiara solo il Product Owner.
Mac Intel reale: obbligatorio, non ancora superato · Linux: solo fixture.
Leggere: documenti/rc53_01_RAPPORTO_CONSOLIDAMENTO_RC_3.7.5.3.md
RC53TXT
cat >>"$PKG/collaudo/LEGGIMI.txt" <<'RC54TXT'

DEFINITIVO (2026-12-27) — collaudo con BACKUP-INTERNO, C08 del mandato C07-C10

Doppio click su KORA_Collaudo_3753.command nella radice del pacchetto, oppure
bash collaudo/collaudo_definitivo_3753.sh [ZIP]. Il comando verifica pacchetto,
prerequisiti e spazio sul volume BACKUP-INTERNO, sigilla la baseline 3.7.5.2,
seleziona una porta libera, crea l'ambiente isolato sotto BACKUP-INTERNO,
installa SOLO sulla copia, esegue la suite, duplica nativamente prj_0614530f2c,
renderizza realmente (1080x1920 · 25 fps · 625 fotogrammi · 25.0 s), valida
tecnicamente (render graph, manifest, QC, export bundle, revisioni), conserva
MP4/rapporti/log/checksum su BACKUP-INTERNO, esegue il rollback isolato e la
verifica finale della baseline, e infine apre il Reel per l'accettazione
audiovisiva del Product Owner. PID, log ed exit code reale persistenti;
nessuna cancellazione automatica. BACKUP-INTERNO non e' un backup
fisicamente indipendente. Dettagli: documenti/rc53_06_COMANDO_UNICO_DEFINITIVO_C08_3.7.5.3.md
RC54TXT

# --- 3. documenti, versione, script ------------------------------------------
# il documento che dichiara l'impronta dell'archivio resta fuori, come il .sha256
for f in "$RADICE"/master_roadmap_v2/fase0ter_moduloA/0[0-7]_*.md; do
  [ -f "$f" ] && cp "$f" "$PKG/documenti/"
done
# addendum correttivo RC: il documento vive nella sottocartella dell'addendum
[ -f "$RADICE/master_roadmap_v2/fase0ter_moduloA/addendum_rc/07_ADDENDUM_CORRETTIVO_RC.md" ] \
  && cp "$RADICE/master_roadmap_v2/fase0ter_moduloA/addendum_rc/07_ADDENDUM_CORRETTIVO_RC.md" "$PKG/documenti/"
# RC3: rapporto, matrice e procedure
for f in "$RADICE"/master_roadmap_v2/fase0ter_moduloA/rc3/[01][089]_*.md; do
  [ -f "$f" ] && cp "$f" "$PKG/documenti/rc3_$(basename "$f")"
done
# RC5: i documenti della release correttiva, con i loro numeri reali
for f in "$RADICE"/master_roadmap_v2/fase0ter_moduloA/rc5/[0-9][0-9]_*.md; do
  [ -f "$f" ] && cp "$f" "$PKG/documenti/rc5_$(basename "$f")"
done
# RC5.1: rapporto tecnico, istruzioni Mac e rollback esplicito
for f in "$RADICE"/master_roadmap_v2/fase0ter_moduloA/rc5_1/[0-9][0-9]_*.md; do
  [ -f "$f" ] && cp "$f" "$PKG/documenti/rc51_$(basename "$f")"
done
# RC5.2: cause radice, registro delle 18 anomalie, matrice, istruzioni, rollback
for f in "$RADICE"/master_roadmap_v2/fase0ter_moduloA/rc5_2/[0-9][0-9]_*.md; do
  [ -f "$f" ] && cp "$f" "$PKG/documenti/rc52_$(basename "$f")"
done
# 3.7.5.3-consolidato: rapporto, matrice di accettazione, unico comando
for f in "$RADICE"/master_roadmap_v2/fase0ter_moduloA/rc5_3/[0-9][0-9]_*.md; do
  [ -f "$f" ] && cp "$f" "$PKG/documenti/rc53_$(basename "$f")"
done
# RC5.2 — il pacchetto non si costruisce con script incompatibili con Bash 3.2
if [ -f "$RADICE/tools/collaudo_3753/verifica_bash32_3753.py" ]; then
  if ! python3 "$RADICE/tools/collaudo_3753/verifica_bash32_3753.py" --cartella "$PKG" >"$PKG/.bash32.txt" 2>&1; then
    cat "$PKG/.bash32.txt" >&2
    echo "script incompatibili con Bash 3.2: pacchetto non costruito" >&2
    exit 1
  fi
  rm -f "$PKG/.bash32.txt"
fi
printf '3.7.5.3\n' >"$PKG/VERSIONE"
cp "$RADICE/aggiorna_kora_3.7.5.3.sh" "$PKG/aggiorna_kora_3.7.5.3.sh"
chmod +x "$PKG/aggiorna_kora_3.7.5.3.sh"

# --- 4. impronte -------------------------------------------------------------
( cd "$PKG" && find . -type f ! -name SHA256SUMS ! -name MANIFEST_SHA256.md -print0 | sort -z | xargs -0 sha256sum >SHA256SUMS )
echo "file nel pacchetto: $(wc -l <"$PKG/SHA256SUMS" | tr -d ' ')"

# A.8 — il manifest si scrive con lo strumento, che rifiuta conteggi incoerenti
ATTESI="$(( $(wc -l <"$PKG/SHA256SUMS") + 1 ))"
"${PYTHON:-python3}" "$RADICE/tools/collaudo_3753/aggiorna_manifest.py" "$PKG" "$(git -C "$RADICE" rev-parse --short HEAD 2>/dev/null || echo n/d)" --attesi "$ATTESI" || {
  echo "manifest non scritto: conteggio incoerente" >&2
  exit 1
}

# --- 5. archivio -------------------------------------------------------------
mkdir -p "$DEST"
rm -f "$DEST/$NOME.zip" "$DEST/$NOME.zip.sha256"
( cd "$LAVORO" && zip -qry "$DEST/$NOME.zip" "$NOME" -x '*/__pycache__/*' )
cp "$RADICE/aggiorna_kora_3.7.5.3.sh" "$DEST/aggiorna_kora_3.7.5.3.sh"
chmod +x "$DEST/aggiorna_kora_3.7.5.3.sh"
( cd "$DEST" && sha256 "$NOME.zip" >"$NOME.zip.sha256" )
if ! grep -q " $NOME.zip$" "$DEST/$NOME.zip.sha256"; then
  printf '%s  %s\n' "$(sha256 "$DEST/$NOME.zip")" "$NOME.zip" >"$DEST/$NOME.zip.sha256"
fi

echo
echo "zip:    $DEST/$NOME.zip"
echo "sha256: $(sha256 "$DEST/$NOME.zip")"
echo "byte:   $(wc -c <"$DEST/$NOME.zip" | tr -d ' ')"
echo "script: $DEST/aggiorna_kora_3.7.5.3.sh"
echo "lavoro: $LAVORO (si può cancellare)"
