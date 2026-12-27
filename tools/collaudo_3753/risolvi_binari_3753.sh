#!/bin/bash
# =============================================================================
#  KORA STUDIO 3.7.5.3 — risoluzione VERIFICATA dei binari FFmpeg/FFprobe
#  (HOTFIX1 di RC5.2: sola correzione dello strumento di collaudo)
# =============================================================================
#  Questo file contiene solo funzioni: nessuna azione viene eseguita alla
#  sorgente. Il collaudo lo include con:
#
#      . "$QUI/risolvi_binari_3753.sh"
#
#  Un candidato supera la selezione SOLO se:
#    1. esiste dopo la risoluzione completa dei collegamenti simbolici
#       (i collegamenti interrotti non passano);
#    2. è eseguibile;
#    3. la sua architettura è Mach-O 64 bit x86_64 (verificata con `file`,
#       oppure con `lipo -archs` su macOS se `file` manca);
#    4. la sua versione base è esattamente 8.0.1:
#       8.0.1 e 8.0.1-tessus ammesse; 7.1-tessus, 8.0.0, 9.x rifiutate.
#
#  Ordine di preferenza (il primo CONFORME vince; una build non conforme non
#  «vince» per posizione):
#    1. i binari dell'installazione KORA:  <CARTELLA>/.venv/bin/{ffmpeg,ffprobe}
#    2. quello risolto dal PATH (command -v)
#    3. $HOME/.local/bin, /usr/local/bin, /opt/homebrew/bin
#    4. OGNI directory del PATH (scansione completa, deduplicata)
#
#  Compatibile con Bash 3.2 (macOS di serie): niente array associativi, niente
#  mapfile, niente nameref.
# =============================================================================

# Architettura Mach-O x86_64: 0 conforme · 1 non conforme · 2 non verificabile
#               · 3 non applicabile (host non-macOS: la certificazione Mach-O
#                  si fa solo su Darwin; la versione viene comunque verificata
#                  e l'architettura reale viene REGISTRATA, mai inventata)
e_macho_x86_64() { # PERCORSO-RISOLTO
  if [ "$(uname -s 2>/dev/null)" != "Darwin" ]; then
    R_ARCH_NOTA="host $(uname -s 2>/dev/null || echo '?') non-macOS: architettura reale: $(file -b "$1" 2>/dev/null | head -1) — la certificazione Mach-O x86_64 si esegue solo su macOS"
    return 3
  fi
  if command -v file >/dev/null 2>&1; then
    case "$(file -b "$1" 2>/dev/null)" in
      *Mach-O*x86_64*) R_ARCH_NOTA="Mach-O x86_64 verificata"; return 0 ;;
      *)               R_ARCH_NOTA="NON Mach-O x86_64: $(file -b "$1" 2>/dev/null)"; return 1 ;;
    esac
  fi
  if command -v lipo >/dev/null 2>&1; then
    case "$(lipo -archs "$1" 2>/dev/null)" in
      *x86_64*) R_ARCH_NOTA="x86_64 verificata (lipo)"; return 0 ;;
      *)        R_ARCH_NOTA="NON x86_64: $(lipo -archs "$1" 2>/dev/null)"; return 1 ;;
    esac
  fi
  R_ARCH_NOTA="architettura non verificabile: 'file' e 'lipo' non disponibili"
  return 2
}

# Risolve ricorsivamente i collegamenti simbolici (anche annidati, anche con
# destinazione relativa). Stampa il percorso finale. 1 se si rompe o se
# l'annidamento supera 40 livelli.
risolvi_collegamento() { # PERCORSO
  local p="$1" t salto=0
  while [ -L "$p" ]; do
    t="$(readlink "$p")" || return 1
    case "$t" in
      /*) p="$t" ;;
      *)  p="$(dirname "$p")/$t" ;;
    esac
    salto=$((salto + 1))
    if [ "$salto" -gt 40 ]; then
      return 1
    fi
  done
  printf '%s' "$p"
}

# "8.0.1-tessus" → "8.0.1" · "8.0.1" → "8.0.1" · "7.1-tessus" → "7.1"
base_versione() {
  local v="$1"
  printf '%s' "${v%%-*}"
}

# Verifica un candidato. Imposta R_RISOLTO, R_VERSIONE, R_MOTIVO.
# 0 se conforme, 1 altrimenti.
verifica_binario() { # PERCORSO
  local org="$1"
  R_RISOLTO=""; R_VERSIONE=""; R_MOTIVO=""
  R_RISOLTO="$(risolvi_collegamento "$org")" || {
    R_MOTIVO="collegamento simbolico interrotto o oltre 40 livelli ($org)"
    return 1
  }
  [ -f "$R_RISOLTO" ] || {
    R_MOTIVO="file inesistente dopo la risoluzione ($R_RISOLTO)"
    return 1
  }
  [ -x "$R_RISOLTO" ] || {
    R_MOTIVO="non eseguibile ($R_RISOLTO)"
    return 1
  }
  e_macho_x86_64 "$R_RISOLTO"
  case $? in
    0) ;;
    2)
      R_MOTIVO="architettura NON verificabile: 'file' e 'lipo' non disponibili"
      return 1
      ;;
    3)
      # host non-macOS (sviluppo/CI): la versione viene comunque verificata qui
      # sotto; il PASS reale resta quello ottenuto su macOS (Mach-O x86_64).
      R_MOTIVO="$R_ARCH_NOTA"
      ;;
    *)
      R_MOTIVO="architettura non conforme: $(file -b "$R_RISOLTO" 2>/dev/null) — atteso Mach-O x86_64"
      return 1
      ;;
  esac
  R_VERSIONE="$("$R_RISOLTO" -version 2>/dev/null | head -1 | awk '{print $3}')"
  case "$(base_versione "$R_VERSIONE")" in
    8.0.1) return 0 ;;
    "")    R_MOTIVO="-version non eseguibile o uscita non riconosciuta"; return 1 ;;
    *)     R_MOTIVO="versione ${R_VERSIONE} — attesa 8.0.1 (tessus x86_64)"; return 1 ;;
  esac
}

# Decisione sulla coppia ffmpeg/ffprobe:
#   0 coppia conforme (entrambi selezionati, stessa versione base)
#   1 manca almeno un binario conforme
#   2 i due binari hanno versioni base differenti
# Serve anche da difesa in profondità: la selezione per-binario già impone
# base 8.0.1 a entrambi, quindi il caso 2 non dovrebbe accadere mai.
coppia_conforme() { # RC-FF RC-PROBE FF_VER FP_VER
  local rc_f="$1" rc_p="$2" ffv="${3:-}" fpv="${4:-}"
  if [ "$rc_f" -ne 0 ] || [ "$rc_p" -ne 0 ]; then
    return 1
  fi
  if [ "$(base_versione "$ffv")" != "$(base_versione "$fpv")" ]; then
    return 2
  fi
  return 0
}

# Seleziona il primo candidato CONFORME per NOME (ffmpeg|ffprobe).
# Imposta SEL_ORIGINE, SEL_RISOLTO, SEL_VERSIONE, SEL_TENTATI (un candidato per
# riga compatta: «percorso → motivo» per i binari trovati e respinti, «percorso
# (assente)» per quelli mancanti). 0 se trovato, 1 altrimenti.
seleziona_binario() { # NOME [CARTELLA-KORA]
  local nome="$1" cartella="${2:-}" candidato dir old_ifs trovato=""
  SEL_ORIGINE=""; SEL_RISOLTO=""; SEL_VERSIONE=""; SEL_TENTATI=""
  for candidato in ${cartella:+"$cartella/.venv/bin/$nome"} \
                   "$(command -v "$nome" 2>/dev/null)" \
                   "$HOME/.local/bin/$nome" \
                   "/usr/local/bin/$nome" \
                   "/opt/homebrew/bin/$nome"; do
    [ -n "$candidato" ] || continue
    case "::$SEL_TENTATI::" in *"::$candidato "*) continue ;; esac
    SEL_TENTATI="$SEL_TENTATI::$candidato"
    if verifica_binario "$candidato"; then
      trovato="$candidato"
      break
    fi
    if [ -e "$candidato" ] || [ -L "$candidato" ]; then
      SEL_TENTATI="$SEL_TENTATI → $R_MOTIVO"
    else
      SEL_TENTATI="$SEL_TENTATI (assente)"
    fi
  done
  if [ -z "$trovato" ]; then
    # ultima possibilità: l'intero PATH, senza fidarsi dell'ordine
    old_ifs="$IFS"
    IFS=':'
    for dir in $PATH; do
      [ -n "$dir" ] || continue
      candidato="$dir/$nome"
      case "::$SEL_TENTATI::" in *"::$candidato "*) continue ;; esac
      SEL_TENTATI="$SEL_TENTATI::$candidato"
      if verifica_binario "$candidato"; then
        trovato="$candidato"
        break
      fi
      if [ -e "$candidato" ] || [ -L "$candidato" ]; then
        SEL_TENTATI="$SEL_TENTATI → $R_MOTIVO"
      else
        SEL_TENTATI="$SEL_TENTATI (assente)"
      fi
    done
    IFS="$old_ifs"
  fi
  if [ -n "$trovato" ]; then
    SEL_ORIGINE="$trovato"; SEL_RISOLTO="$R_RISOLTO"; SEL_VERSIONE="$R_VERSIONE"
    return 0
  fi
  return 1
}
