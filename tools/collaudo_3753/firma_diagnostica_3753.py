#!/usr/bin/env python3
"""Diagnostica della firma istituzionale nel mix (RC5.2, A-RC51-03/04/05/15/16/17).

La firma è protetta: non si rigenera, non si sostituisce, non si ritocca. Il
collaudo della RC5.1 ha detto «firma non udibile» senza poter mostrare *dove*
la firma fosse e *quanto* suonasse, e senza distinguere tre cose diverse:

1. l'asset è quello istituzionale? (SHA-256 e durata);
2. il mix la contiene davvero, e in quale intervallo? (manifest o timeline);
3. in quell'intervallo si sente — cioè la sua forma d'onda c'è, a un livello
   confrontabile con la musica di sottofondo?

Solo la terza risponde alla domanda «firma udibile», e si misura con la
correlazione fra il segnale del mix e l'asset originale: se la firma è nel mix
il picco di correlazione è alto, se c'è soltanto musica resta basso.

Uso:
    python3 firma_diagnostica_3753.py --asset ASSET --mp4 MIX [--mix-json FILE] \\
        [--progetto-cartella DIR] [--out FILE] [--json]

Codici: 0 PASS · 1 FAIL · 2 prerequisiti mancanti (asset o mix assenti).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SHA_ISTITUZIONALE = "d7d6ebae185d64c80a28b2bcfa0963357f98cb5e616d3a1e37da6e59a59852b2"
DURATA_ISTITUZIONALE = 2.586
TESTO_ISTITUZIONALE = "Kora. The Art of Being."
TOLLERANZA_DURATA = 0.08
SOGLIA_CORRELAZIONE = 0.35
SOGLIA_SNR_DB = -10.0
SOGLIA_DIFFERENZA_LIVELLO_DB = 12.0
PROTOCOLLO = "kora-firma-diagnostica/1"


def sha256(percorso: Path) -> str:
    impronta = hashlib.sha256()
    with open(percorso, "rb") as maniglia:
        for blocco in iter(lambda: maniglia.read(1 << 20), b""):
            impronta.update(blocco)
    return impronta.hexdigest()


def pcm(percorso: Path, inizio: float = 0.0, durata: float | None = None, frequenza: int = 16000):
    """PCM mono normalizzato di un file, oppure della finestra [inizio, inizio+durata).

    L'offset si applica **una volta sola**, sul tempo assoluto dei pacchetti: la
    finestra deve cadere dove il manifest dice che cade, altrimenti la firma si
    cerca nel posto sbagliato e il verdetto «non udibile» è falso.
    """
    import av
    import numpy as np

    pezzi = []
    avvio = 0
    with av.open(str(percorso)) as contenitore:
        flusso = next((s for s in contenitore.streams if s.type == "audio"), None)
        if flusso is None:
            return np.zeros(0, dtype="float32")
        risolutore = av.AudioResampler(format="flt", layout="mono", rate=frequenza)
        primo = True
        for fotogramma in contenitore.decode(flusso):
            if primo:
                if fotogramma.pts is not None:
                    avvio = int(round(float(fotogramma.pts * fotogramma.time_base) * frequenza))
                primo = False
            for convertito in risolutore.resample(fotogramma):
                pezzi.append(convertito.to_ndarray().reshape(-1))
        for convertito in risolutore.resample(None):
            pezzi.append(convertito.to_ndarray().reshape(-1))
    if not pezzi:
        return np.zeros(0, dtype="float32")
    dati = np.concatenate(pezzi).astype("float32")
    primo_campione = int(round(inizio * frequenza)) - avvio
    ultimo_campione = primo_campione + int(round(durata * frequenza)) if durata else dati.size
    return dati[max(0, primo_campione) : max(0, ultimo_campione)]


def durata_audio(percorso: Path) -> float:
    import av

    with av.open(str(percorso)) as contenitore:
        flusso = next((s for s in contenitore.streams if s.type == "audio"), None)
        if flusso is None:
            return 0.0
        if flusso.duration:
            return round(float(flusso.duration * flusso.time_base), 4)
        ultimo = 0.0
        for pacchetto in contenitore.demux(flusso):
            if pacchetto.pts is not None:
                ultimo = float(pacchetto.pts * pacchetto.time_base) + float(
                    (pacchetto.duration or 0) * pacchetto.time_base
                )
        return round(ultimo, 4)


def rms_db(segnale) -> float:
    import numpy as np

    if segnale.size == 0:
        return -120.0
    potenza = float(np.mean(np.square(segnale, dtype="float64")))
    return round(10.0 * np.log10(max(potenza, 1e-12)), 2)


def correlazione_locale(mix, firma) -> dict:
    """Quanto la firma si riconosce dentro il mix, e quanto emerge.

    Il ritardo si trova con la correlazione (FFT) su tutto il mix; poi la misura
    si fa **nella finestra allineata**, normalizzando sulla sola firma. Così il
    valore non dipende da quanto mix c'è intorno:

    * `rho` — coefficiente fra la finestra e la firma: ~1 se la finestra è la
      firma da sola, ~0 se è altro suono. Un fonico direbbe «la riconosco?»;
    * `snr_db` — quanto la firma emerge dal resto della finestra: positivo se
      domina, molto negativo se è sepolta sotto la musica.
    """
    import numpy as np

    if firma.size == 0 or mix.size < firma.size:
        return {"rho": 0.0, "ritardo": 0, "snr_db": -120.0, "guadagno": 0.0}
    lunghezza = 1 << int(np.ceil(np.log2(mix.size + firma.size)))
    prodotto = np.fft.rfft(mix, lunghezza) * np.conj(np.fft.rfft(firma, lunghezza))
    correlazione = np.fft.irfft(prodotto, lunghezza)[: mix.size - firma.size + 1]
    riferimento = float(np.dot(firma, firma))
    if riferimento <= 0:
        return {"rho": 0.0, "ritardo": 0, "snr_db": -120.0, "guadagno": 0.0}
    indice = int(np.argmax(np.abs(correlazione)))
    finestra = mix[indice : indice + firma.size]
    energia_finestra = float(np.linalg.norm(finestra))
    if energia_finestra <= 0:
        return {"rho": 0.0, "ritardo": indice, "snr_db": -120.0, "guadagno": 0.0}
    rho = float(np.dot(finestra, firma) / (energia_finestra * np.linalg.norm(firma)))
    guadagno = float(np.dot(finestra, firma) / riferimento)
    residuo = finestra - guadagno * firma
    energia_firma = float(np.dot(guadagno * firma, guadagno * firma))
    energia_residuo = float(np.dot(residuo, residuo))
    snr = 10.0 * np.log10(max(energia_firma, 1e-12) / max(energia_residuo, 1e-12))
    return {"rho": round(abs(rho), 4), "ritardo": indice, "snr_db": round(float(snr), 2),
            "guadagno": round(guadagno, 4)}


def _finestra_dal_manifest(percorso: Path) -> dict:
    if not percorso.is_file():
        return {}
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    for chiave in ("firma", "signature", "sigillo"):
        voce = dati.get(chiave)
        se_voce = voce if isinstance(voce, dict) else None
        if se_voce:
            inizio = se_voce.get("inizio") or se_voce.get("start") or se_voce.get("start_sec")
            fine = se_voce.get("fine") or se_voce.get("end") or se_voce.get("end_sec")
            if inizio is not None:
                return {"inizio": float(inizio), "fine": float(fine) if fine is not None else None,
                        "fonte": f"{percorso.name}:{chiave}"}
    tracce = dati.get("tracce") or dati.get("tracks") or []
    for traccia in tracce if isinstance(tracce, list) else []:
        if not isinstance(traccia, dict):
            continue
        nome = str(traccia.get("nome") or traccia.get("name") or traccia.get("tipo") or "").lower()
        if "firma" in nome or "signature" in nome:
            inizio = traccia.get("inizio") or traccia.get("start")
            fine = traccia.get("fine") or traccia.get("end")
            if inizio is not None:
                return {"inizio": float(inizio), "fine": float(fine) if fine is not None else None,
                        "fonte": f"{percorso.name}:tracce"}
    return {}


def _riferimenti_firma(cartella: Path) -> list[dict]:
    trovati: list[dict] = []
    if not cartella.is_dir():
        return trovati
    for percorso in cartella.rglob("*.json"):
        try:
            testo = percorso.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "firma" not in testo.lower():
            continue
        prova = {"file": str(percorso.relative_to(cartella))}
        for segno in ("/Users/", "/Volumes/", "/home/"):
            if segno in testo:
                prova["percorso_assoluto"] = segno
                break
        if "d7d6ebae" in testo.lower():
            prova["sha_atteso"] = True
        trovati.append(prova)
    return trovati


def main(argv: list[str] | None = None) -> int:
    analizzatore = argparse.ArgumentParser(description="Diagnostica firma istituzionale (RC5.2)")
    analizzatore.add_argument("--asset", required=True, help="asset della firma nell'installazione")
    analizzatore.add_argument("--mp4", default="", help="mix o video finale che dovrebbe contenerla")
    analizzatore.add_argument("--mix-json", default="")
    analizzatore.add_argument("--progetto-cartella", default="")
    analizzatore.add_argument("--out", default="")
    analizzatore.add_argument("--json", action="store_true")
    argomenti = analizzatore.parse_args(argv)

    esiti: list[dict] = []

    def aggiungi(stato: str, prova: str, dettaglio: str = "") -> None:
        esiti.append({"stato": stato, "prova": prova, "dettaglio": dettaglio})
        colore = {"PASS": "\033[32m", "FAIL": "\033[31m", "WARN": "\033[33m"}.get(stato, "\033[2m")
        print(f"  {colore}{stato}\033[0m {prova}{(' — ' + dettaglio) if dettaglio else ''}")

    rapporto: dict = {"protocollo": PROTOCOLLO, "asset": argomenti.asset, "mix": argomenti.mp4}

    # 1 · l'asset è quello istituzionale?
    asset = Path(argomenti.asset).expanduser()
    if not asset.is_file():
        aggiungi("NOT_TESTED", "Asset della firma", f"{asset} assente: la firma non è verificabile qui")
        return _scrivi(esiti, rapporto, argomenti, 2)
    impronta = sha256(asset)
    durata_asset = durata_audio(asset)
    rapporto.update({"asset_sha256": impronta, "asset_durata": durata_asset, "asset_byte": asset.stat().st_size})
    if impronta == SHA_ISTITUZIONALE:
        aggiungi("PASS", "Asset istituzionale intatto", f"SHA-256 {impronta[:16]}… · {durata_asset} s")
    else:
        aggiungi(
            "FAIL",
            "Asset non conforme all'istituzionale (A-RC51-03/15)",
            f"SHA-256 {impronta[:16]}… atteso {SHA_ISTITUZIONALE[:16]}… — vietato rigenerarlo: va ripristinato dal backup",
        )
    if abs(durata_asset - DURATA_ISTITUZIONALE) <= TOLLERANZA_DURATA:
        aggiungi("PASS", "Durata della firma", f"{durata_asset} s (attesa {DURATA_ISTITUZIONALE} s)")
    else:
        aggiungi("FAIL", "Durata della firma", f"{durata_asset} s, attesa {DURATA_ISTITUZIONALE} ±{TOLLERANZA_DURATA} s")

    # 2 · riferimenti operativi nel progetto
    if argomenti.progetto_cartella:
        cartella = Path(argomenti.progetto_cartella).expanduser()
        riferimenti = _riferimenti_firma(cartella)
        rapporto["riferimenti"] = riferimenti
        assoluti = [voce["file"] for voce in riferimenti if voce.get("percorso_assoluto")]
        aggiungi(
            "FAIL" if assoluti else "PASS",
            "Riferimenti della firma riallocati (A-RC51-03)",
            f"percorsi assoluti in {assoluti[:3]}" if assoluti else
            f"{len(riferimenti)} file citano la firma, nessun percorso dell'installazione originale",
        )

    # 3 · dov'è la firma nel mix?
    finestra = _finestra_dal_manifest(Path(argomenti.mix_json).expanduser()) if argomenti.mix_json else {}
    if not finestra and argomenti.progetto_cartella:
        for nome in ("audio_mix.json", "render_manifest.json", "manifest_core.json"):
            finestra = _finestra_dal_manifest(Path(argomenti.progetto_cartella).expanduser() / nome)
            if finestra:
                break
    rapporto["finestra"] = finestra
    if finestra:
        aggiungi("PASS", "Firma collocata nel mix (A-RC51-05)", f"da {finestra['inizio']} s · {finestra.get('fonte')}")
    else:
        aggiungi(
            "FAIL",
            "Diagnostica della firma incompleta (A-RC51-05)",
            "nessun manifest dichiara dove la firma è stata inserita: senza collocazione non si può dire «non udibile»",
        )

    # 4 · nel mix si sente?
    mix = Path(argomenti.mp4).expanduser() if argomenti.mp4 else None
    if not mix or not mix.is_file():
        aggiungi("NOT_TESTED", "Firma udibile (A-RC51-16)", "nessun mix da analizzare")
        return _scrivi(esiti, rapporto, argomenti, 2)

    durata_mix = durata_audio(mix)
    riferimento = pcm(asset)
    if finestra:
        inizio = max(0.0, float(finestra["inizio"]))
    else:
        inizio = max(0.0, durata_mix - durata_asset - 0.05)
    estratto = pcm(mix, inizio=inizio, durata=durata_asset + 0.35)
    misure = correlazione_locale(estratto, riferimento)
    picco, ritardo, snr = misure["rho"], misure["ritardo"], misure["snr_db"]
    livello_firma = rms_db(estratto)
    prima = pcm(mix, inizio=max(0.0, inizio - 1.0), durata=0.9)
    livello_contesto = rms_db(prima)
    differenza = round(livello_firma - livello_contesto, 2)
    rapporto.update(
        {
            "finestra_usata": round(inizio, 3),
            "correlazione": round(picco, 4),
            "ritardo_campioni": int(ritardo),
            "snr_firma_db": snr,
            "guadagno_firma": misure["guadagno"],
            "livello_finestra_db": livello_firma,
            "livello_contesto_db": livello_contesto,
            "differenza_db": differenza,
            "durata_mix": durata_mix,
        }
    )
    if picco >= SOGLIA_CORRELAZIONE and snr >= SOGLIA_SNR_DB:
        aggiungi(
            "PASS",
            "Firma udibile nel mix (A-RC51-16)",
            f"riconoscibile (rho {picco:.2f}) a {inizio + ritardo / 16000:.2f} s · "
            f"emerge dal resto di {snr:+.1f} dB · finestra {livello_firma} dB contro {livello_contesto} dB del contesto",
        )
    elif picco >= SOGLIA_CORRELAZIONE:
        aggiungi(
            "FAIL",
            "Firma presente ma sepolta (A-RC51-16)",
            f"rho {picco:.2f} ma {snr:+.1f} dB rispetto al resto della finestra "
            f"(soglia {SOGLIA_SNR_DB} dB): c'è, e non si sente",
        )
    else:
        aggiungi(
            "FAIL",
            "Firma non udibile (A-RC51-16)",
            f"rho {picco:.2f} < {SOGLIA_CORRELAZIONE} nella finestra "
            f"{inizio:.2f}–{inizio + durata_asset:.2f} s: la firma istituzionale non è nel mix",
        )

    # 5 · il payoff finale
    testo_finale = pcm(mix, inizio=max(0.0, durata_mix - 1.2), durata=1.0)
    rapporto["coda_db"] = rms_db(testo_finale)
    if rapporto["coda_db"] > -60:
        aggiungi(
            "PASS" if picco >= SOGLIA_CORRELAZIONE else "WARN",
            "Coda del mix popolata (A-RC51-17)",
            f"ultimi 1,2 s a {rapporto['coda_db']} dB — il payoff va comunque verificato sul fotogramma",
        )
    else:
        aggiungi("FAIL", "Coda del mix (A-RC51-17)", f"ultimi 1,2 s a {rapporto['coda_db']} dB: finale muto")

    codice = 1 if any(voce["stato"] == "FAIL" for voce in esiti) else 0
    return _scrivi(esiti, rapporto, argomenti, codice)


def _scrivi(esiti: list[dict], rapporto: dict, argomenti, codice: int) -> int:
    conteggi = {stato: sum(1 for voce in esiti if voce["stato"] == stato)
                for stato in ("PASS", "FAIL", "WARN", "NOT_TESTED")}
    rapporto.update({"conteggi": conteggi, "prove": esiti, "codice_uscita": codice})
    uscita = Path(argomenti.out).expanduser() if argomenti.out else Path("/tmp/kora_firma_diagnostica.json")
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(json.dumps(rapporto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if argomenti.json:
        print(json.dumps(rapporto, ensure_ascii=False, indent=2))
    print(f"\n  esiti: {conteggi}\n  rapporto: {uscita}")
    return codice


if __name__ == "__main__":
    sys.exit(main())
