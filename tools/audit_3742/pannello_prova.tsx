/**
 * 3.7.4.2 — il pannello Tipografia, provato come lo prova una persona.
 *
 * Il componente **vero** (`TypographyStudio.tsx`) viene montato in un DOM
 * (jsdom) con i dati veri dell'API e un finto client che registra le chiamate:
 * ogni controllo viene cercato per la sua etichetta accessibile, toccato, e si
 * verifica cosa il pannello manda al motore.
 *
 * Non è una prova di pixel: è la prova che i controlli ci sono, si toccano e
 * fanno la cosa giusta — cioè che l'interfaccia è usabile, non solo che gli
 * endpoint rispondono.
 */

import React, { act } from "react";
import { createRoot } from "react-dom/client";

import { TypographyStudio } from "../../kora_studio/frontend/src/components/TypographyStudio";
import { chiamate, statoIniziale } from "./pannello_mock";

type Esito = { prova: string; ok: boolean; dettaglio: string };

const esiti: Esito[] = [];

function prova(nome: string, ok: boolean, dettaglio = ""): void {
  esiti.push({ prova: nome, ok: Boolean(ok), dettaglio });
}

function trova(radice: ParentNode, selettore: string): HTMLElement | null {
  return radice.querySelector(selettore) as HTMLElement | null;
}

/** Un controllo, cercato come lo trova una persona: per la sua etichetta. */
function perEtichetta(radice: ParentNode, etichetta: string): HTMLElement | null {
  return trova(radice, `[aria-label="${etichetta.replace(/"/g, '\\"')}"]`);
}

function perTesto(radice: ParentNode, testo: string, tag = "button"): HTMLElement | null {
  const nodi = Array.from(radice.querySelectorAll(tag)) as HTMLElement[];
  return nodi.find((n) => (n.textContent || "").replace(/\s+/g, " ").trim().includes(testo)) || null;
}

function sezione(radice: ParentNode, titolo: string): HTMLElement | null {
  const bottoni = Array.from(radice.querySelectorAll("button[aria-expanded]")) as HTMLElement[];
  return bottoni.find((b) => (b.textContent || "").includes(titolo)) || null;
}

async function apriSezione(radice: ParentNode, titolo: string): Promise<boolean> {
  const bottone = sezione(radice, titolo);
  if (!bottone) return false;
  if (bottone.getAttribute("aria-expanded") === "false") {
    await act(async () => {
      bottone.click();
    });
  }
  return true;
}

function scrivi(elemento: HTMLElement | null, valore: string | number): boolean {
  if (!elemento) return false;
  const setter = Object.getOwnPropertyDescriptor(
    (elemento as HTMLInputElement & { tagName: string }).tagName === "SELECT"
      ? window.HTMLSelectElement.prototype
      : window.HTMLInputElement.prototype,
    "value"
  )?.set;
  setter?.call(elemento, String(valore));
  elemento.dispatchEvent(new Event("input", { bubbles: true }));
  elemento.dispatchEvent(new Event("change", { bubbles: true }));
  return true;
}

async function clicca(elemento: HTMLElement | null): Promise<boolean> {
  if (!elemento) return false;
  await act(async () => {
    elemento.click();
  });
  return true;
}

async function attendi(ms: number): Promise<void> {
  await act(async () => {
    await new Promise((risolvi) => setTimeout(risolvi, ms));
  });
}

let segnaposto = 0;

/** Da dove guardare: tutto ciò che è stato chiamato dopo questo punto. */
function segna(): number {
  segnaposto = chiamate.length;
  return segnaposto;
}

function ultimoSalvataggio(da = segnaposto): Record<string, unknown> | null {
  for (let i = chiamate.length - 1; i >= da; i -= 1) {
    if (chiamate[i].tipo === "salva") return chiamate[i].payload as Record<string, unknown>;
  }
  return null;
}

function ultimaAnteprima(da = segnaposto): Record<string, unknown> | null {
  for (let i = chiamate.length - 1; i >= da; i -= 1) {
    if (chiamate[i].tipo === "anteprima") return chiamate[i].payload as Record<string, unknown>;
  }
  return null;
}

/** Le chiavi davvero presenti nel payload di salvataggio (differenza, non tutto). */
function chiaviSalvate(payload: Record<string, unknown> | null): string[] {
  if (!payload) return [];
  if (payload.globale && typeof payload.globale === "object") {
    return Object.keys(payload.globale as Record<string, unknown>);
  }
  const scene = (payload.scene || {}) as Record<string, { stile?: object; testi?: Record<string, object> }>;
  const prima = Object.values(scene)[0];
  if (!prima) return [];
  if (prima.stile) return Object.keys(prima.stile);
  const testi = prima.testi || {};
  const primo = Object.values(testi)[0];
  return primo ? Object.keys(primo) : [];
}

function contrastoSalvato(payload: Record<string, unknown> | null): Record<string, unknown> {
  if (!payload) return {};
  if (payload.globale) return ((payload.globale as Record<string, unknown>).contrasto || {}) as Record<string, unknown>;
  const scene = (payload.scene || {}) as Record<string, { stile?: Record<string, unknown>; testi?: Record<string, Record<string, unknown>> }>;
  const prima = Object.values(scene)[0];
  if (!prima) return {};
  if (prima.stile?.contrasto) return prima.stile.contrasto as Record<string, unknown>;
  const testi = prima.testi || {};
  const primo = Object.values(testi)[0];
  return ((primo || {}) as Record<string, unknown>).contrasto as Record<string, unknown>;
}

export async function esegui(
  contenitore: HTMLElement,
): Promise<{ esiti: Esito[]; html: string; chiamate: Array<Record<string, unknown>>; testo: string }> {
  const root = createRoot(contenitore);
  await act(async () => {
    root.render(<TypographyStudio projectId="prj_collaudo" projectTitle="Teaser 01 · Il vento" />);
  });
  await attendi(80); // lascia girare l'effetto che arma il debounce dell'anteprima
  await attendi(800); // caricamento + prima anteprima (450 ms di debounce)

  // ---------------------------------------------------------------- 1 · c'è
  prova(
    "il pannello si apre sul progetto vero",
    (contenitore.textContent || "").includes("KORA Typography Studio") &&
      (contenitore.textContent || "").includes("Teaser 01"),
    (contenitore.textContent || "").slice(0, 80),
  );
  const primaAnteprima = chiamate.filter((c) => c.tipo === "anteprima").length;
  await clicca(perTesto(contenitore, "Aggiorna"));
  await attendi(250);
  prova(
    "il pulsante «Aggiorna» ridisegna l'anteprima",
    chiamate.filter((c) => c.tipo === "anteprima").length > primaAnteprima,
    `${chiamate.filter((c) => c.tipo === "anteprima").length} anteprime richieste`,
  );
  const immagineAnteprima = trova(contenitore, 'img[alt="Anteprima del testo"]') as HTMLImageElement | null;
  prova(
    "l'anteprima è disegnata dal motore (immagine + verdetto)",
    Boolean(immagineAnteprima) && (contenitore.textContent || "").toLowerCase().includes("contrasto"),
    immagineAnteprima
      ? `immagine ${(immagineAnteprima.src || "").slice(0, 32)}… · verdetto presente`
      : `nessuna immagine · testo: ${(contenitore.textContent || "").slice(0, 120)}`,
  );

  // ------------------------------------------------- 2 · inventario controlli
  const inventario: Array<[string, string]> = [
    ["X", "geometria"],
    ["Y", "geometria"],
    ["rotazione", "geometria"],
    ["opacita", "geometria"],
    ["Dimensione", "carattere"],
    ["Peso", "carattere"],
    ["interlinea", "carattere"],
    ["spaziatura", "carattere"],
    ["Colore HEX", "colore"],
    ["Rapporto minimo", "colore"],
    ["durata_animazione", "animazioni"],
  ];
  for (const [etichetta, dove] of inventario) {
    const aperta = await apriSezione(contenitore, dove === "geometria" ? "Geometria" : dove === "carattere" ? "Carattere" : dove === "colore" ? "Colore e contrasto" : "Animazioni");
    prova(`controllo «${etichetta}» presente e visibile`, aperta && Boolean(perEtichetta(contenitore, etichetta)), aperta ? "" : "sezione non trovata");
  }

  const rinforzi: Array<[string, string, string[]]> = [
    ["ombra", "Ombra", ["ombra Intensità", "ombra Distanza (px)", "ombra Sfocatura (px)", "ombra colore HEX"]],
    ["contorno", "Contorno", ["contorno Spessore (px)", "contorno Intensità", "contorno colore HEX"]],
    ["gradiente", "Gradiente", ["gradiente Intensità", "gradiente colore HEX"]],
    ["sfondo", "Sfondo e scrim", ["sfondo Opacità", "sfondo Raggio (px)", "sfondo Margine orizz. (px)", "sfondo Margine vert. (px)", "sfondo colore HEX"]],
  ];
  for (const [chiave, titolo, controlli] of rinforzi) {
    const aperta = await apriSezione(contenitore, titolo);
    const presenti = controlli.filter((c) => Boolean(perEtichetta(contenitore, c)));
    prova(
      `${titolo}: interruttore, colore e numeri`,
      aperta && Boolean(perEtichetta(contenitore, `${titolo}: attivo`)) && presenti.length === controlli.length,
      presenti.length === controlli.length ? controlli.join(", ") : `mancano: ${controlli.filter((c) => !presenti.includes(c)).join(", ")}`,
    );
  }

  const strategie = [
    "Strategia Scrim localizzato",
    "Strategia Gradiente localizzato",
    "Strategia Riposizionamento in area sicura",
    "Strategia Ombra adattiva",
    "Strategia Contorno",
  ];
  const strategiePresenti = strategie.filter((s) => Boolean(perEtichetta(contenitore, s)));
  prova(
    "le strategie ammesse hanno un interruttore vero",
    strategiePresenti.length === strategie.length,
    `trovati ${strategiePresenti.length}/${strategie.length}`,
  );

  // ----------------------------------------------------- 3 · si toccano davvero
  // (a) cambio del colore HEX: si salva SOLO il contrasto, non tutto lo stile
  segna();
  await act(async () => {
    scrivi(perEtichetta(contenitore, "Colore HEX"), "#E8452B");
  });
  await attendi(80);
  await attendi(650);
  await clicca(perTesto(contenitore, "Salva per il progetto"));
  await attendi(150);
  const payloadColore = ultimoSalvataggio();
  const chiaviColore = chiaviSalvate(payloadColore);
  prova(
    "cambiare il colore salva solo il contrasto (niente ripristini)",
    chiaviColore.length === 1 && chiaviColore[0] === "contrasto",
    `campi inviati: ${chiaviColore.join(", ") || "nessuno"}`,
  );
  prova(
    "il colore scelto arriva al motore, in maiuscolo",
    String(contrastoSalvato(payloadColore).colore || "") === "#E8452B",
    JSON.stringify({ colore: contrastoSalvato(payloadColore).colore, automatico: contrastoSalvato(payloadColore).automatico }),
  );
  prova(
    "scegliere un colore mette il pannello in manuale",
    contrastoSalvato(payloadColore).automatico === false,
    String(contrastoSalvato(payloadColore).automatico),
  );

  // (b) modifica su un altro campo: il colore digitato non si perde
  segna();
  const campoDimensione = perEtichetta(contenitore, "Dimensione");
  await act(async () => {
    scrivi(campoDimensione, 74);
  });
  await clicca(perTesto(contenitore, "Salva per il progetto"));
  await attendi(150);
  const payloadDimensione = ultimoSalvataggio();
  prova(
    "modificare un secondo campo non riporta indietro il primo",
    Boolean(campoDimensione) && chiaviSalvate(payloadDimensione).includes("dimensione"),
    `campo ${campoDimensione ? "trovato" : "assente"} · campi inviati: ${chiaviSalvate(payloadDimensione).join(", ")}`,
  );

  // (c) interruttore «correzioni automatiche»
  segna();
  const correzioni = perEtichetta(contenitore, "Consenti correzioni automatiche anche in manuale");
  prova("l'interruttore delle correzioni automatiche esiste", Boolean(correzioni), correzioni ? "presente" : "assente");
  if (correzioni && !(correzioni as HTMLInputElement).checked) {
    await clicca(correzioni);
  }
  await clicca(perTesto(contenitore, "Salva per il progetto"));
  await attendi(150);
  const payloadCorrezioni = ultimoSalvataggio();
  prova(
    "l'interruttore arriva al motore",
    contrastoSalvato(payloadCorrezioni).correzioni_automatiche === true,
    JSON.stringify({ correzioni: contrastoSalvato(payloadCorrezioni).correzioni_automatiche }),
  );

  // (d) spegnere una strategia
  segna();
  const strategiaScrim = perEtichetta(contenitore, "Strategia Scrim localizzato");
  const primaDelClic = Boolean((strategiaScrim as HTMLInputElement | null)?.checked);
  await clicca(strategiaScrim);
  await clicca(perTesto(contenitore, "Salva per il progetto"));
  await attendi(150);
  const payloadStrategia = ultimoSalvataggio();
  const sfondo = (contrastoSalvato(payloadStrategia).sfondo || {}) as Record<string, unknown>;
  prova(
    "l'interruttore di «Scrim localizzato» cambia lo stato nel motore",
    Boolean(strategiaScrim) && sfondo.consentito === !primaDelClic,
    `era ${primaDelClic} · nel motore ${String(sfondo.consentito)}`,
  );

  // (e) un rinforzo: ombra con colore e distanza
  segna();
  await apriSezione(contenitore, "Ombra");
  await act(async () => {
    scrivi(perEtichetta(contenitore, "ombra Distanza (px)"), 9);
  });
  await act(async () => {
    scrivi(perEtichetta(contenitore, "ombra colore HEX"), "#8B1E3F");
  });
  await clicca(perTesto(contenitore, "Salva per il progetto"));
  await attendi(150);
  const ombra = (contrastoSalvato(ultimoSalvataggio()).ombra || {}) as Record<string, unknown>;
  prova(
    "colore e distanza dell'ombra arrivano al motore",
    ombra.offset === 9 && ombra.colore === "#8B1E3F",
    JSON.stringify(ombra),
  );

  // (f) durata delle animazioni
  segna();
  await apriSezione(contenitore, "Animazioni");
  await act(async () => {
    scrivi(perEtichetta(contenitore, "durata_animazione"), 1.2);
  });
  await clicca(perTesto(contenitore, "Salva per il progetto"));
  await attendi(150);
  const globaleAnim = ((ultimoSalvataggio() || {}).globale || {}) as Record<string, unknown>;
  prova(
    "la durata dell'animazione si salva",
    globaleAnim.durata_animazione === 1.2,
    JSON.stringify({ durata_animazione: globaleAnim.durata_animazione }),
  );

  // (g) i tre livelli: progetto, scena, testo
  segna();
  await act(async () => {
    scrivi(perEtichetta(contenitore, "X"), 35);
  });
  await clicca(perTesto(contenitore, "Salva per la scena"));
  await attendi(120);
  const payloadScena = ultimoSalvataggio();
  prova(
    "«Salva per la scena» scrive sul livello scena",
    Boolean(payloadScena && payloadScena.scene),
    JSON.stringify(payloadScena && Object.keys(payloadScena)),
  );

  segna();
  await act(async () => {
    scrivi(perEtichetta(contenitore, "Y"), -25);
  });
  await clicca(perTesto(contenitore, "Salva solo questo testo"));
  await attendi(120);
  const payloadTesto = ultimoSalvataggio();
  const primoTesto = payloadTesto
    ? Object.values(((payloadTesto.scene || {}) as Record<string, { testi?: Record<string, unknown> }>)[Object.keys(payloadTesto.scene as object)[0]]?.testi || {})[0]
    : undefined;
  prova(
    "«Salva solo questo testo» scrive sul livello testo",
    Boolean(primoTesto && Object.keys(primoTesto as object).length),
    JSON.stringify(payloadTesto && ((payloadTesto.scene || {}) as Record<string, unknown>)),
  );

  // (h) l'anteprima segue il pannello, con lo stile in bozza
  await attendi(80);
  await attendi(700);
  const inviato = (ultimaAnteprima(0) || {}) as Record<string, unknown>;
  const bozzaInviata = (inviato.override_testo || {}) as Record<string, unknown>;
  prova(
    "l'anteprima riceve lo stile che l'utente sta scegliendo",
    Boolean(inviato.override_testo) && bozzaInviata.dimensione === 74,
    JSON.stringify({ scena: inviato.scena, dimensione: bozzaInviata.dimensione }),
  );

  // (i) nessuna richiesta parte senza progetto
  prova(
    "tutte le chiamate portano il progetto giusto",
    chiamate.length > 0 && chiamate.every((c) => c.projectId === "prj_collaudo"),
    `${chiamate.length} chiamate: ${Array.from(new Set(chiamate.map((c) => String(c.tipo)))).join(", ")}`,
  );

  const html = contenitore.innerHTML;
  const testo = contenitore.textContent || "";
  await act(async () => {
    root.unmount();
  });
  return { esiti, html, chiamate, testo };
}

export { statoIniziale };
