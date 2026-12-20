"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, Check, Copy, Film, History, Play, RefreshCw, RotateCcw } from "lucide-react";
import { koraApi } from "@/lib/api";
import type { RevisioniStato } from "@/lib/api";

/**
 * Revisioni — un solo posto per le quattro domande davanti a un Reel.
 *
 * 1. il video è aggiornato? (badge con la spiegazione, non solo un colore)
 * 2. quale revisione contiene? (quella del video e quella del progetto, separate)
 * 3. posso rigenerarlo? (produzione + attesa del job, senza indovinare)
 * 4. cosa ho esportato prima? (archivio delle esportazioni, con data e revisione)
 *
 * Duplicare, confrontare e ripristinare stanno qui perché sono tutte domande
 * sulla stessa cosa: «questo video rappresenta ancora il progetto?».
 */
export function RevisioniPanel({
  projectId,
  onCambio,
}: {
  projectId: string;
  projectTitle?: string;
  onCambio?: () => void;
}) {
  const [stato, setStato] = useState<RevisioniStato | null>(null);
  const [errore, setErrore] = useState<string | null>(null);
  const [avviso, setAvviso] = useState<string | null>(null);
  const [inCorso, setInCorso] = useState(false);
  const [avanzamento, setAvanzamento] = useState<string | null>(null);

  const carica = useCallback(async () => {
    try {
      const dati = await koraApi.revisioni(projectId);
      setStato(dati);
      setErrore(null);
    } catch (err) {
      setErrore((err as Error).message);
    }
  }, [projectId]);

  useEffect(() => {
    void carica();
  }, [carica]);

  const badge = (valore?: string) => {
    if (valore === "aggiornato") return { testo: "aggiornato", classe: "bg-[#EAF3EA] text-[#2F5D34]" };
    if (valore === "obsoleto") return { testo: "obsoleto", classe: "bg-[#FDF3EF] text-[#8C3B20]" };
    return { testo: "mai renderizzato", classe: "bg-[#F7F3EA] text-[#6C6459]" };
  };

  /** Produce il Reel e aspetta il job: 120 × 3 s, poi si arrende dicendo perché. */
  const rigenera = async () => {
    setInCorso(true);
    setErrore(null);
    setAvanzamento("avvio della produzione…");
    try {
      const esito = (await koraApi.produceProject(projectId)) as { job_id?: string; job?: { id?: string } };
      const jobId = esito.job_id || esito.job?.id;
      if (!jobId) {
        setErrore("la produzione non ha restituito un identificativo di lavoro");
        return;
      }
      for (let tentativo = 0; tentativo < 120; tentativo += 1) {
        await new Promise((risolvi) => setTimeout(risolvi, 3000));
        const job = await koraApi.getJob(jobId);
        const statoJob = String((job as { status?: string }).status || "");
        setAvanzamento(`produzione: ${statoJob || "in corso"} (${tentativo + 1}/120)`);
        if (["completed", "completato", "done", "success"].includes(statoJob)) {
          setAvviso("Reel rigenerato: il video ora corrisponde al progetto.");
          break;
        }
        if (["failed", "errore", "error", "cancelled"].includes(statoJob)) {
          setErrore(`la produzione è terminata con stato «${statoJob}»: il video precedente resta in archivio`);
          break;
        }
      }
      await carica();
      onCambio?.();
    } catch (err) {
      setErrore((err as Error).message);
    } finally {
      setInCorso(false);
      setAvanzamento(null);
    }
  };

  const duplica = async () => {
    try {
      const esito = await koraApi.duplicaProgetto(projectId);
      setAvviso(`Copia creata: ${esito.titolo || "progetto duplicato"} (${esito.project_id}).`);
      onCambio?.();
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  const confronta = async (versione: number) => {
    try {
      const esito = await koraApi.confrontoVersioni(projectId, versione);
      const differenze = (esito.confronto as unknown[] | undefined)?.length ?? 0;
      setAvviso(`Revisione ${versione} confrontata con lo stato attuale: ${differenze} differenze.`);
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  const ripristina = async (versione: number) => {
    try {
      await koraApi.ripristinaVersione(projectId, versione);
      setAvviso(`Ripristinata la revisione ${versione}.`);
      await carica();
      onCambio?.();
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  if (!stato) {
    return (
      <div
        className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4 text-xs text-[#6C6459]"
        data-kora-panel="revisioni"
      >
        {errore ? `Revisioni non disponibili: ${errore}` : "Carico le revisioni…"}
      </div>
    );
  }

  const statoVideo = badge(stato.render?.stato);

  const exportDivergente =
    stato?.revisioni_export?.verificato === true &&
    stato.revisioni_export.distinte === true;

  return (
    <div className="space-y-3" data-kora-panel="revisioni">
      {exportDivergente && (
        <div className="rounded-xl border border-[#E4D9C4] bg-[#F7F3EA] px-3 py-2 text-[10px] text-[#6C6459]">
          il file esportato contiene la revisione {stato?.revisioni_export?.export}, il progetto è
          alla {stato?.versione_corrente}: l&apos;export resta valido come storia, non come stato attuale.
        </div>
      )}
      <div className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-[#1D1B18]">Revisioni del Reel</h3>
            <p className="mt-1 text-[11px] text-[#6C6459]">{stato.nota}</p>
          </div>
          <span className={`rounded-full px-2 py-1 text-[10px] ${statoVideo.classe}`} data-kora-stato-video>
            video {statoVideo.testo}
          </span>
        </div>
        <p className="mt-2 text-[11px] text-[#4A443C]">{stato.render?.messaggio}</p>
        <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-[#4A443C]">
          <span>
            revisione del video: <b>{stato.render?.revisione_video ?? "—"}</b>
          </span>
          <span>
            revisione del progetto: <b>{stato.versione_corrente ?? "—"}</b>
          {stato.revisioni_export?.verificato && (
            <>
              {" · "}
              revisione dell&apos;export: <b>{stato.revisioni_export.export ?? "—"}</b>
              {stato.revisioni_export.distinte && " (diversa da quella corrente)"}
              {" · "}
              manifesto: <b>{stato.revisioni_export.stato}</b>
            </>
          )}
          </span>
          <span>
            revisioni conservate: <b>{stato.versioni.length}</b>
          </span>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void rigenera()}
            disabled={inCorso || !stato.puo_rigenerare}
            className="flex items-center gap-1 rounded-lg bg-[#1D1B18] px-3 py-1.5 text-[11px] text-[#F7F3EA] hover:bg-[#33302B] disabled:opacity-40"
            title={stato.puo_rigenerare ? undefined : stato.motivo_blocco}
          >
            <RefreshCw className={`h-3 w-3 ${inCorso ? "animate-spin" : ""}`} />
            {inCorso ? "rigenero…" : "rigenera il video"}
          </button>
          <button
            type="button"
            onClick={() => void duplica()}
            className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-3 py-1.5 text-[11px] text-[#4A443C] hover:bg-[#EDE6D9]"
          >
            <Copy className="h-3 w-3" /> duplica il progetto
          </button>
          <a
            href={koraApi.projectVideoUrl(projectId)}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-3 py-1.5 text-[11px] text-[#4A443C] hover:bg-[#EDE6D9]"
          >
            <Play className="h-3 w-3" /> apri il video
          </a>
          {avanzamento && <span className="text-[10px] text-[#6C6459]">{avanzamento}</span>}
        </div>
        {!stato.puo_rigenerare && (
          <p className="mt-2 text-[10px] text-[#8C3B20]">{stato.motivo_blocco}</p>
        )}
        {avviso && (
          <p className="mt-2 flex items-center gap-1 text-[11px] text-[#2F5D34]">
            <Check className="h-3 w-3" /> {avviso}
          </p>
        )}
        {errore && (
          <p className="mt-2 flex items-center gap-1 text-[11px] text-[#8C3B20]">
            <AlertCircle className="h-3 w-3" /> {errore}
          </p>
        )}
      </div>

      <div className="rounded-2xl border border-[#E6DCC9] bg-white p-3">
        <div className="flex items-center gap-2">
          <Film className="h-4 w-4 text-[#9A8052]" />
          <p className="text-xs font-semibold text-[#1D1B18]">Esportazioni conservate</p>
        </div>
        {stato.esportazioni.length === 0 ? (
          <p className="mt-2 text-[11px] text-[#8B8578]">Nessuna esportazione per questo progetto.</p>
        ) : (
          stato.esportazioni.map((esportazione) => (
            <div key={esportazione.cartella} className="mt-2 border-t border-[#F1EADB] pt-2 text-[11px] text-[#4A443C]">
              <p className="break-all text-[10px] text-[#8B8578]">{esportazione.cartella}</p>
              <p className="mt-1">
                corrente: {esportazione.corrente.esiste ? "presente" : "assente"}
                {esportazione.corrente.revisione ? ` · revisione ${esportazione.corrente.revisione}` : ""}
                {esportazione.corrente.bytes ? ` · ${(esportazione.corrente.bytes / 1048576).toFixed(1)} MB` : ""}
              </p>
              {esportazione.archivio.length > 0 && (
                <ul className="mt-1 space-y-0.5">
                  {esportazione.archivio.map((voce) => (
                    <li key={voce.file} className="flex flex-wrap items-center gap-2 text-[10px] text-[#6C6459]">
                      <History className="h-3 w-3" /> {voce.nome} · {(voce.bytes / 1048576).toFixed(1)} MB
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))
        )}
      </div>

      <div className="rounded-2xl border border-[#E6DCC9] bg-white p-3">
        <p className="text-xs font-semibold text-[#1D1B18]">Revisioni del progetto</p>
        <ul className="mt-2 space-y-1">
          {stato.versioni.map((versione) => (
            <li key={versione.id} className="flex flex-wrap items-center gap-2 text-[11px] text-[#4A443C]">
              <span className="w-8 tabular-nums text-[#8B8578]">v{versione.version}</span>
              <span className="flex-1">{versione.summary}</span>
              <span className="text-[10px] text-[#8B8578]">{String(versione.created_at).slice(0, 16).replace("T", " ")}</span>
              <button
                type="button"
                onClick={() => void confronta(versione.version)}
                className="rounded-lg bg-[#F7F3EA] px-2 py-0.5 text-[10px] hover:bg-[#EDE6D9]"
              >
                confronta
              </button>
              <button
                type="button"
                onClick={() => void ripristina(versione.version)}
                className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-2 py-0.5 text-[10px] hover:bg-[#EDE6D9]"
              >
                <RotateCcw className="h-3 w-3" /> ripristina
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
