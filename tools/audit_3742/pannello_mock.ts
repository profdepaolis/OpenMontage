/**
 * 3.7.4.2 — il finto cervello del pannello per il collaudo dell'interfaccia.
 *
 * Risponde con i dati **veri** catturati dall'API (`cattura_pannello.py`) e
 * registra ogni chiamata: così si può verificare cosa il pannello manda davvero
 * quando l'utente tocca un controllo, senza avviare il server.
 */

import { readFileSync } from "node:fs";

const percorso = process.env.KORA_PANNELLO_FIXTURE || "";
const percorsoAnteprime = process.env.KORA_PANNELLO_ANTEPRIME || "";

const catturato = JSON.parse(readFileSync(percorso, "utf8"));
const anteprime = JSON.parse(readFileSync(percorsoAnteprime, "utf8"));

export const statoIniziale = catturato.stato;

export const chiamate: Array<Record<string, unknown>> = [];
(globalThis as unknown as { __koraChiamate: unknown }).__koraChiamate = chiamate;

export const koraApi = {
  getTipografia: async (projectId: string) => {
    chiamate.push({ tipo: "get", projectId });
    return statoIniziale;
  },
  salvaTipografia: async (projectId: string, payload: Record<string, unknown>) => {
    chiamate.push({ tipo: "salva", projectId, payload });
    return statoIniziale;
  },
  anteprimaTipografia: async (projectId: string, payload: Record<string, unknown>) => {
    chiamate.push({ tipo: "anteprima", projectId, payload });
    return anteprime.manuale;
  },
  applicaTipografia: async (projectId: string, payload: Record<string, unknown>) => {
    chiamate.push({ tipo: "applica", projectId, payload });
    return { ...statoIniziale, scene_ripulite: [] };
  },
  annullaTipografia: async (projectId: string) => {
    chiamate.push({ tipo: "annulla", projectId });
    return statoIniziale;
  },
  ripristinaTipografia: async (projectId: string, scena: number, indice?: number) => {
    chiamate.push({ tipo: "ripristina", projectId, scena, indice });
    return statoIniziale;
  },
  aggiornaTestiSchermo: async (projectId: string, payload: Record<string, unknown>) => {
    chiamate.push({ tipo: "testi", projectId, payload });
    return statoIniziale;
  },
};
