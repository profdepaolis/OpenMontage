/**
 * KORA Studio 3.7.2-hotfix.3 — anteprime del Typography Studio, lato interfaccia.
 *
 * Tre regole, nient'altro:
 *
 * 1. **debounce**: mentre si trascina uno slider o si cambia scena non si parte a
 *    ogni pixel; si parte quando l'utente si ferma (~180 ms).
 * 2. **niente risposte vecchie**: ogni richiesta porta un numero progressivo; se
 *    nel frattempo ne è partita una più recente, la risposta che arriva tardi
 *    viene **scartata** e non sovrascrive l'anteprima buona.
 * 3. **l'ultima anteprima valida resta**: se una richiesta fallisce per un errore
 *    transitorio (`broken PNG`, `truncated`, rete), l'immagine precedente resta a
 *    schermo e si mostra un avviso; non si svuota il pannello.
 *
 * Non contiene JSX: è un modulo puro, usabile sia in React sia fuori.
 */

export type EsitoAnteprima =
  | { stato: "ok"; immagine: string; etichetta?: string }
  | { stato: "errore"; motivo: string }
  | { stato: "scartata" }
  | { stato: "annullata" };

export interface OpzioniAnteprime {
  /** indirizzo dell'endpoint, es. (id) => `/api/tipografia/${id}/anteprima` */
  url: (idProgetto: string) => string;
  /** attesa dopo l'ultima modifica prima di chiedere (ms), default 180 */
  debounceMs?: number;
  /** chiamata quando arriva un'anteprima valida (già scartate le obsolete) */
  onAnteprima?: (immagine: string, etichetta?: string) => void;
  /** chiamata su errore definitivo: motivo breve, da mostrare senza svuotare */
  onErrore?: (motivo: string) => void;
  /** default: fetch globale */
  invia?: (url: string, corpo: unknown, segnale: AbortSignal) => Promise<Response>;
}

export interface Anteprime {
  /** chiede un'anteprima per lo stato corrente; le chiamate ravvicinate si accavallano */
  chiedi: (idProgetto: string, corpo: unknown, etichetta?: string) => void;
  /** ultima immagine valida ricevuta (data URL) */
  ultima: () => string | null;
  /** annulla attesa e richiesta in corso */
  annulla: () => void;
}

const TRATTENIBILI = /broken png|truncated|not a valid png|cannot identify image|failed to fetch|networkerror|timeout|aborted/i;

export function creaAnteprime(opzioni: OpzioniAnteprime): Anteprime {
  const attesa = opzioni.debounceMs ?? 180;
  const invia =
    opzioni.invia ??
    ((url: string, corpo: unknown, segnale: AbortSignal) =>
      fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(corpo),
        signal: segnale,
      }));

  let progressivo = 0;
  let ultimoValido: string | null = null;
  let orologio: ReturnType<typeof setTimeout> | null = null;
  let controllo: AbortController | null = null;
  let tentativi = 0;

  function annulla(): void {
    if (orologio !== null) {
      clearTimeout(orologio);
      orologio = null;
    }
    if (controllo) {
      controllo.abort();
      controllo = null;
    }
  }

  async function esegui(idProgetto: string, corpo: unknown, etichetta?: string): Promise<EsitoAnteprima> {
    const mio = ++progressivo;
    controllo?.abort();
    controllo = new AbortController();
    const qui = controllo;

    let risposta: Response;
    try {
      risposta = await invia(opzioni.url(idProgetto), corpo, qui.signal);
    } catch (errore) {
      if ((errore as Error)?.name === "AbortError") return { stato: "annullata" };
      return ripiego(mio, `rete: ${(errore as Error)?.message ?? "errore"}`);
    }
    if (mio !== progressivo) return { stato: "scartata" };

    if (!risposta.ok) {
      const testo = await risposta.text().catch(() => "");
      return ripiego(mio, `HTTP ${risposta.status}${testo ? `: ${testo.slice(0, 120)}` : ""}`);
    }

    const dati = (await risposta.json().catch(() => ({}))) as {
      ok?: boolean;
      immagine?: string;
      motivo?: string;
    };
    if (mio !== progressivo) return { stato: "scartata" };

    if (!dati?.ok || typeof dati.immagine !== "string" || !dati.immagine.startsWith("data:image")) {
      return ripiego(mio, dati?.motivo ? String(dati.motivo).slice(0, 160) : "risposta senza immagine");
    }

    ultimoValido = dati.immagine;
    tentativi = 0;
    opzioni.onAnteprima?.(dati.immagine, etichetta);
    return { stato: "ok", immagine: dati.immagine, etichetta };
  }

  function ripiego(mio: number, motivo: string): EsitoAnteprima {
    if (mio !== progressivo) return { stato: "scartata" };
    // un errore transitorio non deve cancellare l'anteprima buona
    tentativi += 1;
    if (TRATTENIBILI.test(motivo) && tentativi <= 2) {
      opzioni.onErrore?.(`anteprima non aggiornata (${motivo}); resta la precedente`);
    } else {
      opzioni.onErrore?.(motivo);
    }
    return { stato: "errore", motivo };
  }

  function chiedi(idProgetto: string, corpo: unknown, etichetta?: string): void {
    const mio = progressivo; // per capire se nel frattempo è cambiato qualcosa
    if (orologio !== null) clearTimeout(orologio);
    orologio = setTimeout(() => {
      orologio = null;
      void esegui(idProgetto, corpo, etichetta).then((esito) => {
        if (esito.stato === "errore" && mio === progressivo && ultimoValido === null) {
          // nessuna anteprima precedente da conservare: l'avviso è già stato dato
        }
      });
    }, attesa);
  }

  return { chiedi, ultima: () => ultimoValido, annulla };
}
