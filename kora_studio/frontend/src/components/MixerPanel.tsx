"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, Check, Headphones, RotateCcw, Save, Volume2, VolumeX } from "lucide-react";
import { koraApi } from "@/lib/api";
import type { MixerStato, MixerTraccia } from "@/lib/api";

/**
 * Mixer — cinque componenti indipendenti, nessuna sorpresa.
 *
 * Ogni traccia ha volume, muto e — dove ha senso — ducking e dissolvenze. Il
 * pannello dice chiaramente che cosa cambia e quando: le modifiche valgono dal
 * prossimo render, e il video resta quello della revisione indicata in testata.
 * L'ascolto separato è l'unico modo onesto di mostrare «cosa c'è sotto».
 */
export function MixerPanel({ projectId }: { projectId: string; projectTitle?: string }) {
  const [stato, setStato] = useState<MixerStato | null>(null);
  const [bozze, setBozze] = useState<Record<string, Partial<MixerTraccia>>>({});
  const [errore, setErrore] = useState<string | null>(null);
  const [avviso, setAvviso] = useState<string | null>(null);
  const [salvataggio, setSalvataggio] = useState(false);
  const [firmaInCorso, setFirmaInCorso] = useState(false);
  const audio = useRef<HTMLAudioElement | null>(null);

  const carica = useCallback(async () => {
    try {
      const dati = await koraApi.mixerStato(projectId);
      setStato(dati);
      setBozze({});
      setErrore(null);
    } catch (err) {
      setErrore((err as Error).message);
    }
  }, [projectId]);

  useEffect(() => {
    void carica();
  }, [carica]);

  const valore = (traccia: MixerTraccia, chiave: keyof MixerTraccia) => {
    const bozza = bozze[traccia.id]?.[chiave];
    return bozza !== undefined ? bozza : traccia[chiave];
  };

  const aggiorna = (traccia: MixerTraccia, chiave: keyof MixerTraccia, valoreNuovo: unknown) => {
    setBozze((precedente) => ({
      ...precedente,
      [traccia.id]: { ...(precedente[traccia.id] || {}), [chiave]: valoreNuovo },
    }));
    setAvviso(null);
  };

  const modifiche = Object.keys(bozze).length > 0;

  const salva = async () => {
    if (!modifiche) return;
    setSalvataggio(true);
    setErrore(null);
    try {
      const esito = await koraApi.mixerSalva(projectId, bozze, "Mixer: modifiche dal pannello");
      setStato(esito.stato);
      setBozze({});
      setAvviso(
        `Salvato (${esito.modificate.length} tracce). ${esito.nota || "Le modifiche valgono dal prossimo render."}`
      );
    } catch (err) {
      setErrore((err as Error).message);
    } finally {
      setSalvataggio(false);
    }
  };

  const ripristina = async () => {
    setErrore(null);
    try {
      const esito = await koraApi.mixerRipristina(projectId);
      if (!esito.ok) {
        setAvviso(esito.motivo || "nessun salvataggio precedente");
        return;
      }
      setStato(esito.stato);
      setBozze({});
      setAvviso("Ripristinati i valori precedenti all'ultimo salvataggio.");
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  const impostaFirma = async (statoNuovo: "attiva" | "disattivata" | "non_specificata") => {
    setFirmaInCorso(true);
    setErrore(null);
    setAvviso(null);
    try {
      const esito = await koraApi.firmaImposta(projectId, statoNuovo);
      if (esito.mixer) setStato(esito.mixer);
      else await carica();
      setAvviso(
        esito.cambiata
          ? `Firma ${esito.stato === "attiva" ? "accesa" : esito.stato === "disattivata" ? "spenta" : "riportata alla predefinita"}: vale dal prossimo render (nessuna sintesi, ${esito.chiamate_api} chiamate).`
          : "Nessun cambiamento: la firma era già così."
      );
    } catch (err) {
      setErrore((err as Error).message);
    } finally {
      setFirmaInCorso(false);
    }
  };

  const ascolta = async (traccia: MixerTraccia) => {
    const url = koraApi.mixerAscoltoUrl(projectId, traccia.id, Date.now());
    try {
      const risposta = await fetch(url);
      if (!risposta.ok) {
        const corpo = await risposta.json().catch(() => ({ detail: "traccia non disponibile" }));
        setAvviso(String(corpo.detail || "traccia non disponibile"));
        return;
      }
      if (audio.current) {
        audio.current.src = url;
        await audio.current.play().catch(() => undefined);
      }
      setAvviso(`Ascolto separato: ${traccia.etichetta}.`);
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  if (!stato) {
    return (
      <div className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4 text-xs text-[#6C6459]" data-kora-panel="mixer">
        {errore ? `Mixer non disponibile: ${errore}` : "Carico il mixer…"}
      </div>
    );
  }

  return (
    <div className="space-y-3" data-kora-panel="mixer">
      <div className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-[#1D1B18]">Mixer del Reel</h3>
            <p className="mt-1 text-[11px] text-[#6C6459]">{stato.nota}</p>
          </div>
          <div className="flex items-center gap-2 text-[11px] text-[#4A443C]">
            <span className="rounded-full bg-[#F7F3EA] px-2 py-1">
              video: {stato.render?.stato || "mai renderizzato"}
              {stato.render?.revisione_video ? ` (rev. ${stato.render.revisione_video})` : ""}
            </span>
            <button
              type="button"
              onClick={() => void carica()}
              className="rounded-lg bg-[#F7F3EA] px-2 py-1 hover:bg-[#EDE6D9]"
            >
              ricarica
            </button>
          </div>
        </div>
      </div>

      {stato.firma && (
        <div className="rounded-2xl border border-[#E6DCC9] bg-white p-3" data-kora-panel="mixer-firma">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="text-xs font-semibold text-[#1D1B18]">Firma sonora di questo Reel</p>
              <p className="mt-0.5 text-[10px] text-[#8B8578]">{stato.firma.motivo}</p>
            </div>
            <span
              className={`rounded-full px-2 py-0.5 text-[9px] ${
                stato.firma.abilitata ? "bg-[#EAF3EA] text-[#2F5D34]" : "bg-[#F7F3EA] text-[#8B8578]"
              }`}
            >
              {stato.firma.stato} · da {stato.firma.origine}
            </span>
          </div>

          <p className="mt-2 text-[10px] text-[#6C6459]">
            {stato.firma.firma?.testo || "firma istituzionale"}
            {stato.firma.firma?.durata_sec ? ` · ${Number(stato.firma.firma.durata_sec).toFixed(3)} s` : ""}
            {stato.firma.montabile ? " · asset approvato presente" : " · nessun asset montabile"}
            {stato.firma.predefinita?.predefinita_nuovi_progetti === false ? " · predefinita spenta" : ""}
          </p>
          {stato.firma.stato === "attiva" && stato.firma.origine !== "progetto" && (
            <p className="mt-1 text-[10px] text-[#6C6459]">
              accesa per eredità ({stato.firma.origine}): il progetto non ha ancora una
              decisione propria
            </p>
          )}
          {stato.firma.coerenza && !stato.firma.coerenza.ok && (
            <p className="mt-1 text-[10px] text-[#8C3B20]">
              {stato.firma.coerenza.note.join(" · ")}
            </p>
          )}

          <div className="mt-2 flex flex-wrap items-center gap-2">
            {/* 3.7.5.3 (A.7) — con la firma accesa per **eredità** il pulsante era
                disabilitato e l'utente non poteva decidere per il progetto. Ora è
                attivo finché la decisione non è del progetto, e il motivo è scritto. */}
            <button
              type="button"
              disabled={
                firmaInCorso ||
                (stato.firma.stato === "attiva" && stato.firma.origine === "progetto")
              }
              title={
                stato.firma.stato === "attiva" && stato.firma.origine !== "progetto"
                  ? "la firma è accesa per eredità: puoi confermarla per questo progetto"
                  : stato.firma.stato === "attiva"
                    ? "la firma è già una decisione di questo progetto"
                    : undefined
              }
              onClick={() => void impostaFirma("attiva")}
              className="rounded-lg bg-[#1D1B18] px-2 py-1 text-[10px] text-[#F7F3EA] hover:bg-[#33302B] disabled:opacity-40"
            >
              accendi la firma
            </button>
            <button
              type="button"
              disabled={firmaInCorso || stato.firma.stato === "disattivata"}
              onClick={() => void impostaFirma("disattivata")}
              className="rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C] hover:bg-[#EDE6D9] disabled:opacity-40"
            >
              spegni la firma
            </button>
            <button
              type="button"
              disabled={firmaInCorso || stato.firma.stato === "non_specificata"}
              onClick={() => void impostaFirma("non_specificata")}
              className="rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C] hover:bg-[#EDE6D9] disabled:opacity-40"
              title="torna alla scelta del brand: nessuna decisione salvata sul progetto"
            >
              usa la predefinita
            </button>
            {firmaInCorso && <span className="text-[10px] text-[#8B8578]">salvo la scelta…</span>}
          </div>
          <p className="mt-2 text-[10px] text-[#8B8578]">
            Accendere la firma non chiama Cartesia: si monta l&apos;asset approvato. Il mix e il video
            precedenti risultano da rifare.
          </p>
        </div>
      )}

      <div className="grid gap-3 md:grid-cols-2">
        {stato.tracce.map((traccia) => {
          const volume = Number(valore(traccia, "volume"));
          const muto = Boolean(valore(traccia, "muto"));
          return (
            <div key={traccia.id} className="rounded-2xl border border-[#E6DCC9] bg-white p-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-xs font-semibold text-[#1D1B18]">{traccia.etichetta}</p>
                  <p className="mt-0.5 text-[10px] text-[#8B8578]">{traccia.nota}</p>
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-[9px] ${
                    traccia.presente ? "bg-[#EAF3EA] text-[#2F5D34]" : "bg-[#F7F3EA] text-[#8B8578]"
                  }`}
                >
                  {traccia.presente ? "presente" : "assente"}
                </span>
              </div>

              <div className="mt-2 flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => aggiorna(traccia, "muto", !muto)}
                  className={`rounded-lg px-2 py-1 text-[10px] ${
                    muto ? "bg-[#8C3B20] text-white" : "bg-[#F7F3EA] text-[#4A443C]"
                  }`}
                  aria-pressed={muto}
                >
                  {muto ? <VolumeX className="h-3 w-3" /> : <Volume2 className="h-3 w-3" />}
                </button>
                <input
                  type="range"
                  min={stato.limiti.volume[0]}
                  max={stato.limiti.volume[1]}
                  step={0.01}
                  value={volume}
                  onChange={(event) => aggiorna(traccia, "volume", Number(event.target.value))}
                  className="h-1 w-full accent-[#9A8052]"
                  aria-label={`volume ${traccia.etichetta}`}
                />
                <span className="w-10 text-right text-[10px] tabular-nums text-[#4A443C]">{volume.toFixed(2)}</span>
              </div>

              {traccia.consente_dissolvenze && (
                <div className="mt-2 grid grid-cols-2 gap-2 text-[10px] text-[#8B8578]">
                  <label className="flex items-center gap-1">
                    entra
                    <input
                      type="number"
                      min={0}
                      max={stato.limiti.dissolvenza_sec[1]}
                      step={0.1}
                      value={Number(valore(traccia, "fade_in_sec"))}
                      onChange={(event) => aggiorna(traccia, "fade_in_sec", Number(event.target.value))}
                      className="w-14 rounded border border-[#E6DCC9] px-1 py-0.5"
                    />
                    s
                  </label>
                  <label className="flex items-center gap-1">
                    esce
                    <input
                      type="number"
                      min={0}
                      max={stato.limiti.dissolvenza_sec[1]}
                      step={0.1}
                      value={Number(valore(traccia, "fade_out_sec"))}
                      onChange={(event) => aggiorna(traccia, "fade_out_sec", Number(event.target.value))}
                      className="w-14 rounded border border-[#E6DCC9] px-1 py-0.5"
                    />
                    s
                  </label>
                </div>
              )}

              {traccia.consente_ducking && (
                <label className="mt-2 flex items-center gap-2 text-[10px] text-[#8B8578]">
                  <input
                    type="checkbox"
                    checked={Boolean(valore(traccia, "ducking"))}
                    onChange={(event) => aggiorna(traccia, "ducking", event.target.checked)}
                  />
                  scende sotto la firma (ducking)
                </label>
              )}

              <button
                type="button"
                onClick={() => void ascolta(traccia)}
                className="mt-2 flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C] hover:bg-[#EDE6D9]"
              >
                <Headphones className="h-3 w-3" /> ascolta da sola
              </button>
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => void salva()}
          disabled={!modifiche || salvataggio}
          className="flex items-center gap-1 rounded-lg bg-[#1D1B18] px-3 py-1.5 text-[11px] text-[#F7F3EA] hover:bg-[#33302B] disabled:opacity-40"
        >
          <Save className="h-3 w-3" /> {salvataggio ? "salvo…" : "salva il mixer"}
        </button>
        <button
          type="button"
          onClick={() => void ripristina()}
          className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-3 py-1.5 text-[11px] text-[#4A443C] hover:bg-[#EDE6D9]"
        >
          <RotateCcw className="h-3 w-3" /> ripristina
        </button>
        {modifiche && (
          <span className="text-[10px] text-[#8C3B20]">
            modifiche non salvate: valgono solo se le salvi
          </span>
        )}
        {avviso && (
          <span className="flex items-center gap-1 text-[10px] text-[#2F5D34]">
            <Check className="h-3 w-3" /> {avviso}
          </span>
        )}
        {errore && (
          <span className="flex items-center gap-1 text-[10px] text-[#8C3B20]">
            <AlertCircle className="h-3 w-3" /> {errore}
          </span>
        )}
      </div>

      {stato.render?.stato === "obsoleto" && (
        <p className="text-[10px] text-[#8C3B20]">
          Il video attuale è precedente alle impostazioni: il mixer sarà rispettato al prossimo render.
        </p>
      )}

      <audio ref={audio} className="hidden" />
    </div>
  );
}
