"use client";

import { useEffect } from "react";
import {
  BedDouble,
  Compass,
  Droplets,
  ExternalLink,
  MapPin,
  Mountain,
  Navigation,
  Pencil,
  RefreshCw,
  X,
} from "lucide-react";
import { STATO_BIVACCO_META, type Bivacco } from "@/types/bivacco";

interface BivaccoDetailCardProps {
  bivacco: Bivacco | null;
  detailLoading: boolean;
  detailError: string | null;
  onEdit: (bivacco: Bivacco) => void;
  onClose: () => void;
}

function formatHostname(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export default function BivaccoDetailCard({
  bivacco,
  detailLoading,
  detailError,
  onEdit,
  onClose,
}: BivaccoDetailCardProps) {
  useEffect(() => {
    if (!bivacco) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [bivacco, onClose]);

  if (!bivacco) {
    return null;
  }

  const statoMeta =
    STATO_BIVACCO_META[bivacco.stato] ?? STATO_BIVACCO_META.sconosciuto;
  const osmUrl = `https://www.openstreetmap.org/?mlat=${bivacco.lat}&mlon=${bivacco.lon}#map=15/${bivacco.lat}/${bivacco.lon}`;
  const googleMapsUrl = `https://www.google.com/maps/search/?api=1&query=${bivacco.lat},${bivacco.lon}`;

  const acquaLabel =
    bivacco.acqua_vicina === true
      ? "Disponibile"
      : bivacco.acqua_vicina === false
        ? "Assente"
        : "Non nota";

  return (
    <section
      aria-label={`Scheda dettaglio ${bivacco.nome}`}
      className="pointer-events-auto absolute right-3 bottom-3 left-3 z-[650] flex max-h-[62dvh] flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white/97 shadow-2xl backdrop-blur-md sm:top-[4.5rem] sm:right-4 sm:bottom-auto sm:left-auto sm:max-h-[calc(100dvh-5.5rem)] sm:w-[390px]"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3 border-b border-slate-200/80 bg-slate-50/90 px-4 py-3.5">
        <div className="min-w-0">
          <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-700">
            {bivacco.gruppo_montuoso}
          </p>
          <h2 className="mt-0.5 text-lg font-bold leading-snug text-slate-900">
            {bivacco.nome}
          </h2>
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${statoMeta.badgeClass}`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${statoMeta.dotClass}`} />
              {statoMeta.label}
            </span>
            <span className="inline-flex items-center gap-1 text-xs text-slate-600">
              <MapPin className="h-3.5 w-3.5 text-slate-400" />
              {bivacco.comune} ({bivacco.provincia})
            </span>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1">
          <button
            type="button"
            onClick={() => onEdit(bivacco)}
            aria-label="Modifica bivacco"
            title="Modifica bivacco"
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 shadow-xs transition hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-800"
          >
            <Pencil className="h-3.5 w-3.5" />
            <span>Modifica</span>
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Chiudi scheda dettaglio"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-200/70 hover:text-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Body */}
      <div className="alpine-scroll space-y-4 overflow-y-auto p-4">
        {detailLoading && (
          <div className="flex items-center gap-2 rounded-lg bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-800">
            <RefreshCw className="h-3.5 w-3.5 animate-spin" />
            Aggiornamento dettagli dal server...
          </div>
        )}

        {detailError && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            Impossibile aggiornare il dettaglio live ({detailError}). Mostrati i
            dati in cache.
          </div>
        )}

        {/* Metriche principali */}
        <div className="grid grid-cols-3 gap-2">
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-2.5">
            <div className="flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <Mountain className="h-3.5 w-3.5 text-emerald-700" />
              <span>Quota</span>
            </div>
            <p className="mt-1 font-mono text-sm font-bold text-slate-900">
              {bivacco.quota_m} m
            </p>
          </div>

          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-2.5">
            <div className="flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <BedDouble className="h-3.5 w-3.5 text-emerald-700" />
              <span>Posti</span>
            </div>
            <p className="mt-1 font-mono text-sm font-bold text-slate-900">
              {bivacco.posti_letto ?? "N/D"}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-2.5">
            <div className="flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <Droplets className="h-3.5 w-3.5 text-sky-600" />
              <span>Acqua</span>
            </div>
            <p className="mt-1 text-xs font-bold text-slate-900">
              {acquaLabel}
            </p>
          </div>
        </div>

        {/* Accesso */}
        <div>
          <div className="mb-1.5 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-600">
            <Navigation className="h-3.5 w-3.5 text-emerald-700" />
            <span>Accesso e sentieri</span>
          </div>
          <p className="rounded-xl border border-slate-200/80 bg-slate-50/60 p-3 text-sm leading-relaxed text-slate-700">
            {bivacco.note_accesso?.trim() ||
              "Nessuna nota di accesso disponibile per questo bivacco."}
          </p>
        </div>

        {/* Coordinate */}
        <div>
          <div className="mb-1.5 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-600">
            <Compass className="h-3.5 w-3.5 text-emerald-700" />
            <span>Coordinate WGS84</span>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/60 px-3 py-2.5">
            <span className="font-mono text-xs font-semibold text-slate-800">
              {bivacco.lat.toFixed(5)}, {bivacco.lon.toFixed(5)}
            </span>
            <div className="flex items-center gap-2">
              <a
                href={osmUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 rounded-md bg-white px-2 py-1 text-[11px] font-semibold text-slate-700 shadow-xs ring-1 ring-slate-200 transition hover:text-emerald-700"
              >
                OSM
                <ExternalLink className="h-3 w-3" />
              </a>
              <a
                href={googleMapsUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 rounded-md bg-white px-2 py-1 text-[11px] font-semibold text-slate-700 shadow-xs ring-1 ring-slate-200 transition hover:text-emerald-700"
              >
                Maps
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </div>
        </div>

        {/* Fonti */}
        {bivacco.fonti_url.length > 0 && (
          <div>
            <p className="mb-1.5 text-xs font-bold uppercase tracking-wider text-slate-600">
              Fonti informative
            </p>
            <div className="flex flex-wrap gap-1.5">
              {bivacco.fonti_url.map((url) => (
                <a
                  key={url}
                  href={url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-emerald-800 transition hover:border-emerald-300 hover:bg-emerald-50"
                >
                  <span>{formatHostname(url)}</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
