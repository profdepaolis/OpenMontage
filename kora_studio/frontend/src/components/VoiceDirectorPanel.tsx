"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  Lock,
  Mic,
  Play,
  RotateCcw,
  Save,
  Sparkles,
  Upload,
  Waves,
} from "lucide-react";
import { koraApi } from "@/lib/api";
import type { FirmaVariante, VoceStato } from "@/lib/api";

/**
 * Voice Director — la voce narrante si dirige anche dopo il montaggio.
 *
 * La sintesi non parte mai da sola: il pulsante «rigenera» chiede prima conferma
 * e mostra caratteri e costo stimato. La firma istituzionale è mostrata in una
 * scheda a parte, con il lucchetto: non è una voce narrante e non si tocca.
 */
export function VoiceDirectorPanel({ projectId }: { projectId: string; projectTitle?: string }) {
  const [stato, setStato] = useState<VoceStato | null>(null);
  const [testi, setTesti] = useState<Record<string, string>>({});
  const [regia, setRegia] = useState<Record<string, unknown>>({});
  const [errore, setErrore] = useState<string | null>(null);
  const [avviso, setAvviso] = useState<string | null>(null);
  const [conferma, setConferma] = useState<{ scena: number; testo: string; caratteri: number; costo: number } | null>(
    null
  );
  const [percorsoImport, setPercorsoImport] = useState("");
  const [variantiFirma, setVariantiFirma] = useState<FirmaVariante[]>([]);
  const [confermaFirma, setConfermaFirma] = useState<{ caratteri: number; costo: number | null } | null>(null);
  const [attesaFirma, setAttesaFirma] = useState(false);
  const audio = useRef<HTMLAudioElement | null>(null);

  const carica = useCallback(async () => {
    try {
      const dati = await koraApi.voceStato(projectId);
      setStato(dati);
      setTesti(Object.fromEntries(dati.segmenti.map((s) => [String(s.scene_number), s.testo])));
      setRegia({});
      setErrore(null);
    } catch (err) {
      setErrore((err as Error).message);
    }
  }, [projectId]);

  const caricaVarianti = useCallback(async () => {
    try {
      const dati = await koraApi.firmaVarianti();
      setVariantiFirma(dati.varianti || []);
    } catch {
      setVariantiFirma([]);
    }
  }, []);

  useEffect(() => {
    void carica();
    void caricaVarianti();
  }, [carica, caricaVarianti]);

  const valoreRegia = (chiave: string) => {
    if (regia[chiave] !== undefined) return regia[chiave] as number | string;
    return (stato?.configurazione as unknown as Record<string, number | string>)?.[chiave] ?? "";
  };

  const ascolta = (sorgente: string) => {
    if (!audio.current) return;
    audio.current.src = sorgente;
    void audio.current.play().catch(() => undefined);
  };

  const salva = async () => {
    setErrore(null);
    try {
      const esito = await koraApi.voceSalva(projectId, {
        ...(regia as Record<string, never>),
        testi,
        motivo: "Voice Director: regia e testi",
      });
      setStato(esito.stato);
      setRegia({});
      setAvviso(
        esito.testi_modificati.length
          ? `Salvato: testi corretti nelle scene ${esito.testi_modificati.join(", ")}. Nessuna chiamata al motore.`
          : "Regia salvata. Nessuna chiamata al motore."
      );
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  const ripristina = async () => {
    try {
      const esito = await koraApi.voceRipristina(projectId);
      if (!esito.ok) {
        setAvviso(esito.motivo || "nessuna regia precedente");
        return;
      }
      setStato(esito.stato);
      setRegia({});
      setAvviso("Regia ripristinata.");
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  /** Prima si chiede: senza conferma non parte nessuna sintesi. */
  const chiediRigenerazione = async (scena: number) => {
    setErrore(null);
    try {
      const esito = await koraApi.voceRigenera(projectId, scena, { conferma: false, testo: testi[String(scena)] });
      if (esito.richiede_conferma && esito.stima) {
        setConferma({
          scena,
          testo: testi[String(scena)] || "",
          caratteri: esito.stima.caratteri,
          costo: esito.stima.costo_stimato_eur,
        });
        setAvviso("Nessuna chiamata fatta: la rigenerazione attende la tua conferma.");
      } else if (!esito.ok) {
        setErrore(esito.motivo || "rigenerazione non possibile");
      }
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  const rigenera = async (scena: number) => {
    setErrore(null);
    try {
      const esito = await koraApi.voceRigenera(projectId, scena, {
        conferma: true,
        testo: testi[String(scena)],
      });
      setConferma(null);
      if (!esito.ok) {
        setErrore(esito.motivo || "rigenerazione non riuscita");
        return;
      }
      const montaggio = esito.montaggio || {};
      setAvviso(
        `Scena ${scena} rigenerata (${esito.chiamate_api ?? 0} chiamate, ${(esito.varianti || []).length} varianti)${
          montaggio.ok ? " e voce del progetto ricomposta" : ""
        }.`
      );
      if (esito.stato) setStato(esito.stato);
      else await carica();
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  const scegli = async (scena: number, file: string) => {
    try {
      const esito = await koraApi.voceScegliVariante(projectId, scena, file);
      if (!esito.ok) {
        setErrore(esito.motivo || "variante non selezionabile");
        return;
      }
      setAvviso(`Variante attiva sulla scena ${scena}: nessuna sintesi, nessun costo.`);
      await carica();
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  const importa = async () => {
    if (!percorsoImport.trim()) return;
    try {
      const esito = await koraApi.voceImporta(projectId, percorsoImport.trim());
      if (!esito.ok) {
        setErrore(esito.motivo || "import non riuscito");
        return;
      }
      setPercorsoImport("");
      setAvviso("Audio importato come voce del progetto.");
      await carica();
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  /** Una variante della firma costa una sintesi: prima si chiede, senza spendere nulla. */
  const chiediVarianteFirma = async () => {
    setErrore(null);
    try {
      const esito = await koraApi.firmaGeneraVariante({ conferma: false });
      if (esito.richiede_conferma) {
        setConfermaFirma({ caratteri: esito.caratteri || 0, costo: esito.costo_stimato_eur ?? null });
        setAvviso("Nessuna chiamata fatta: la variante della firma attende la tua conferma.");
      } else if (!esito.ok) {
        setErrore(esito.motivo || "variante non disponibile");
      }
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  const generaVarianteFirma = async () => {
    setAttesaFirma(true);
    setErrore(null);
    try {
      const esito = await koraApi.firmaGeneraVariante({
        conferma: true,
        nota: "variante dal pannello Voce",
      });
      setConfermaFirma(null);
      if (!esito.ok) {
        setErrore(esito.motivo || "variante non riuscita");
      } else {
        setAvviso(
          `Variante ${esito.variante} pronta (${esito.durata_sec ?? "?"} s): la firma ufficiale non è stata toccata.`
        );
        await caricaVarianti();
      }
    } catch (err) {
      setErrore((err as Error).message);
    } finally {
      setAttesaFirma(false);
    }
  };

  const approvaVarianteFirma = async (ident: string) => {
    const scelta = window.confirm(
      `Approvare in libreria la variante ${ident}?\n\n` +
        "L'asset ufficiale non viene sostituito: la variante resta una firma della libreria."
    );
    if (!scelta) return;
    try {
      const esito = await koraApi.firmaApprovaVariante(ident);
      if (!esito.ok) {
        setErrore(esito.motivo || "approvazione non riuscita");
        return;
      }
      setAvviso(`Variante ${ident} approvata in libreria: l'asset ufficiale è rimasto lo stesso.`);
      await caricaVarianti();
      await carica();
    } catch (err) {
      setErrore((err as Error).message);
    }
  };

  if (!stato) {
    return (
      <div className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4 text-xs text-[#6C6459]" data-kora-panel="voce">
        {errore ? `Voice Director non disponibile: ${errore}` : "Carico il Voice Director…"}
      </div>
    );
  }

  return (
    <div className="space-y-3" data-kora-panel="voce">
      {stato.ok === false && stato.serve_reel && (
        <div
          className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4 text-xs text-[#4A443C]"
          data-kora-serve-reel
        >
          <p className="font-semibold text-[#1D1B18]">Il Voice Director si usa dopo la produzione del Reel.</p>
          <p className="mt-1">{stato.motivo || "Questo progetto non ha ancora uno storyboard."}</p>
          <p className="mt-1 text-[11px] text-[#6C6459]">
            La firma istituzionale qui sotto è un asset approvato: esiste già, indipendente dal voiceover.
          </p>
        </div>
      )}

      <div className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4" data-kora-panel="voce-regia">
        <div className="flex items-start gap-2">
          <Mic className="mt-0.5 h-4 w-4 text-[#9A8052]" />
          <div className="w-full">
            <h3 className="text-sm font-semibold text-[#1D1B18]">Regia della voce</h3>
            <p className="mt-1 text-[11px] text-[#6C6459]">{stato.nota}</p>

            <div className="mt-3 grid gap-2 text-[11px] text-[#4A443C] md:grid-cols-4">
              <label className="flex flex-col gap-1">
                profilo
                <select
                  value={String(valoreRegia("profilo"))}
                  onChange={(event) => setRegia((r) => ({ ...r, profilo: event.target.value }))}
                  className="rounded-lg border border-[#E6DCC9] bg-white px-2 py-1"
                >
                  {(stato.profilo.disponibili.length ? stato.profilo.disponibili : [{ profilo: "brando", voice_id: "", origine: "" }]).map(
                    (voce) => (
                      <option key={voce.profilo} value={voce.profilo}>
                        {voce.profilo}
                      </option>
                    )
                  )}
                </select>
              </label>
              <label className="flex flex-col gap-1">
                velocità
                <input
                  type="number"
                  min={0.6}
                  max={1.6}
                  step={0.02}
                  value={Number(valoreRegia("velocita"))}
                  onChange={(event) => setRegia((r) => ({ ...r, velocita: Number(event.target.value) }))}
                  className="rounded-lg border border-[#E6DCC9] bg-white px-2 py-1"
                />
              </label>
              <label className="flex flex-col gap-1">
                pausa prima
                <input
                  type="number"
                  min={0}
                  max={3}
                  step={0.1}
                  value={Number(valoreRegia("pausa_prima_scena_sec"))}
                  onChange={(event) => setRegia((r) => ({ ...r, pausa_prima_scena_sec: Number(event.target.value) }))}
                  className="rounded-lg border border-[#E6DCC9] bg-white px-2 py-1"
                />
              </label>
              <label className="flex flex-col gap-1">
                pausa dopo
                <input
                  type="number"
                  min={0}
                  max={3}
                  step={0.1}
                  value={Number(valoreRegia("pausa_dopo_scena_sec"))}
                  onChange={(event) => setRegia((r) => ({ ...r, pausa_dopo_scena_sec: Number(event.target.value) }))}
                  className="rounded-lg border border-[#E6DCC9] bg-white px-2 py-1"
                />
              </label>
            </div>

            <label className="mt-2 flex flex-col gap-1 text-[11px] text-[#4A443C]">
              emozione
              <input
                value={String(valoreRegia("emozione"))}
                onChange={(event) => setRegia((r) => ({ ...r, emozione: event.target.value }))}
                placeholder="per esempio: calmo, sicuro, sorridente"
                className="rounded-lg border border-[#E6DCC9] bg-white px-2 py-1"
              />
            </label>

            <label className="mt-2 flex flex-col gap-1 text-[11px] text-[#4A443C]">
              pronuncia (una per riga: parola=lettura)
              <textarea
                rows={2}
                value={String(valoreRegia("pronuncia_testo") ?? Object.entries(stato.configurazione.pronuncia).map(([k, v]) => `${k}=${v}`).join("\n"))}
                onChange={(event) => {
                  const mappa: Record<string, string> = {};
                  event.target.value
                    .split("\n")
                    .map((riga) => riga.split("="))
                    .filter((pezzi) => pezzi.length === 2 && pezzi[0].trim())
                    .forEach(([parola, lettura]) => {
                      mappa[parola.trim()] = lettura.trim();
                    });
                  setRegia((r) => ({ ...r, pronuncia: mappa, pronuncia_testo: event.target.value }));
                }}
                className="rounded-lg border border-[#E6DCC9] bg-white px-2 py-1 font-mono text-[10px]"
              />
            </label>

            <div className="mt-2 flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => void salva()}
                className="flex items-center gap-1 rounded-lg bg-[#1D1B18] px-3 py-1.5 text-[11px] text-[#F7F3EA] hover:bg-[#33302B]"
              >
                <Save className="h-3 w-3" /> salva (senza sintesi)
              </button>
              <button
                type="button"
                onClick={() => void ripristina()}
                className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-3 py-1.5 text-[11px] text-[#4A443C] hover:bg-[#EDE6D9]"
              >
                <RotateCcw className="h-3 w-3" /> ripristina
              </button>
              <button
                type="button"
                onClick={() => ascolta(koraApi.voceAscoltoUrl(projectId, Date.now()))}
                className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-3 py-1.5 text-[11px] text-[#4A443C] hover:bg-[#EDE6D9]"
              >
                <Play className="h-3 w-3" /> ascolta la voce del progetto
              </button>
              <div className="flex items-center gap-1">
                <input
                  value={percorsoImport}
                  onChange={(event) => setPercorsoImport(event.target.value)}
                  placeholder="/Users/…/voce.mp3"
                  className="w-44 rounded-lg border border-[#E6DCC9] bg-white px-2 py-1 text-[10px]"
                />
                <button
                  type="button"
                  onClick={() => void importa()}
                  className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C] hover:bg-[#EDE6D9]"
                >
                  <Upload className="h-3 w-3" /> importa
                </button>
              </div>
            </div>

            <p className="mt-2 text-[10px] text-[#8B8578]">
              motore: {stato.motore.cartesia_pronta ? `pronto (${stato.motore.modello})` : stato.motore.motivo}
            </p>
          </div>
        </div>
      </div>

      <div className="space-y-2">
        {stato.segmenti.map((segmento) => (
          <div key={segmento.scene_number} className="rounded-2xl border border-[#E6DCC9] bg-white p-3">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-semibold text-[#1D1B18]">
                scena {segmento.scene_number}
                {segmento.is_outro ? " · outro" : ""} · {segmento.durata_scena_sec} s
              </p>
              <span className="text-[10px] text-[#8B8578]">
                {segmento.varianti.length} varianti · {segmento.attiva || "voce non ancora generata"}
              </span>
            </div>
            <textarea
              rows={2}
              value={testi[String(segmento.scene_number)] ?? segmento.testo}
              onChange={(event) =>
                setTesti((precedente) => ({ ...precedente, [String(segmento.scene_number)]: event.target.value }))
              }
              className="mt-2 w-full rounded-lg border border-[#E6DCC9] bg-[#FDFBF6] px-2 py-1 text-[11px] text-[#2B2823]"
            />
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => void chiediRigenerazione(segmento.scene_number)}
                className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C] hover:bg-[#EDE6D9]"
              >
                <Sparkles className="h-3 w-3" /> rigenera questo segmento
              </button>
              {segmento.varianti.map((variante) => (
                <span key={variante.file} className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => ascolta(variante.file)}
                    className="flex items-center gap-1 rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C]"
                  >
                    <Waves className="h-3 w-3" /> {variante.nome}
                  </button>
                  <button
                    type="button"
                    onClick={() => void scegli(segmento.scene_number, variante.file)}
                    disabled={variante.attiva}
                    className="rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C] hover:bg-[#EDE6D9] disabled:opacity-40"
                  >
                    {variante.attiva ? "attiva" : "usa questa"}
                  </button>
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="rounded-2xl border border-[#E6DCC9] bg-[#FBF7EF] p-4" data-kora-panel="firma">
        <div className="flex items-start gap-2">
          <Lock className="mt-0.5 h-4 w-4 text-[#9A8052]" />
          <div>
            <h3 className="text-sm font-semibold text-[#1D1B18]">Firma sonora istituzionale</h3>
            <p className="mt-1 text-[11px] text-[#6C6459]">{stato.firma.nota}</p>
            <dl className="mt-2 grid grid-cols-2 gap-1 text-[11px] text-[#4A443C] md:grid-cols-4">
              <div>
                <dt className="text-[#8B8578]">asset</dt>
                <dd>{stato.firma.esiste ? "presente" : "assente"}</dd>
              </div>
              <div>
                <dt className="text-[#8B8578]">approvato</dt>
                <dd>{stato.firma.approvato ? "sì" : "no"}</dd>
              </div>
              <div>
                <dt className="text-[#8B8578]">durata</dt>
                <dd>{stato.firma.durata_sec ? `${stato.firma.durata_sec} s` : "—"}</dd>
              </div>
              <div>
                <dt className="text-[#8B8578]">impronta</dt>
                <dd className="tabular-nums">{String(stato.firma.impronta || "—").slice(0, 12)}…</dd>
              </div>
            </dl>
            <p className="mt-2 text-[11px] text-[#6C6459]">Testo approvato: «{stato.firma.testo}»</p>

            <div className="mt-3 border-t border-[#EDE3D1] pt-3" data-kora-panel="firma-varianti">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-[11px] font-semibold text-[#4A443C]">Varianti da ascoltare prima di decidere</p>
                <button
                  type="button"
                  onClick={() => void chiediVarianteFirma()}
                  disabled={attesaFirma}
                  className="rounded-lg bg-[#1D1B18] px-2 py-1 text-[10px] text-[#F7F3EA] hover:bg-[#33302B] disabled:opacity-50"
                >
                  {attesaFirma ? "sintesi in corso…" : "genera una variante"}
                </button>
              </div>
              <p className="mt-1 text-[10px] text-[#8B8578]">
                Una variante nasce in una cartella separata e resta non approvata: l&apos;ufficiale non si tocca.
              </p>
              {variantiFirma.length === 0 ? (
                <p className="mt-2 text-[11px] text-[#8B8578]">Nessuna variante ancora.</p>
              ) : (
                <ul className="mt-2 space-y-1">
                  {variantiFirma.map((variante) => (
                    <li key={variante.variante} className="flex flex-wrap items-center gap-2 text-[11px] text-[#4A443C]">
                      <span className="tabular-nums">{variante.variante}</span>
                      <span className="text-[#8B8578]">{variante.durata_sec ? `${variante.durata_sec} s` : "—"}</span>
                      <button
                        type="button"
                        onClick={() => ascolta(koraApi.firmaVarianteAudioUrl(variante.variante, Date.now()))}
                        className="rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C] hover:bg-[#EDE6D9]"
                      >
                        ascolta
                      </button>
                      <button
                        type="button"
                        onClick={() => void approvaVarianteFirma(variante.variante)}
                        className="rounded-lg border border-[#E3B4A2] px-2 py-1 text-[10px] text-[#8C3B20] hover:bg-[#FDF3EF]"
                      >
                        approva come ufficiale
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              {confermaFirma && (
                <div
                  className="mt-2 rounded-xl border border-[#E3B4A2] bg-[#FDF3EF] p-2 text-[11px] text-[#8C3B20]"
                  data-kora-conferma-firma
                >
                  <p className="font-semibold">Generare una variante della firma è una sintesi a pagamento.</p>
                  <p className="mt-1">
                    {confermaFirma.caratteri} caratteri · costo stimato{" "}
                    {confermaFirma.costo == null ? "n/d" : `${confermaFirma.costo} €`}. Nessuna chiamata è stata fatta.
                  </p>
                  <div className="mt-2 flex gap-2">
                    <button
                      type="button"
                      onClick={() => void generaVarianteFirma()}
                      className="rounded-lg bg-[#8C3B20] px-2 py-1 text-[10px] text-white hover:bg-[#74301A]"
                    >
                      confermo, genera
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfermaFirma(null)}
                      className="rounded-lg bg-[#F7F3EA] px-2 py-1 text-[10px] text-[#4A443C]"
                    >
                      annulla
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {conferma && (
        <div className="rounded-2xl border border-[#E3B4A2] bg-[#FDF3EF] p-4 text-xs text-[#8C3B20]" data-kora-conferma>
          <p className="font-semibold">Rigenerare la scena {conferma.scena} è una sintesi a pagamento.</p>
          <p className="mt-1">
            {conferma.caratteri} caratteri · costo stimato {conferma.costo} €. Nessuna chiamata è stata fatta.
          </p>
          <p className="mt-1 line-clamp-2 text-[11px] text-[#6C6459]">{conferma.testo}</p>
          <div className="mt-2 flex gap-2">
            <button
              type="button"
              onClick={() => void rigenera(conferma.scena)}
              className="rounded-lg bg-[#8C3B20] px-3 py-1.5 text-[11px] text-white hover:bg-[#74301A]"
            >
              confermo, rigenera
            </button>
            <button
              type="button"
              onClick={() => setConferma(null)}
              className="rounded-lg bg-[#F7F3EA] px-3 py-1.5 text-[11px] text-[#4A443C]"
            >
              annulla
            </button>
          </div>
        </div>
      )}

      {avviso && (
        <p className="flex items-center gap-1 text-[11px] text-[#2F5D34]">
          <Check className="h-3 w-3" /> {avviso}
        </p>
      )}
      {errore && (
        <p className="flex items-center gap-1 text-[11px] text-[#8C3B20]">
          <AlertCircle className="h-3 w-3" /> {errore}
        </p>
      )}

      <audio ref={audio} className="hidden" />
    </div>
  );
}
