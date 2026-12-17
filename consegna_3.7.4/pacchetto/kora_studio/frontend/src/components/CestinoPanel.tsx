"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, RotateCcw, Trash2 } from "lucide-react";
import { koraApi } from "@/lib/api";
import type { CestinoProgetto } from "@/lib/api";

/**
 * Cestino — niente si distrugge per sbaglio.
 *
 * L'elenco viene dal database (eliminazione logica, migrazione v5), il ripristino
 * è un clic, e l'eliminazione definitiva chiede di **digitare il titolo esatto**:
 * non è una formalità, è la stessa conferma che chiede l'API (400 senza titolo).
 * Il pulsante resta disabilitato finché il testo non coincide.
 */
export function CestinoPanel({ onCambio }: { onCambio?: () => void }) {
  const [progetti, setProgetti] = useState<CestinoProgetto[] | null>(null);
  const [errore, setErrore] = useState<string | null>(null);
  const [avviso, setAvviso] = useState<string | null>(null);
  const [conferma, setConferma] = useState<Record<string, string>>({});
  const [inCorso, setInCorso] = useState<string | null>(null);

  const carica = useCallback(async () => {
    try {
      const elenco = await koraApi.cestino();
      setProgetti(Array.isArray(elenco) ? elenco : []);
      setErrore(null);
    } catch (err) {
      setErrore((err as Error).message);
    }
  }, []);

  useEffect(() => {
    void carica();
  }, [carica]);

  const ripristina = async (progetto: CestinoProgetto) => {
    setInCorso(progetto.id);
    try {
      await koraApi.ripristinaDalCestino(progetto.id);
      setAvviso(`«${progetto.title}» è tornato nei progetti.`);
      await carica();
      onCambio?.();
    } catch (err) {
      setErrore((err as Error).message);
    } finally {
      setInCorso(null);
    }
  };

  const elimina = async (progetto: CestinoProgetto) => {
    const digitato = conferma[progetto.id] || "";
    if (digitato !== progetto.title) return;
    setInCorso(progetto.id);
    try {
      await koraApi.svuotaDalCestino(progetto.id, digitato);
      setAvviso(`«${progetto.title}» eliminato definitivamente.`);
      setConferma((precedente) => ({ ...precedente, [progetto.id]: "" }));
      await carica();
      onCambio?.();
    } catch (err) {
      setErrore((err as Error).message);
    } finally {
      setInCorso(null);
    }
  };

  if (!progetti) {
    return (
      <div className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4 text-xs text-[#6C6459]" data-kora-panel="cestino">
        {errore ? `Cestino non disponibile: ${errore}` : "Carico il cestino…"}
      </div>
    );
  }

  return (
    <div className="space-y-3" data-kora-panel="cestino">
      <div className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4">
        <h3 className="text-sm font-semibold text-[#1D1B18]">Cestino</h3>
        <p className="mt-1 text-[11px] text-[#6C6459]">
          I progetti cestinati conservano materiali e video. Il ripristino è immediato; l&apos;eliminazione
          definitiva chiede il titolo esatto, perché non si torna indietro.
        </p>
        {avviso && <p className="mt-2 text-[11px] text-[#2F5D34]">{avviso}</p>}
        {errore && (
          <p className="mt-2 flex items-center gap-1 text-[11px] text-[#8C3B20]">
            <AlertCircle className="h-3 w-3" /> {errore}
          </p>
        )}
      </div>

      {progetti.length === 0 ? (
        <p className="rounded-2xl border border-[#E6DCC9] bg-white p-4 text-xs text-[#8B8578]">
          Il cestino è vuoto.
        </p>
      ) : (
        <div className="space-y-2">
          {progetti.map((progetto) => {
            const digitato = conferma[progetto.id] || "";
            const corrisponde = digitato === progetto.title;
            return (
              <div key={progetto.id} className="rounded-2xl border border-[#E6DCC9] bg-white p-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-semibold text-[#1D1B18]">{progetto.title}</p>
                    <p className="mt-0.5 text-[10px] text-[#8B8578]">
                      {progetto.id}
                      {progetto.deleted_at ? ` · cestinato il ${String(progetto.deleted_at).slice(0, 10)}` : ""}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void ripristina(progetto)}
                    disabled={inCorso === progetto.id}
                    className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C] hover:bg-[#EDE6D9] disabled:opacity-40"
                  >
                    <RotateCcw className="h-3 w-3" /> ripristina
                  </button>
                </div>

                <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-[#F1EADB] pt-2">
                  <span className="text-[10px] text-[#8B8578]">per eliminarlo, scrivi «{progetto.title}»:</span>
                  <input
                    value={digitato}
                    onChange={(event) =>
                      setConferma((precedente) => ({ ...precedente, [progetto.id]: event.target.value }))
                    }
                    className="w-48 rounded-lg border border-[#E6DCC9] px-2 py-1 text-[10px]"
                    aria-label={`conferma eliminazione ${progetto.title}`}
                  />
                  <button
                    type="button"
                    onClick={() => void elimina(progetto)}
                    disabled={!corrisponde || inCorso === progetto.id}
                    className="flex items-center gap-1 rounded-lg bg-[#8C3B20] px-2 py-1 text-[10px] text-white hover:bg-[#74301A] disabled:cursor-not-allowed disabled:bg-[#C9B9AE]"
                  >
                    <Trash2 className="h-3 w-3" /> elimina definitivamente
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
