/**
 * 3.7.4.2 — collaudo dell'interfaccia Tipografia (DOM vero, componente vero).
 *
 * Monta `TypographyStudio.tsx` in jsdom con i dati catturati dall'API, tocca i
 * controlli come farebbe una persona e scrive:
 *
 *   collaudo_pannello.json  — l'elenco delle prove, con esito;
 *   pannello.html           — il pannello renderizzato, con il CSS dell'app;
 *   pannello_elementi.json  — l'inventario dei controlli trovati nel DOM.
 *
 * Uso (dalla cartella `frontend`, dove stanno react e lucide-react):
 *
 *   node ../tools/audit_3742/collaudo_pannello.mjs --uscita <cartella>
 *
 * Variabili: KORA_NODE_MODULES (dove stanno jsdom/esbuild se non sono qui).
 */

import { createRequire } from "node:module";
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, writeFileSync, existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath, pathToFileURL } from "node:url";

const QUI = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(QUI, "..", "..", "kora_studio", "frontend");
const richiedi = createRequire(join(FRONTEND, "package.json"));

function argomento(nome, ripiego) {
  const indice = process.argv.indexOf(`--${nome}`);
  return indice > 0 && process.argv[indice + 1] ? process.argv[indice + 1] : ripiego;
}

const USCITA = resolve(argomento("uscita", join(QUI, "..", "..", "consegna_3.7.4.2", "evidenze")));
const FIXTURE = argomento("fixture", join(USCITA, "stato_pannello.json"));
const ANTEPRIME = argomento("anteprime", join(USCITA, "anteprime.json"));
const MODULI = process.env.KORA_NODE_MODULES || "";

mkdirSync(USCITA, { recursive: true });

// jsdom ed esbuild stanno fuori dal progetto: si caricano da dove sono
function carica(nome) {
  const percorsi = [MODULI, join(FRONTEND, "node_modules"), QUI].filter(Boolean);
  for (const base of percorsi) {
    try {
      return richiedi(join(base, nome));
    } catch {
      /* prova il successivo */
    }
  }
  try {
    return richiedi(nome);
  } catch {
    console.error(`modulo «${nome}» non trovato: installarlo (npm i ${nome}) e ripetere.`);
    process.exit(2);
  }
}

const { JSDOM } = carica("jsdom");
const esbuild = carica("esbuild");

// ---------------------------------------------------------------- il bundle
const voce = join(QUI, "pannello_prova.tsx");
const finto = join(QUI, "pannello_mock.ts");
// il bundle è un attrezzo, non una consegna: va in una cartella temporanea
const bundlato = join(mkdtempSync(join(tmpdir(), "kora_pannello_")), "pannello_prova.bundle.mjs");
const risultatoBuild = await esbuild.build({
  entryPoints: [voce],
  bundle: true,
  format: "esm",
  platform: "node",
  jsx: "automatic",
  target: "node18",
  absWorkingDir: FRONTEND,
  nodePaths: [join(FRONTEND, "node_modules"), MODULI].filter(Boolean),
  alias: { "@/lib/api": finto, "@": join(FRONTEND, "src") },
  outfile: bundlato,
  logLevel: "error",
  define: { "process.env.NODE_ENV": "\"development\"" },
});
if (risultatoBuild.errors?.length) {
  console.error(risultatoBuild.errors);
  process.exit(1);
}

// ---------------------------------------------------------------- il DOM
const dom = new JSDOM(
  `<!doctype html><html lang="it"><head><meta charset="utf-8"></head><body><div id="radice"></div></body></html>`,
  { url: "http://localhost:8020/", pretendToBeVisual: true },
);
const { window } = dom;
globalThis.window = window;
globalThis.document = window.document;
Object.defineProperty(globalThis, "navigator", { value: window.navigator, configurable: true });
globalThis.HTMLElement = window.HTMLElement;
globalThis.HTMLInputElement = window.HTMLInputElement;
globalThis.HTMLSelectElement = window.HTMLSelectElement;
globalThis.Event = window.Event;
globalThis.MouseEvent = window.MouseEvent;
globalThis.Node = window.Node;
globalThis.getComputedStyle = window.getComputedStyle.bind(window);
globalThis.requestAnimationFrame = (callback) => setTimeout(() => callback(Date.now()), 0);
globalThis.cancelAnimationFrame = (id) => clearTimeout(id);
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
// React 19 nel DOM chiede `Element` e `Document`
globalThis.Element = window.Element;

globalThis.KORA_DEBUG = Boolean(process.env.KORA_DEBUG);
process.env.KORA_PANNELLO_FIXTURE = FIXTURE;
process.env.KORA_PANNELLO_ANTEPRIME = ANTEPRIME;

const modulo = await import(pathToFileURL(bundlato).href);
const radice = window.document.getElementById("radice");
const { esiti, html, chiamate, testo } = await modulo.esegui(radice);
if (process.env.KORA_DEBUG) {
  console.log("chiamate:", chiamate.map((c) => `${c.tipo}`).join(" · "));
  console.log("testo:", testo.replace(/\s+/g, " ").slice(-400));
}

// ---------------------------------------------------------------- i risultati
// il pannello è stato smontato: l'inventario si legge dall'HTML restituito
const vista = new JSDOM(`<!doctype html><body>${html}</body>`).window.document;
const controlli = {};
for (const nodo of vista.querySelectorAll("[aria-label]")) {
  const etichetta = nodo.getAttribute("aria-label");
  controlli[etichetta] = {
    tipo: nodo.getAttribute("role") || nodo.tagName.toLowerCase(),
    valore: "value" in nodo ? String(nodo.value ?? "") : nodo.textContent,
    tipoInput: nodo.getAttribute("type") || undefined,
  };
}

const cssTrovato = (() => {
  const cartelle = [join(FRONTEND, ".next", "static", "css"), join(FRONTEND, "out", "_next", "static", "css")];
  for (const cartella of cartelle) {
    if (!existsSync(cartella)) continue;
    const file = readdirSync(cartella).filter((n) => n.endsWith(".css"));
    if (file.length) return file.map((n) => readFileSync(join(cartella, n), "utf8")).join("\n");
  }
  return "";
})();

// Tailwind non è compilato qui: il layout resta leggibile con qualche regola
// minima, così l'artefatto si apre in un browser e mostra il pannello vero.
const cssRipiego = cssTrovato
  ? ""
  : `body{font-family:Inter,system-ui,sans-serif;background:#FAF7F1;padding:24px;color:#1D1B18}
     input,select{border:1px solid #DDD4C4;border-radius:6px;padding:2px 6px;font-size:11px;background:#fff}
     label{display:flex;flex-direction:column;gap:2px;font-size:11px;margin:4px 0}
     button{cursor:pointer;font-size:11px;padding:2px 8px;border-radius:8px;border:1px solid #DDD4C4;background:#fff;margin:2px}
     div{border-color:#EDE6D9}`;

writeFileSync(
  join(USCITA, "pannello.html"),
  `<!doctype html><html lang="it"><head><meta charset="utf-8">
<title>KORA Typography Studio · 3.7.4.2</title>
<style>${cssTrovato}
${cssRipiego}</style></head>
<body><div style="max-width:1200px;margin:0 auto">${html}</div></body></html>`,
  "utf8",
);
writeFileSync(join(USCITA, "pannello_elementi.json"), JSON.stringify(controlli, null, 1), "utf8");
writeFileSync(
  join(USCITA, "collaudo_pannello.json"),
  JSON.stringify(
    {
      versione: "3.7.4.2",
      quando: new Date().toISOString(),
      fronte: "TypographyStudio.tsx montato in jsdom con i dati dell'API",
      prove: esiti.length,
      superate: esiti.filter((e) => e.ok).length,
      fallite: esiti.filter((e) => !e.ok).map((e) => e.prova),
      controlli_trovati: Object.keys(controlli).length,
      esiti,
    },
    null,
    1,
  ),
  "utf8",
);

for (const esito of esiti) {
  console.log(`[${esito.ok ? "OK   " : "NO   "}] ${esito.prova}${esito.dettaglio ? ` — ${esito.dettaglio}` : ""}`);
}
const passate = esiti.filter((e) => e.ok).length;
console.log(`\n${passate}/${esiti.length} prove superate · ${Object.keys(controlli).length} controlli nel DOM · ${USCITA}`);
process.exit(esiti.every((e) => e.ok) ? 0 : 1);
