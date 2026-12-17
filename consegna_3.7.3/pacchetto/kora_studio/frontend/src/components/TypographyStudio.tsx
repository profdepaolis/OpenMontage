"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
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

/**
 * KORA Typography Studio (3.7.2).
 *
 * Il pannello non reinventa la tipografia: legge lo stile **risolto** dal
 * motore (con la provenienza di ogni valore) e l'anteprima è disegnata dallo
 * stesso codice del montaggio. Le modifiche si salvano per progetto, per scena
 * o per singolo testo; ogni salvataggio è annullabile.
 */
export function TypographyStudio({ projectId, projectTitle }: Props) {
  const [stato, setStato] = useState<TipografiaStato | null>(null);
  const [scena, setScena] = useState<number>(1);
  const [indice, setIndice] = useState<number>(0);
  const [bozza, setBozza] = useState<StileTesto>({});
  const [anteprima, setAnteprima] = useState<TipografiaAnteprima | null>(null);
  // 3.7.2-hotfix.3 — numero dell'ultima richiesta di anteprima: le risposte che
  // arrivano dopo una più recente vengono scartate, non sovrascrivono il pannello
  const anteprimaRichiesta = useRef(0);
  const [caricamento, setCaricamento] = useState(true);
  const [attesa, setAttesa] = useState("");
  const [messaggio, setMessaggio] = useState<{ tipo: "ok" | "errore" | "info"; testo: string } | null>(null);
  // 3.7.2 (revisione audit) — colore: automatico (brand, misurato) o manuale con HEX
  const [contrastoBozza, setContrastoBozza] = useState<TipografiaContrasto | null>(null);
  const [hexLibero, setHexLibero] = useState<string>("");

  const carica = useCallback(async () => {
    setCaricamento(true);
    try {
      const dati = await koraApi.getTipografia(projectId);
      setStato(dati);
      const prima = dati.scene[0];
      if (prima) {
        setScena((corrente) =>
          dati.scene.some((s) => s.scene_number === corrente) ? corrente : prima.scene_number
        );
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

  useEffect(() => {
    if (stato?.contrasto) {
      setContrastoBozza({ ...stato.contrasto });
      setHexLibero(stato.contrasto.colore || "");
    }
  }, [stato?.contrasto]);

  const scenaAttiva = useMemo(
    () => stato?.scene.find((s) => s.scene_number === scena) || null,
    [stato, scena]
  );
  const testoAttivo: TipografiaTesto | null = useMemo(() => {
    const testi = scenaAttiva?.testi || [];
    if (!testi.length) return null;
    return testi.find((t) => t.indice === indice) || testi[0];
  }, [scenaAttiva, indice]);

  // lo stile mostrato è quello risolto dal motore: nessun default inventato qui
  useEffect(() => {
    setBozza({ ...(testoAttivo?.stile || {}) });
  }, [testoAttivo?.indice, testoAttivo?.stile, scena]);

  const limiti = stato?.limiti || {};
  const famiglie = stato?.famiglie || {};

  const mostraAnteprima = useCallback(async () => {
    if (!testoAttivo) return;
    const mia = ++anteprimaRichiesta.current;
    setAttesa("anteprima");
    try {
      const esito = await koraApi.anteprimaTipografia(projectId, {
        scena,
        indice: testoAttivo.indice,
        override_scena: scena === 0 ? undefined : undefined,
        override_testo: bozza,
        secondo: testoAttivo.inizio,
      });
      // una risposta che arriva dopo una richiesta più recente non tocca lo schermo
      if (mia !== anteprimaRichiesta.current) return;
      if (esito.ok) {
        setAnteprima(esito);
      } else {
        // errore transitorio (fotogramma non ancora pronto, rete): resta
        // l'ultima anteprima valida, si avvisa soltanto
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

  // l'anteprima segue le modifiche: si aggiorna da sola, ma solo quando il
  // pannello è fermo (nessuna raffica di render mentre si trascina un cursore)
  useEffect(() => {
    if (!testoAttivo) return;
    const timer = setTimeout(() => void mostraAnteprima(), 450);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scena, testoAttivo?.indice, JSON.stringify(bozza)]);

  const salva = async (dove: "progetto" | "scena" | "testo") => {
    setAttesa("salva");
    try {
      const payload =
        dove === "progetto"
          ? { globale: bozza, motivo: "Tipografia · progetto" }
          : dove === "scena"
            ? { scene: { [String(scena)]: { stile: bozza } }, motivo: `Tipografia · scena ${scena}` }
            : {
                scene: { [String(scena)]: { testi: { [String(testoAttivo?.indice ?? 0)]: bozza } } },
                motivo: `Tipografia · scena ${scena}, testo ${indice}`,
              };
      const nuovo = await koraApi.salvaTipografia(projectId, payload);
      setStato(nuovo);
      setMessaggio({
        tipo: "ok",
        testo:
          dove === "progetto"
            ? "Stile salvato per tutto il progetto."
            : dove === "scena"
              ? `Stile salvato per la scena ${scena}.`
              : "Stile salvato per questo testo.",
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

  const salvaContrasto = async (prossima: TipografiaContrasto) => {
    setAttesa("contrasto");
    try {
      const nuovo = await koraApi.salvaTipografia(projectId, {
        contrasto: prossima,
        motivo: prossima.automatico ? "Contrasto · automatico" : `Contrasto · HEX ${prossima.colore}`,
      });
      setStato(nuovo);
      setMessaggio({
        tipo: "ok",
        testo: prossima.automatico
          ? "Colore automatico: il motore sceglie e misura su ogni scena."
          : `Colore manuale ${prossima.colore}: salvato nel progetto e usato nel render.`,
      });
    } catch (errore) {
      setMessaggio({
        tipo: "errore",
        testo: errore instanceof Error ? errore.message : "Colore non salvato.",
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
    setBozza({ ...preset.stile });
    setAttesa("preset");
    try {
      const nuovo = await koraApi.salvaTipografia(projectId, {
        preset_attivo: nome,
        motivo: `Preset ${nome}`,
      });
      setStato(nuovo);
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
        testo: azione === "aggiungi" ? valore || "Nuovo testo" : undefined,
      });
      setStato(nuovo);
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

  const campo = (etichetta: string, figlio: React.ReactNode, nota?: string) => (
    <label className="flex flex-col gap-1 text-[11px] text-[#6C6459]">
      <span className="uppercase tracking-wider text-[#9A8052]">{etichetta}</span>
      {figlio}
      {nota ? <span className="text-[10px] text-[#9C9488]">{nota}</span> : null}
    </label>
  );

  const numerico = (chiave: string, passo = 1) => {
    const limitiCampo = limiti[chiave];
    return (
      <input
        type="number"
        value={Number(bozza[chiave] ?? 0)}
        step={passo}
        min={limitiCampo?.[0]}
        max={limitiCampo?.[1]}
        onChange={(e) => setBozza((b) => ({ ...b, [chiave]: Number(e.target.value) }))}
        className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs text-[#1D1B18]"
      />
    );
  };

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

  const contrasto = anteprima?.contrasto;
  const provenienza = testoAttivo?.provenienza || {};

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
        <div className="space-y-4">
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
                «{testoAttivo.testo}» · {testoAttivo.inizio.toFixed(2)}–
                {testoAttivo.fine.toFixed(2)} s · ruolo{" "}
                <strong className="font-medium">{testoAttivo.ruolo}</strong>
                {testoAttivo.disegnabile ? "" : " (non disegnato: si pronuncia)"}
              </p>
            ) : (
              <p className="mb-3 text-xs text-[#9C9488]">Questa scena non ha testi a schermo.</p>
            )}

            <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
              {campo(
                "Famiglia",
                <select
                  value={String(bozza.famiglia ?? "brand_default")}
                  onChange={(e) => setBozza((b) => ({ ...b, famiglia: e.target.value }))}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {Object.entries(famiglie).map(([id, etichetta]) => (
                    <option key={id} value={id}>
                      {etichetta}
                    </option>
                  ))}
                </select>
              )}
              {campo("Dimensione", numerico("dimensione"), `limiti ${limiti.dimensione?.join("–")} px`)}
              {campo("Peso", numerico("peso"), `limiti ${limiti.peso?.join("–")}`)}
              {campo(
                "Colore",
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={String(bozza.colore ?? "#F7F3EA")}
                    onChange={(e) => setBozza((b) => ({ ...b, colore: e.target.value.toUpperCase() }))}
                    className="h-8 w-10 rounded border border-[#DDD4C4]"
                  />
                  <input
                    value={String(bozza.colore ?? "#F7F3EA")}
                    onChange={(e) => setBozza((b) => ({ ...b, colore: e.target.value.toUpperCase() }))}
                    className="w-full rounded-lg border border-[#DDD4C4] px-2 py-1.5 text-xs"
                  />
                </div>
              )}
              {campo(
                "Posizione",
                <select
                  value={String(bozza.posizione ?? "center")}
                  onChange={(e) => setBozza((b) => ({ ...b, posizione: e.target.value }))}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {stato.posizioni.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              )}
              {campo(
                "Allineamento",
                <select
                  value={String(bozza.allineamento ?? "center")}
                  onChange={(e) => setBozza((b) => ({ ...b, allineamento: e.target.value }))}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {stato.allineamenti.map((a) => (
                    <option key={a} value={a}>
                      {a}
                    </option>
                  ))}
                </select>
              )}
              {campo("Interlinea", numerico("interlinea", 0.02))}
              {campo("Spaziatura", numerico("spaziatura", 0.5))}
              {campo("Opacità", numerico("opacita", 0.02))}
              {campo(
                "Larghezza max",
                numerico("larghezza_massima", 0.02),
                `frazione della larghezza · ${limiti.larghezza_massima?.join("–")}`
              )}
              {campo(
                "Righe",
                <select
                  value={String(bozza.gestione_righe ?? "automatica")}
                  onChange={(e) => setBozza((b) => ({ ...b, gestione_righe: e.target.value }))}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {stato.gestione_righe.map((g) => (
                    <option key={g} value={g}>
                      {g}
                    </option>
                  ))}
                </select>
              )}
              {campo(
                "Ingresso",
                <select
                  value={String(bozza.animazione_ingresso ?? "fade_in")}
                  onChange={(e) => setBozza((b) => ({ ...b, animazione_ingresso: e.target.value }))}
                  className="rounded-lg border border-[#DDD4C4] bg-white px-2 py-1.5 text-xs"
                >
                  {stato.animazioni.map((a) => (
                    <option key={a} value={a}>
                      {a}
                    </option>
                  ))}
                </select>
              )}
            </div>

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
            </div>

            <p className="mt-3 text-[10px] text-[#9C9488]">
              Provenienza dei valori:{" "}
              {Object.entries(provenienza)
                .slice(0, 8)
                .map(([chiave, livello]) => `${chiave} ← ${livello}`)
                .join(" · ") || "—"}
            </p>
          </div>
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

          {contrasto && (
            <div className="rounded-2xl border border-[#EDE6D9] bg-white p-3 text-xs">
              <div className="mb-2 flex items-center gap-1.5">
                {contrasto.garantito ? (
                  <CheckCircle2 className="h-4 w-4 text-[#3F6B36]" />
                ) : (
                  <AlertTriangle className="h-4 w-4 text-[#B4762A]" />
                )}
                <span className="font-medium text-[#1D1B18]">
                  {contrasto.garantito ? "Leggibile sulla scena" : "Da rivedere sulla scena"}
                </span>
              </div>
              <dl className="space-y-1 text-[11px] text-[#6C6459]">
                <div className="flex justify-between gap-2">
                  <dt>Strategia</dt>
                  <dd className="text-right text-[#1D1B18]">{contrasto.strategia}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Rapporto minimo</dt>
                  <dd className="text-right text-[#1D1B18]">
                    {contrasto.rapporto_minimo ?? "—"}:1
                    {typeof contrasto.quota_sotto_soglia === "number"
                      ? ` · ${Math.round(contrasto.quota_sotto_soglia * 100)}% lettere sotto soglia`
                      : ""}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Colore</dt>
                  <dd className="text-right text-[#1D1B18]">{contrasto.colore_hex}</dd>
                </div>
                {anteprima?.safe_area && (
                  <div className="flex justify-between gap-2">
                    <dt>Safe area 9:16</dt>
                    <dd className="text-right text-[#1D1B18]">
                      {anteprima.safe_area.ok
                        ? "dentro i margini"
                        : (anteprima.safe_area.violazioni || []).join("; ")}
                    </dd>
                  </div>
                )}
              </dl>
              {contrasto.nota && (
                <p className="mt-2 text-[10px] leading-relaxed text-[#9C9488]">{contrasto.nota}</p>
              )}
            </div>
          )}

          {contrastoBozza && (
            <div className="rounded-2xl border border-[#EDE6D9] bg-white p-3">
              <div className="mb-2 flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-[#9A8052]">
                <Palette className="h-3 w-3" /> Colore del testo
              </div>
              <div className="mb-2 grid grid-cols-2 gap-1">
                {(["automatico", "manuale"] as const).map((modo) => {
                  const attivo = contrastoBozza.automatico === (modo === "automatico");
                  return (
                    <button
                      key={modo}
                      type="button"
                      onClick={() =>
                        void salvaContrasto({
                          ...contrastoBozza,
                          automatico: modo === "automatico",
                          colore: modo === "automatico" ? null : (hexLibero || "#F7F3EA"),
                        })
                      }
                      className={`rounded-xl border px-2 py-1.5 text-[11px] ${
                        attivo
                          ? "border-[#9A8052] bg-[#F7F3EA] text-[#1D1B18]"
                          : "border-[#EDE6D9] text-[#6C6459]"
                      }`}
                    >
                      {modo === "automatico" ? "Automatico (brand)" : "Manuale (HEX)"}
                    </button>
                  );
                })}
              </div>
              <div className="mb-2 flex items-center gap-2">
                <input
                  type="color"
                  aria-label="Scegli il colore"
                  value={hexLibero && !contrastoBozza.automatico ? hexLibero : "#F7F3EA"}
                  onChange={(evento) => setHexLibero(evento.target.value.toUpperCase())}
                  className="h-8 w-10 cursor-pointer rounded border border-[#EDE6D9] bg-white"
                />
                <input
                  type="text"
                  aria-label="Colore HEX"
                  value={hexLibero}
                  placeholder="#RRGGBB"
                  onChange={(evento) => setHexLibero(evento.target.value.toUpperCase())}
                  className="w-24 rounded-xl border border-[#EDE6D9] px-2 py-1 text-[11px] uppercase text-[#1D1B18]"
                />
                <button
                  type="button"
                  disabled={attesa === "contrasto" || !/^#([0-9A-F]{3}|[0-9A-F]{6})$/.test(hexLibero)}
                  onClick={() =>
                    void salvaContrasto({ ...contrastoBozza, automatico: false, colore: hexLibero })
                  }
                  className="rounded-xl bg-[#1D1B18] px-2 py-1.5 text-[11px] text-[#F7F3EA] disabled:opacity-40"
                >
                  Applica HEX
                </button>
              </div>
              <div className="mb-2 flex flex-wrap gap-1">
                {(stato?.palette_manuale || []).map((voce) => (
                  <button
                    key={voce.hex}
                    type="button"
                    title={`${voce.nome} ${voce.hex}`}
                    onClick={() => {
                      setHexLibero(voce.hex);
                      void salvaContrasto({ ...contrastoBozza, automatico: false, colore: voce.hex });
                    }}
                    className="h-6 w-6 rounded-full border border-[#EDE6D9]"
                    style={{ backgroundColor: voce.hex }}
                  />
                ))}
              </div>
              <div className="flex items-center justify-between gap-2 text-[11px] text-[#6C6459]">
                <label htmlFor="rapporto-minimo">Rapporto minimo</label>
                <input
                  id="rapporto-minimo"
                  type="number"
                  step={0.1}
                  min={stato?.contrasto_limiti?.rapporto_minimo?.[0] ?? 1}
                  max={stato?.contrasto_limiti?.rapporto_minimo?.[1] ?? 21}
                  value={contrastoBozza.rapporto_minimo}
                  onChange={(evento) =>
                    setContrastoBozza({
                      ...contrastoBozza,
                      rapporto_minimo: Number(evento.target.value) || 4.5,
                    })
                  }
                  className="w-16 rounded-xl border border-[#EDE6D9] px-2 py-1 text-right text-[11px] text-[#1D1B18]"
                />
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-[#9C9488]">
                In automatico il motore misura il fondo sotto le lettere e sceglie fra i colori
                di marca. In manuale il colore è tuo: resta misurato, e se non raggiunge la soglia
                il pannello lo dichiara invece di nasconderlo.
              </p>
            </div>
          )}

          <div className="rounded-2xl border border-[#EDE6D9] bg-white p-3">
            <div className="mb-1 flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-[#9A8052]">
              <Sparkles className="h-3 w-3" /> Strategie ammesse
            </div>
            <ul className="space-y-0.5 text-[10px] text-[#6C6459]">
              {stato.strategie.map((s) => (
                <li key={s.id} className="flex justify-between gap-2">
                  <span>{s.etichetta}</span>
                  <span className="text-[#9C9488]">invasività {s.invasivita}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
