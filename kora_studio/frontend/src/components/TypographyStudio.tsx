"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Eye,
  Loader2,
  RotateCcw,
  Save,
  Sparkles,
  Trash2,
  Undo2,
  Palette,
  Wand2,
} from "lucide-react";
import {
  koraApi,
  type StileTesto,
  type TipografiaAnteprima,
  type TipografiaStato,
  type TipografiaContrasto,
  type TipografiaTesto,
} from "@/lib/api";

interface Props {
  projectId: string;
  projectTitle?: string;
}

type Bozza = StileTesto & Record<string, unknown>;

/** I rinforzi che il motore sa disegnare, con le etichette che legge una persona. */
const RINFORZI_UI: Array<{
  nome: "ombra" | "contorno" | "gradiente" | "sfondo";
  etichetta: string;
  campoAttivo: string;
  campoConsenso: string;
  numeri: Array<{ chiave: string; etichetta: string; passo: number }>;
}> = [
  {
    nome: "ombra",
    etichetta: "Ombra",
    campoAttivo: "attiva",
    campoConsenso: "consentita",
    numeri: [
      { chiave: "opacita", etichetta: "Intensità", passo: 0.05 },
      { chiave: "offset", etichetta: "Distanza (px)", passo: 1 },
      { chiave: "raggio", etichetta: "Sfocatura (px)", passo: 1 },
    ],
  },
  {
    nome: "contorno",
    etichetta: "Contorno",
    campoAttivo: "attivo",
    campoConsenso: "consentito",
    numeri: [
      { chiave: "spessore", etichetta: "Spessore (px)", passo: 1 },
      { chiave: "opacita", etichetta: "Intensità", passo: 0.05 },
    ],
  },
  {
    nome: "gradiente",
    etichetta: "Gradiente",
    campoAttivo: "attivo",
    campoConsenso: "consentito",
    numeri: [{ chiave: "opacita", etichetta: "Intensità", passo: 0.02 }],
  },
  {
    nome: "sfondo",
    etichetta: "Sfondo e scrim",
    campoAttivo: "attivo",
    campoConsenso: "consentito",
    numeri: [
      { chiave: "opacita", etichetta: "Opacità", passo: 0.02 },
      { chiave: "raggio", etichetta: "Raggio (px)", passo: 1 },
      { chiave: "margine", etichetta: "Margine orizz. (px)", passo: 1 },
      { chiave: "margine_verticale", etichetta: "Margine vert. (px)", passo: 1 },
    ],
  },
];

const LIMITI_RIPIEGO: Record<string, [number, number]> = {
  dimensione: [18, 170],
  peso: [100, 900],
  opacita: [0.05, 1],
  interlinea: [0.9, 2.4],
  spaziatura: [-4, 24],
  larghezza_massima: [0.3, 1],
  rotazione: [-8, 8],
  x: [-900, 900],
  y: [-900, 900],
  durata_animazione: [0, 3],
};

function numero(valore: unknown, ripiego = 0): number {
  const n = Number(valore);
  return Number.isFinite(n) ? n : ripiego;
}

/**
 * KORA Typography Studio (3.7.4.2).
 *
 * Il pannello non reinventa la tipografia: legge lo stile **risolto** dal
 * motore (con la provenienza di ogni valore) e l'anteprima è disegnata dallo
 * stesso codice del montaggio.
 *
 * 3.7.4.2 — due regole, nate dall'audit sul progetto reale Teaser 01:
 *
 * 1. **si salva solo ciò che è cambiato**: prima ogni salvataggio mandava tutto
 *    lo stile, e cambiare il colore «riscriveva» anche i campi che l'utente
 *    aveva toccato altrove (o li riportava al valore risolto, cancellando la
 *    modifica non ancora salvata);
 * 2. **la modalità manuale è manuale**: nessuna correzione automatica accesa di
 *    nascosto. Il QA può dire «contrasto insufficiente», non imporre uno scrim.
 */
export function TypographyStudio({ projectId, projectTitle }: Props) {
  const [stato, setStato] = useState<TipografiaStato | null>(null);
  const [scena, setScena] = useState<number>(1);
  const [indice, setIndice] = useState<number>(0);
  const [bozza, setBozza] = useState<Bozza>({});
  // 3.7.4.2 — i campi toccati dall'utente: sono gli unici che si salvano
  const [modificati, setModificati] = useState<Set<string>>(new Set());
  const [anteprima, setAnteprima] = useState<TipografiaAnteprima | null>(null);
  const anteprimaRichiesta = useRef(0);
  const [caricamento, setCaricamento] = useState(true);
  const [attesa, setAttesa] = useState("");
  const [messaggio, setMessaggio] = useState<{ tipo: "ok" | "errore" | "info"; testo: string } | null>(
    null
  );
  const [aperte, setAperte] = useState<Record<string, boolean>>({
    geometria: true,
    carattere: true,
    colore: true,
    ombra: false,
    contorno: false,
    gradiente: false,
    sfondo: false,
    animazioni: false,
    strategie: true,
  });
  // selezione corrente e «ricarica richiesta»: il pannello non si svuota da solo
  const selezionePrec = useRef<string>("");
  const ricaricaRichiesta = useRef<boolean>(true);

  const carica = useCallback(async () => {
    setCaricamento(true);
    try {
      const dati = await koraApi.getTipografia(projectId);
      setStato(dati);
      // 3.7.4.2 — si apre dove c'è qualcosa da tipografare: la prima scena con
      // testi a schermo. Prima si apriva sempre sulla scena 1 e, se era senza
      // testi, il pannello sembrava vuoto (niente controlli, «Salva solo questo
      // testo» disabilitato) anche quando il progetto aveva testi altrove.
      const prima = dati.scene.find((s) => (s.testi || []).length > 0) || dati.scene[0];
      if (prima) {
        // resta sulla scena scelta se ha testi; altrimenti va dove i testi ci sono
        setScena((corrente) => {
          const attuale = dati.scene.find((s) => s.scene_number === corrente);
          if (attuale && (attuale.testi || []).length) return corrente;
          return prima.scene_number;
        });
      }
    } catch (errore) {
      setMessaggio({
        tipo: "errore",
        testo: errore instanceof Error ? errore.message : "Tipografia non leggibile.",
      });
    } finally {
      setCaricamento(false);
    }
  }, [projectId]);

  useEffect(() => {
    void carica();
  }, [carica]);

  const scenaAttiva = useMemo(
    () => stato?.scene.find((s) => s.scene_number === scena) || null,
    [stato, scena]
  );
  const testoAttivo: TipografiaTesto | null = useMemo(() => {
    const testi = scenaAttiva?.testi || [];
    if (!testi.length) return null;
    return testi.find((t) => t.indice === indice) || testi[0];
  }, [scenaAttiva, indice]);

  /** Lo stile di partenza: quello risolto dal motore, nulla di inventato qui. */
  const bozzaDa = useCallback(
    (testo: TipografiaTesto | null): Bozza => {
      const stile = { ...(testo?.stile || {}) } as Bozza;
      const contrasto = (stile.contrasto as TipografiaContrasto | undefined) || stato?.contrasto;
      return { ...stile, contrasto: { ...(contrasto || { automatico: true, colore: null, rapporto_minimo: 4.5 }) } };
    },
    [stato?.contrasto]
  );

  // 3.7.4.2 — il pannello si riallinea SOLO quando cambia la selezione (o dopo
  // un salvataggio): un `setStato` qualsiasi non deve cancellare una modifica
  // appena fatta su un altro campo.
  useEffect(() => {
    if (!testoAttivo) return;
    const chiave = `${projectId}:${scena}:${testoAttivo.indice}`;
    if (selezionePrec.current === chiave && !ricaricaRichiesta.current) return;
    selezionePrec.current = chiave;
    ricaricaRichiesta.current = false;
    setBozza(bozzaDa(testoAttivo));
    setModificati(new Set());
  }, [projectId, scena, testoAttivo, bozzaDa]);

  const limiti = { ...LIMITI_RIPIEGO, ...(stato?.limiti || {}) };
  const famiglie = stato?.famiglie || {};
  const contrasto: TipografiaContrasto = useMemo(
    () =>
      (bozza.contrasto as TipografiaContrasto) || { automatico: true, colore: null, rapporto_minimo: 4.5 },
    [bozza.contrasto]
  );
  const manuale = contrasto.automatico === false;
  const correzioniAutomatiche = Boolean(contrasto.correzioni_automatiche);

  // ---------------------------------------------------------------- scrittura
  const segna = (chiave: string) =>
    setModificati((corrente) => {
      const nuovo = new Set(corrente);
      nuovo.add(chiave);
      return nuovo;
    });

  const imposta = useCallback((chiave: string, valore: unknown) => {
    setBozza((b) => ({ ...b, [chiave]: valore }));
    segna(chiave);
  }, []);

  const impostaContrasto = useCallback((patch: Partial<TipografiaContrasto>) => {
    setBozza((b) => {
      const corrente = (b.contrasto as TipografiaContrasto) || { automatico: true, colore: null, rapporto_minimo: 4.5 };
      return { ...b, contrasto: { ...corrente, ...patch } };
    });
    segna("contrasto");
  }, []);

  const impostaRinforzo = useCallback(
    (nome: "ombra" | "contorno" | "gradiente" | "sfondo", patch: Record<string, unknown>) => {
      setBozza((b) => {
        const corrente = (b.contrasto as TipografiaContrasto) || { automatico: true, colore: null, rapporto_minimo: 4.5 };
        const rinforzo = ((corrente as Record<string, unknown>)[nome] as Record<string, unknown>) || {};
        return {
          ...b,
          contrasto: { ...corrente, [nome]: { ...rinforzo, ...patch } } as TipografiaContrasto,
        };
      });
      segna("contrasto");
    },
    []
  );

  /** Legge un campo della strategia: `sfondo.consentito` o `consenti_riposizionamento`. */
  const leggiCampo = useCallback(
    (campo: string | null | undefined, ripiego = true): boolean => {
      if (!campo) return ripiego;
      const [primo, secondo] = campo.split(".");
      if (secondo) {
        const rinforzo = ((contrasto as Record<string, unknown>)[primo] as Record<string, unknown>) || {};
        return Boolean(rinforzo[secondo] ?? ripiego);
      }
      return Boolean((contrasto as Record<string, unknown>)[primo] ?? ripiego);
    },
    [contrasto]
  );

  const scriviCampo = useCallback(
    (campo: string | null | undefined, abilitata: boolean) => {
      if (!campo) return;
      const [primo, secondo] = campo.split(".");
      if (secondo) impostaRinforzo(primo as "ombra" | "contorno" | "gradiente" | "sfondo", { [secondo]: abilitata });
      else impostaContrasto({ [primo]: abilitata } as Partial<TipografiaContrasto>);
    },
    [impostaContrasto, impostaRinforzo]
  );

  // ---------------------------------------------------------------- anteprima
  const mostraAnteprima = useCallback(async () => {
    if (!testoAttivo) return;
    const mia = ++anteprimaRichiesta.current;
    setAttesa("anteprima");
    try {
      const esito = await koraApi.anteprimaTipografia(projectId, {
        scena,
        indice: testoAttivo.indice,
        override_testo: bozza,
        secondo: testoAttivo.inizio,
      });
      if (mia !== anteprimaRichiesta.current) return;
      if (esito.ok) {
        setAnteprima(esito);
      } else {
        setMessaggio({ tipo: "info", testo: esito.motivo || "Anteprima non disponibile." });
      }
    } catch (errore) {
      if (mia !== anteprimaRichiesta.current) return;
      setMessaggio({
        tipo: "errore",
        testo: errore instanceof Error ? errore.message : "Anteprima non riuscita.",
      });
    } finally {
      if (mia === anteprimaRichiesta.current) setAttesa("");
    }
  }, [projectId, scena, testoAttivo, bozza]);

  // l'anteprima segue le modifiche, quando il pannello è fermo
  useEffect(() => {
    if (!testoAttivo) return;
    const timer = setTimeout(() => void mostraAnteprima(), 450);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scena, testoAttivo?.indice, JSON.stringify(bozza)]);

  // ---------------------------------------------------------------- salvataggi
  /**
   * 3.7.5.1 — `autorizzazione` e `_correzioni_dichiarate` sono la memoria del
   * motore su CHI ha deciso, non controlli del pannello: rispedirli a ogni
   * salvataggio li renderebbe “scelte” dell'utente e congelerebbe il visual.
   * `correzioni_automatiche` parte solo se il pannello la cambia davvero.
   */
  const contrastoDaSalvare = useCallback(
    (contrasto: unknown): TipografiaContrasto => {
      const copia: Record<string, unknown> = { ...((contrasto || {}) as Record<string, unknown>) };
      delete copia.autorizzazione;
      delete copia._correzioni_dichiarate;
      const salvato = stato?.contrasto;
      const dichiarato = Boolean(stato?.contrasto_limiti?.correzioni_dichiarate);
      if (
        !dichiarato &&
        Boolean(copia.correzioni_automatiche) === Boolean(salvato?.correzioni_automatiche)
      ) {
        delete copia.correzioni_automatiche;
      }
      return copia as TipografiaContrasto;
    },
    [stato]
  );

  const differenza = useCallback((): Bozza => {
    const diff: Bozza = {};
    for (const chiave of modificati) {
      if (chiave === "contrasto") diff.contrasto = contrastoDaSalvare(bozza.contrasto);
      else diff[chiave] = bozza[chiave];
    }
    return diff;
  }, [modificati, bozza, contrastoDaSalvare]);

  const salva = async (dove: "progetto" | "scena" | "testo") => {
    const diff = differenza();
    if (!Object.keys(diff).length) {
      setMessaggio({ tipo: "info", testo: "Nessuna modifica da salvare: tocca un controllo e riprova." });
      return;
    }
    setAttesa("salva");
    try {
      const payload =
        dove === "progetto"
          ? { globale: diff, motivo: "Tipografia · progetto" }
          : dove === "scena"
            ? { scene: { [String(scena)]: { stile: diff } }, motivo: `Tipografia · scena ${scena}` }
            : {
                scene: {
                  // 3.7.5 — l'override si aggancia all'id dell'elemento: spostare un
                  // testo nella scena non deve trasferire lo stile a un altro
                  [String(scena)]: {
                    testi: { [String(testoAttivo?.id ?? testoAttivo?.indice ?? 0)]: diff },
                  },
                },
                motivo: `Tipografia · scena ${scena}, testo ${indice}`,
              };
      const nuovo = await koraApi.salvaTipografia(projectId, payload);
      setStato(nuovo);
      ricaricaRichiesta.current = true;
      setModificati(new Set());
      setMessaggio({
        tipo: "ok",
        testo:
          (dove === "progetto"
            ? "Stile salvato per tutto il progetto."
            : dove === "scena"
              ? `Stile salvato per la scena ${scena}.`
              : "Stile salvato per questo testo.") +
          ` Campi salvati: ${Object.keys(diff)
            .map((c) => (c === "contrasto" ? "colore e rinforzi" : c))
            .join(", ")}.`,
      });
    } catch (errore) {
      setMessaggio({
        tipo: "errore",
        testo: errore instanceof Error ? errore.message : "Salvataggio non riuscito.",
      });
    } finally {
      setAttesa("");
    }
  };

  const applicaATutte = async () => {
    setAttesa("applica");
    try {
      const nuovo = await koraApi.applicaTipografia(projectId, { modo: "progetto", stile: bozza });
      setStato(nuovo);
      ricaricaRichiesta.current = true;
      setModificati(new Set());
      setMessaggio({
        tipo: "ok",
        testo: `Applicato a tutte le scene${nuovo.scene_ripulite?.length ? ` (${nuovo.scene_ripulite.length} override rimossi)` : ""}.`,
      });
    } catch (errore) {
      setMessaggio({
        tipo: "errore",
        testo: errore instanceof Error ? errore.message : "Applicazione non riuscita.",
      });
    } finally {
      setAttesa("");
    }
  };

  const annulla = async () => {
    setAttesa("annulla");
    try {
      const nuovo = await koraApi.annullaTipografia(projectId);
      setStato(nuovo);
      ricaricaRichiesta.current = true;
      setModificati(new Set());
      setMessaggio({ tipo: "ok", testo: "Modifica annullata: torna lo stile precedente." });
    } catch (errore) {
      setMessaggio({
        tipo: "errore",
        testo: errore instanceof Error ? errore.message : "Nessuna modifica da annullare.",
      });
    } finally {
      setAttesa("");
    }
  };

  const ripristina = async () => {
    setAttesa("ripristina");
    try {
      const nuovo = await koraApi.ripristinaTipografia(projectId, scena, testoAttivo?.indice);
      setStato(nuovo);
      ricaricaRichiesta.current = true;
      setModificati(new Set());
      setMessaggio({ tipo: "ok", testo: "Override rimosso: torna l'eredità del progetto." });
    } catch (errore) {
      setMessaggio({
        tipo: "errore",
        testo: errore instanceof Error ? errore.message : "Nessun override da rimuovere.",
      });
    } finally {
      setAttesa("");
    }
  };

  const applicaPreset = async (nome: string) => {
    const preset = stato?.preset.find((p) => p.nome === nome);
    if (!preset) return;
    setAttesa("preset");
    try {
      const nuovo = await koraApi.salvaTipografia(projectId, {
        preset_attivo: nome,
        motivo: `Preset ${nome}`,
      });
      setStato(nuovo);
      ricaricaRichiesta.current = true;
      setModificati(new Set());
      setMessaggio({ tipo: "ok", testo: `Preset «${nome}» applicato al progetto.` });
    } catch (errore) {
      setMessaggio({
        tipo: "errore",
        testo: errore instanceof Error ? errore.message : "Preset non applicato.",
      });
    } finally {
      setAttesa("");
    }
  };

  const cambiaTesto = async (azione: "aggiungi" | "elimina", valore = "") => {
    setAttesa(azione);
    try {
      const nuovo = await koraApi.aggiornaTestiSchermo(projectId, {
        scena,
        azione,
        indice: testoAttivo?.indice ?? 0,
        elemento_id: testoAttivo?.id,
        testo: azione === "aggiungi" ? valore || "Nuovo testo" : undefined,
      });
      setStato(nuovo);
      ricaricaRichiesta.current = true;
      setMessaggio({ tipo: "ok", testo: azione === "aggiungi" ? "Testo aggiunto." : "Testo eliminato." });
    } catch (errore) {
      setMessaggio({
        tipo: "errore",
        testo: errore instanceof Error ? errore.message : "Operazione non riuscita.",
      });
    } finally {
      setAttesa("");
    }
  };

  // ---------------------------------------------------------------- controlli
  const sezione = (
    chiave: string,
    titolo: string,
    contenuto: React.ReactNode,
    extra?: React.ReactNode
  ) => {
    const aperta = aperte[chiave] !== false;
    return (
      <div key={chiave} className="rounded-2xl border border-[#EDE6D9] bg-white">
        <button
          type="button"
          onClick={() => setAperte((corrente) => ({ ...corrente, [chiave]: !aperta }))}
          aria-expanded={aperta}
          className="flex w-full items-center justify-between gap-2 px-4 py-3 text-left"
        >
          <span className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-[#9A8052]">
            {aperta ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
            {titolo}
          </span>
          {extra}
        </button>
        {aperta && <div className="grid grid-cols-2 gap-3 px-4 pb-4 md:grid-cols-3">{contenuto}</div>}
      </div>
    );
  };

  const campo = (etichetta: string, figlio: React.ReactNode, nota?: string) => (
    <label className="flex flex-col gap-1 text-[11px] text-[#6C6459]">
      <span className="uppercase tracking-wider text-[#9A8052]">{etichetta}</span>
      {figlio}
      {nota ? <span className="text-[10px] text-[#9C9488]">{nota}</span> : null}
    </label>
  );

  const numerico = (chiave: string, passo = 1, etichetta = chiave) => {
    const limitiCampo = limiti[chiave as keyof typeof limiti] as [number, number] | undefined;
    return (
      <input
        type="number"
        aria-label={etichetta}
        value={numero(bozza[chiave])}
        step={passo}
        min={limitiCampo?.[0]}
        max={limitiCampo?.[1]}
        onChange={(e) => imposta(chiave, Number(e.target.value))}
        className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs text-[#1D1B18]"
      />
    );
  };

  const numeroRinforzo = (
    nome: "ombra" | "contorno" | "gradiente" | "sfondo",
    chiave: string,
    etichetta: string,
    passo: number
  ) => {
    const rinforzo = (((contrasto as Record<string, unknown>)[nome] as Record<string, unknown>) || {}) as Record<
      string,
      unknown
    >;
    const limitiCampo = (stato?.rinforzi?.[nome]?.numeri?.[chiave] as [number, number] | undefined) || [
      0,
      100,
    ];
    return (
      <input
        type="number"
        aria-label={`${nome} ${etichetta}`}
        value={numero(rinforzo[chiave])}
        step={passo}
        min={limitiCampo[0]}
        max={limitiCampo[1]}
        onChange={(e) => impostaRinforzo(nome, { [chiave]: Number(e.target.value) })}
        className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs text-[#1D1B18]"
      />
    );
  };

  const coloreRinforzo = (
    nome: "ombra" | "contorno" | "gradiente" | "sfondo",
    etichetta: string,
    ripiego: string
  ) => {
    const rinforzo = (((contrasto as Record<string, unknown>)[nome] as Record<string, unknown>) || {}) as Record<
      string,
      unknown
    >;
    const valore = String(rinforzo.colore || ripiego);
    return (
      <div className="flex items-center gap-2">
        <input
          type="color"
          aria-label={`${nome} colore`}
          value={/^#([0-9a-fA-F]{6})$/.test(valore) ? valore : ripiego}
          onChange={(e) => impostaRinforzo(nome, { colore: e.target.value.toUpperCase() })}
          className="h-8 w-10 rounded border border-[#DDD4C4]"
        />
        <input
          aria-label={`${nome} colore HEX`}
          value={valore}
          onChange={(e) => impostaRinforzo(nome, { colore: e.target.value.toUpperCase() })}
          className="w-full rounded-lg border border-[#DDD4C4] px-2 py-1.5 text-xs"
        />
        <span className="sr-only">{etichetta}</span>
      </div>
    );
  };

  const interruttore = (
    etichetta: string,
    acceso: boolean,
    onCambia: (valore: boolean) => void,
    nota?: string
  ) => (
    <label className="flex items-center justify-between gap-2 text-[11px] text-[#6C6459]">
      <span className="uppercase tracking-wider text-[#9A8052]">{etichetta}</span>
      <input
        type="checkbox"
        aria-label={etichetta}
        checked={acceso}
        onChange={(e) => onCambia(e.target.checked)}
        className="h-4 w-4 accent-[#9A8052]"
        title={nota}
      />
    </label>
  );

  if (caricamento) {
    return (
      <div className="flex items-center gap-2 rounded-2xl border border-[#EDE6D9] bg-white p-6 text-sm text-[#6C6459]">
        <Loader2 className="h-4 w-4 animate-spin" /> Carico la tipografia del progetto…
      </div>
    );
  }
  if (!stato) {
    return (
      <div className="rounded-2xl border border-[#E6C9C2] bg-[#FDF4F2] p-6 text-sm text-[#8C3B2B]">
        {messaggio?.testo || "Tipografia non disponibile."}
      </div>
    );
  }

  const decisione = anteprima?.contrasto;
  const provenienza = testoAttivo?.provenienza || {};
  // 3.7.5.1 — la provenienza nuova: «campo ← livello (ambito)». Il livello dice
  // chi ha vinto (manuale, import, preset, ruolo), l'ambito dove è stato deciso.
  const livelli = testoAttivo?.livelli || {};
  const etichetteLivello: Record<string, string> = {
    manuale: "scelto",
    import: "dal JSON",
    preset: "preset",
    ruolo: "ruolo",
  };
  const righeProvenienza = Object.entries(livelli).map(([campo, voce]) => {
    const livello = etichetteLivello[voce.livello] || voce.livello;
    const ambito = voce.ambito && voce.ambito !== "default" ? `, ${voce.ambito}` : "";
    return `${campo} ← ${livello}${ambito}`;
  });
  const autorizzazione = testoAttivo?.autorizzazione_contrasto || "ereditata";
  const modificheAperte = modificati.size;
  const strategie = stato.strategie_interattive || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-editorial text-2xl text-[#1D1B18]">KORA Typography Studio</h2>
          <p className="text-xs text-[#6C6459]">
            {projectTitle ? `${projectTitle} · ` : ""}
            un solo motore per pannello e video: qui vedi lo stile che il montaggio userà davvero.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value=""
            onChange={(e) => void applicaPreset(e.target.value)}
            className="rounded-xl border border-[#DDD4C4] bg-white px-3 py-2 text-xs"
          >
            <option value="">Preset…</option>
            {stato.preset.map((p) => (
              <option key={p.nome} value={p.nome}>
                {p.nome}
                {p.personale ? " (personale)" : ""}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => void annulla()}
            disabled={!stato.annullabile || !!attesa}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#DDD4C4] bg-white px-3 py-2 text-xs disabled:opacity-40"
          >
            <Undo2 className="h-3.5 w-3.5" /> Annulla
          </button>
          <button
            type="button"
            onClick={() => void applicaATutte()}
            disabled={!!attesa}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#9A8052] bg-[#9A8052] px-3 py-2 text-xs text-white disabled:opacity-40"
          >
            <Wand2 className="h-3.5 w-3.5" /> Applica a tutte
          </button>
        </div>
      </div>

      {messaggio && (
        <div
          className={`rounded-xl border px-4 py-2 text-xs ${
            messaggio.tipo === "errore"
              ? "border-[#E6C9C2] bg-[#FDF4F2] text-[#8C3B2B]"
              : messaggio.tipo === "ok"
                ? "border-[#CBDCC4] bg-[#F3F8F0] text-[#3F6B36]"
                : "border-[#DDD4C4] bg-[#FAF7F1] text-[#6C6459]"
          }`}
        >
          {messaggio.testo}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
        {/* ------------------------------------------------ controlli */}
        <div className="space-y-3">
          <div className="rounded-2xl border border-[#EDE6D9] bg-white p-4">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="text-[11px] uppercase tracking-wider text-[#9A8052]">Scene</span>
              {stato.scene.map((s) => (
                <button
                  key={s.scene_number}
                  type="button"
                  onClick={() => {
                    setScena(s.scene_number);
                    setIndice(0);
                  }}
                  className={`rounded-lg border px-2.5 py-1 text-xs ${
                    s.scene_number === scena
                      ? "border-[#9A8052] bg-[#F6EFE2] text-[#1D1B18]"
                      : "border-[#DDD4C4] bg-white text-[#6C6459]"
                  }`}
                >
                  {s.scene_number}
                  {s.is_outro ? " · logo" : ""}
                  {s.override_scena ? " *" : ""}
                </button>
              ))}
            </div>

            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="text-[11px] uppercase tracking-wider text-[#9A8052]">Testi</span>
              {(scenaAttiva?.testi || []).map((t) => (
                <button
                  key={t.indice}
                  type="button"
                  onClick={() => setIndice(t.indice)}
                  className={`max-w-[240px] truncate rounded-lg border px-2.5 py-1 text-xs ${
                    t.indice === testoAttivo?.indice
                      ? "border-[#9A8052] bg-[#F6EFE2] text-[#1D1B18]"
                      : "border-[#DDD4C4] bg-white text-[#6C6459]"
                  }`}
                  title={t.testo || ""}
                >
                  {t.testo || "(senza testo)"}
                </button>
              ))}
              <button
                type="button"
                onClick={() => void cambiaTesto("aggiungi")}
                className="rounded-lg border border-dashed border-[#DDD4C4] px-2 py-1 text-xs text-[#9A8052]"
              >
                + testo
              </button>
              {testoAttivo && (
                <button
                  type="button"
                  onClick={() => void cambiaTesto("elimina")}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#E6C9C2] px-2 py-1 text-xs text-[#8C3B2B]"
                >
                  <Trash2 className="h-3 w-3" /> elimina
                </button>
              )}
            </div>

            {testoAttivo ? (
              <p className="mb-3 rounded-lg bg-[#FAF7F1] px-3 py-2 text-xs text-[#1D1B18]">
                «{testoAttivo.testo}» · {testoAttivo.inizio.toFixed(2)}–{testoAttivo.fine.toFixed(2)} s · ruolo{" "}
                <strong className="font-medium">{testoAttivo.ruolo}</strong>
                {testoAttivo.disegnabile ? "" : " (non disegnato: si pronuncia)"}
              </p>
            ) : (
              <p className="mb-3 text-xs text-[#9C9488]">Questa scena non ha testi a schermo.</p>
            )}

            <div className="mt-4 flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => void salva("progetto")}
                disabled={!!attesa}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#1D1B18] px-3 py-2 text-xs text-white disabled:opacity-40"
              >
                <Save className="h-3.5 w-3.5" /> Salva per il progetto
              </button>
              <button
                type="button"
                onClick={() => void salva("scena")}
                disabled={!!attesa}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#DDD4C4] bg-white px-3 py-2 text-xs disabled:opacity-40"
              >
                Salva per la scena {scena}
              </button>
              <button
                type="button"
                onClick={() => void salva("testo")}
                disabled={!!attesa || !testoAttivo}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#DDD4C4] bg-white px-3 py-2 text-xs disabled:opacity-40"
              >
                Salva solo questo testo
              </button>
              <button
                type="button"
                onClick={() => void ripristina()}
                disabled={!!attesa}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#DDD4C4] bg-white px-3 py-2 text-xs disabled:opacity-40"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Ripristina eredità
              </button>
              {modificheAperte > 0 && (
                <span className="text-[10px] text-[#9A8052]">
                  {modificheAperte} campi modificati non ancora salvati
                </span>
              )}
            </div>

            <p className="mt-3 text-[10px] text-[#9C9488]">
              Provenienza dei valori:{" "}
              {(righeProvenienza.length
                ? righeProvenienza.slice(0, 10)
                : Object.entries(provenienza)
                    .slice(0, 10)
                    .map(([chiave, livello]) => `${chiave} ← ${livello}`)
              ).join(" · ") || "—"}
            </p>
          </div>

          {/* ------------------------------------------------ geometria */}
          {sezione(
            "geometria",
            "Geometria",
            <>
              {campo(
                "Posizione",
                <select
                  value={String(bozza.posizione ?? "center")}
                  onChange={(e) => imposta("posizione", e.target.value)}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {stato.posizioni.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              )}
              {campo("X (px)", numerico("x", 1, "X"), "spostamento orizzontale")}
              {campo("Y (px)", numerico("y", 1, "Y"), "spostamento verticale")}
              {campo(
                "Allineamento",
                <select
                  value={String(bozza.allineamento ?? "center")}
                  onChange={(e) => imposta("allineamento", e.target.value)}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {stato.allineamenti.map((a) => (
                    <option key={a} value={a}>
                      {a}
                    </option>
                  ))}
                </select>
              )}
              {campo("Rotazione (°)", numerico("rotazione", 0.5))}
              {campo("Opacità", numerico("opacita", 0.02))}
            </>
          )}

          {/* ------------------------------------------------ carattere */}
          {sezione(
            "carattere",
            "Carattere",
            <>
              {campo(
                "Famiglia",
                <select
                  value={String(bozza.famiglia ?? "brand_default")}
                  onChange={(e) => imposta("famiglia", e.target.value)}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {Object.entries(famiglie).map(([id, etichetta]) => (
                    <option key={id} value={id}>
                      {etichetta}
                    </option>
                  ))}
                </select>
              )}
              {campo("Dimensione", numerico("dimensione", 1, "Dimensione"), `limiti ${limiti.dimensione?.join("–")} px`)}
              {campo("Peso", numerico("peso", 10, "Peso"), `limiti ${limiti.peso?.join("–")}`)}
              {campo("Interlinea", numerico("interlinea", 0.02))}
              {campo("Spaziatura", numerico("spaziatura", 0.5))}
              {campo(
                "Larghezza max",
                numerico("larghezza_massima", 0.02),
                `frazione della larghezza · ${limiti.larghezza_massima?.join("–")}`
              )}
              {campo(
                "Righe",
                <select
                  value={String(bozza.gestione_righe ?? "automatica")}
                  onChange={(e) => imposta("gestione_righe", e.target.value)}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {stato.gestione_righe.map((g) => (
                    <option key={g} value={g}>
                      {g}
                    </option>
                  ))}
                </select>
              )}
            </>
          )}

          {/* ------------------------------------------------ colore */}
          {sezione(
            "colore",
            "Colore e contrasto",
            <>
              <div className="col-span-2 flex flex-wrap items-center gap-2 md:col-span-3">
                {(["automatico", "manuale"] as const).map((modo) => {
                  const attivo = manuale === (modo === "manuale");
                  return (
                    <button
                      key={modo}
                      type="button"
                      onClick={() =>
                        impostaContrasto({
                          automatico: modo === "automatico",
                          colore: modo === "automatico" ? null : contrasto.colore || "#F7F3EA",
                          consenti_riposizionamento:
                            modo === "automatico" ? contrasto.consenti_riposizionamento ?? true : false,
                        })
                      }
                      className={`rounded-xl border px-3 py-1.5 text-[11px] ${
                        attivo
                          ? "border-[#9A8052] bg-[#F7F3EA] text-[#1D1B18]"
                          : "border-[#EDE6D9] text-[#6C6459]"
                      }`}
                    >
                      {modo === "automatico" ? "Automatico (brand)" : "Completamente manuale"}
                    </button>
                  );
                })}
              </div>
              {campo(
                "Colore del testo",
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    aria-label="Colore del testo"
                    value={contrasto.colore || "#F7F3EA"}
                    onChange={(e) =>
                      impostaContrasto({ automatico: false, colore: e.target.value.toUpperCase() })
                    }
                    className="h-8 w-10 cursor-pointer rounded border border-[#EDE6D9] bg-white"
                  />
                  <input
                    type="text"
                    aria-label="Colore HEX"
                    value={contrasto.colore || ""}
                    placeholder="#RRGGBB"
                    onChange={(e) =>
                      impostaContrasto({ automatico: false, colore: e.target.value.toUpperCase() })
                    }
                    className="w-24 rounded-xl border border-[#EDE6D9] px-2 py-1 text-[11px] uppercase text-[#1D1B18]"
                  />
                </div>
              )}
              {campo(
                "Rapporto minimo",
                <input
                  type="number"
                  aria-label="Rapporto minimo"
                  step={0.1}
                  min={stato.contrasto_limiti?.rapporto_minimo?.[0] ?? 1}
                  max={stato.contrasto_limiti?.rapporto_minimo?.[1] ?? 21}
                  value={contrasto.rapporto_minimo ?? 4.5}
                  onChange={(e) => impostaContrasto({ rapporto_minimo: Number(e.target.value) || 4.5 })}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs text-[#1D1B18]"
                />
              )}
              <div className="col-span-2 md:col-span-3">
                {interruttore(
                  "Consenti correzioni automatiche anche in manuale",
                  correzioniAutomatiche,
                  (valore) => impostaContrasto({ correzioni_automatiche: valore }),
                  "Spento (consigliato): con un colore tuo il motore non accende scrim, gradiente né sposta il testo. Il QA dichiara il contrasto, non lo impone."
                )}
                <p className="mt-1 text-[10px] leading-relaxed text-[#9C9488]">
                  {manuale
                    ? correzioniAutomatiche
                      ? "Manuale con correzioni accese: il motore può aggiungere un velo per raggiungere la soglia, senza cambiare il tuo colore."
                      : "Manuale: il colore è tuo e resta tuo. Nessuno scrim, nessun gradiente, nessuno spostamento. Se il contrasto non basta, il pannello lo dichiara."
                    : "Automatico: il motore misura il fondo e sceglie fra i colori di marca, con i rinforzi che hai lasciato consentiti."}
                </p>
                {/* 3.7.5.1 — l'autorizzazione è una decisione, non un dettaglio:
                    se è negata il motore misura e segnala, ma non tocca il visual */}
                <p
                  className={`mt-1 rounded-lg px-2 py-1 text-[10px] leading-relaxed ${
                    autorizzazione === "negata"
                      ? "bg-[#F6F1E7] text-[#6C6459]"
                      : "text-[#9C9488]"
                  }`}
                >
                  {autorizzazione === "negata"
                    ? "Correzioni automatiche SPENTE: il motore misura il contrasto del tuo colore e lo dichiara nel report QC. Nessun velo, gradiente, ombra, contorno o spostamento."
                    : autorizzazione === "esplicita"
                      ? "Correzioni automatiche autorizzate: per raggiungere la soglia il motore può aggiungere velo o gradiente, senza cambiare il colore che hai scelto."
                      : "Nessuna scelta registrata su questo testo: si comporta come nelle versioni precedenti (nessun aspetto cambia senza una tua decisione)."}
                </p>
              </div>
              <div className="col-span-2 flex flex-wrap gap-1 md:col-span-3">
                {(stato.palette_manuale || []).map((voce) => (
                  <button
                    key={voce.hex}
                    type="button"
                    title={`${voce.nome} ${voce.hex}`}
                    onClick={() => impostaContrasto({ automatico: false, colore: voce.hex })}
                    className="h-6 w-6 rounded-full border border-[#EDE6D9]"
                    style={{ backgroundColor: voce.hex }}
                  />
                ))}
              </div>
            </>
          )}

          {/* ------------------------------------------------ rinforzi */}
          {RINFORZI_UI.map((rinforzo) => {
            const dati =
              (((contrasto as Record<string, unknown>)[rinforzo.nome] as Record<string, unknown>) || {}) as Record<
                string,
                unknown
              >;
            const acceso = Boolean(dati[rinforzo.campoAttivo]);
            const consentito = dati[rinforzo.campoConsenso] !== false;
            return sezione(
              rinforzo.nome,
              rinforzo.etichetta,
              <>
                <div className="col-span-2 flex flex-wrap items-center gap-4 md:col-span-3">
                  {interruttore(`${rinforzo.etichetta}: attivo`, acceso, (valore) =>
                    impostaRinforzo(rinforzo.nome, {
                      [rinforzo.campoAttivo]: valore,
                      ...(valore ? { [rinforzo.campoConsenso]: true } : {}),
                    })
                  )}
                  {interruttore(`${rinforzo.etichetta}: consentito al motore`, consentito, (valore) =>
                    impostaRinforzo(rinforzo.nome, { [rinforzo.campoConsenso]: valore })
                  )}
                </div>
                {campo(
                  "Colore",
                  coloreRinforzo(
                    rinforzo.nome,
                    rinforzo.etichetta,
                    rinforzo.nome === "sfondo" || rinforzo.nome === "ombra" ? "#12110F" : "#F7F3EA"
                  )
                )}
                {rinforzo.numeri.map((voce) => (
                  <React.Fragment key={voce.chiave}>
                    {campo(
                      voce.etichetta,
                      numeroRinforzo(rinforzo.nome, voce.chiave, voce.etichetta, voce.passo)
                    )}
                  </React.Fragment>
                ))}
              </>
            );
          })}

          {/* ------------------------------------------------ animazioni */}
          {sezione(
            "animazioni",
            "Animazioni",
            <>
              {campo(
                "Ingresso",
                <select
                  value={String(bozza.animazione_ingresso ?? "fade_in")}
                  onChange={(e) => imposta("animazione_ingresso", e.target.value)}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {stato.animazioni.map((a) => (
                    <option key={a} value={a}>
                      {a}
                    </option>
                  ))}
                </select>
              )}
              {campo(
                "Uscita",
                <select
                  value={String(bozza.animazione_uscita ?? "fade_out")}
                  onChange={(e) => imposta("animazione_uscita", e.target.value)}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {stato.animazioni.map((a) => (
                    <option key={a} value={a}>
                      {a}
                    </option>
                  ))}
                </select>
              )}
              {campo(
                "Durata (s)",
                numerico("durata_animazione", 0.05),
                `limiti ${limiti.durata_animazione?.join("–")} s`
              )}
            </>
          )}

          {/* ------------------------------------------------ strategie */}
          {sezione(
            "strategie",
            "Strategie ammesse",
            <>
              {strategie.map((s) => (
                <div
                  key={s.id}
                  className="col-span-2 flex items-center justify-between gap-2 rounded-lg border border-[#EDE6D9] px-2 py-1 md:col-span-1"
                >
                  <span className="text-[10px] text-[#6C6459]">
                    {s.etichetta}
                    <span className="block text-[9px] text-[#9C9488]">invasività {s.invasivita}</span>
                  </span>
                  {s.controllabile && s.campo ? (
                    <input
                      type="checkbox"
                      aria-label={`Strategia ${s.etichetta}`}
                      checked={leggiCampo(s.campo, s.abilitata)}
                      onChange={(e) => scriviCampo(s.campo, e.target.checked)}
                      className="h-4 w-4 accent-[#9A8052]"
                    />
                  ) : (
                    <span className="text-[9px] text-[#9C9488]">del motore</span>
                  )}
                </div>
              ))}
              <p className="col-span-2 text-[10px] leading-relaxed text-[#9C9488] md:col-span-3">
                Gli interruttori <strong>spengono</strong> la strategia nel motore: una strategia spenta
                non viene usata né nell’anteprima né nell’MP4, nemmeno se il contrasto resta sotto soglia
                (in quel caso il QA lo dichiara, non la riaccende).
              </p>
            </>
          )}

          {modificheAperte > 0 && (
            <div className="flex items-center justify-between gap-2 rounded-2xl border border-[#E8DCBF] bg-[#FBF6EA] px-4 py-2 text-[11px] text-[#6C6459]">
              <span>
                Modifiche non salvate su {modificheAperte} campi: scegli il livello (progetto, scena o
                testo) e salva.
              </span>
              <button
                type="button"
                onClick={() => {
                  ricaricaRichiesta.current = true;
                  selezionePrec.current = "";
                }}
                className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1"
              >
                Scarta
              </button>
            </div>
          )}
        </div>

        {/* ------------------------------------------------ anteprima */}
        <div className="space-y-3">
          <div className="rounded-2xl border border-[#EDE6D9] bg-white p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[11px] uppercase tracking-wider text-[#9A8052]">Anteprima</span>
              <button
                type="button"
                onClick={() => void mostraAnteprima()}
                disabled={!!attesa || !testoAttivo}
                className="inline-flex items-center gap-1 rounded-lg border border-[#DDD4C4] px-2 py-1 text-[11px] disabled:opacity-40"
              >
                {attesa === "anteprima" ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : (
                  <Eye className="h-3 w-3" />
                )}
                Aggiorna
              </button>
            </div>
            <div className="overflow-hidden rounded-xl bg-[#1D1B18]">
              {anteprima?.immagine ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={anteprima.immagine} alt="Anteprima del testo" className="w-full" />
              ) : (
                <div className="flex aspect-[9/16] items-center justify-center text-xs text-[#9C9488]">
                  {attesa === "anteprima" ? "Disegno…" : "Nessuna anteprima"}
                </div>
              )}
            </div>
            {anteprima?.base && (
              <p className="mt-2 text-[10px] leading-relaxed text-[#9C9488]">{anteprima.base}</p>
            )}
          </div>

          {decisione && (
            <div className="rounded-2xl border border-[#EDE6D9] bg-white p-3 text-xs">
              <div className="mb-2 flex items-center gap-1.5">
                {decisione.garantito ? (
                  <CheckCircle2 className="h-4 w-4 text-[#3F6B36]" />
                ) : (
                  <AlertTriangle className="h-4 w-4 text-[#B4762A]" />
                )}
                <span className="font-medium text-[#1D1B18]">
                  {decisione.garantito ? "Leggibile sulla scena" : "Da rivedere sulla scena"}
                </span>
              </div>
              <dl className="space-y-1 text-[11px] text-[#6C6459]">
                <div className="flex justify-between gap-2">
                  <dt>Strategia</dt>
                  <dd className="text-right text-[#1D1B18]">{decisione.strategia}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Rapporto misurato</dt>
                  <dd className="text-right text-[#1D1B18]">
                    {decisione.rapporto ?? "—"}:1 su {decisione.rapporto_minimo ?? "—"}:1
                    {typeof decisione.quota_sotto_soglia === "number"
                      ? ` · ${Math.round(decisione.quota_sotto_soglia * 100)}% lettere sotto soglia`
                      : ""}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Colore usato</dt>
                  <dd className="text-right text-[#1D1B18]">{decisione.colore_hex}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Velo dietro al testo</dt>
                  <dd className="text-right text-[#1D1B18]">
                    {(decisione.sfondo as { attivo?: boolean } | undefined)?.attivo
                      ? "sì (scrim attivo)"
                      : "no"}
                  </dd>
                </div>
                {anteprima?.safe_area && (
                  <div className="flex justify-between gap-2">
                    <dt>Safe area 9:16</dt>
                    <dd className="text-right text-[#1D1B18]">
                      {anteprima.safe_area.ok ? "dentro i margini" : (anteprima.safe_area.violazioni || []).join("; ")}
                    </dd>
                  </div>
                )}
              </dl>
              {decisione.nota && (
                <p className="mt-2 text-[10px] leading-relaxed text-[#9C9488]">{decisione.nota}</p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
