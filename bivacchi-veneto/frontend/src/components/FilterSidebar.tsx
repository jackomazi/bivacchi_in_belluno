"use client";

import {
  AlertCircle,
  BedDouble,
  ChevronLeft,
  Filter,
  MapPin,
  Mountain,
  RefreshCw,
  RotateCcw,
  SlidersHorizontal,
} from "lucide-react";
import {
  PROVINCE_TRIVENETO,
  STATO_BIVACCO_META,
  type Bivacco,
} from "@/types/bivacco";

interface FilterSidebarProps {
  isOpen: boolean;
  onToggleOpen: () => void;
  provincia: string;
  onProvinciaChange: (provincia: string) => void;
  quotaMin: string;
  quotaMax: string;
  onQuotaMinChange: (value: string) => void;
  onQuotaMaxChange: (value: string) => void;
  onApplyQuotaPreset: (min: string, max: string) => void;
  onResetFilters: () => void;
  hasActiveFilters: boolean;
  quotaRangeInvalid: boolean;
  bivacchi: Bivacco[];
  selectedId: string | null;
  onSelectBivacco: (bivacco: Bivacco) => void;
  loading: boolean;
  slowLoading: boolean;
  error: string | null;
  apiOnline: boolean | null;
  onRetry: () => void;
}

const QUOTA_PRESETS = [
  { label: "Tutte", min: "", max: "" },
  { label: "< 2000 m", min: "", max: "2000" },
  { label: "2000–2500 m", min: "2000", max: "2500" },
  { label: "> 2500 m", min: "2500", max: "" },
] as const;

export default function FilterSidebar({
  isOpen,
  onToggleOpen,
  provincia,
  onProvinciaChange,
  quotaMin,
  quotaMax,
  onQuotaMinChange,
  onQuotaMaxChange,
  onApplyQuotaPreset,
  onResetFilters,
  hasActiveFilters,
  quotaRangeInvalid,
  bivacchi,
  selectedId,
  onSelectBivacco,
  loading,
  slowLoading,
  error,
  apiOnline,
  onRetry,
}: FilterSidebarProps) {
  if (!isOpen) {
    return (
      <div className="pointer-events-none absolute top-4 left-4 z-[600]">
        <button
          type="button"
          onClick={onToggleOpen}
          className="pointer-events-auto flex items-center gap-2.5 rounded-2xl border border-slate-200/90 bg-white/95 px-4 py-2.5 text-sm font-semibold text-slate-800 shadow-xl backdrop-blur-md transition hover:bg-white"
        >
          <SlidersHorizontal className="h-4 w-4 text-emerald-700" />
          <span>Filtri & Bivacchi</span>
          <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-bold text-emerald-800">
            {bivacchi.length}
          </span>
        </button>
      </div>
    );
  }

  return (
    <aside
      aria-label="Barra laterale filtri e lista bivacchi"
      className="pointer-events-auto absolute top-3 bottom-3 left-3 z-[600] flex w-[calc(100vw-1.5rem)] max-w-[368px] flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white/95 shadow-2xl backdrop-blur-md sm:top-4 sm:bottom-4 sm:left-4"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3 border-b border-slate-200/80 bg-gradient-to-br from-emerald-950 via-emerald-900 to-slate-900 px-4 py-3.5 text-white">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <Mountain className="h-5 w-5 shrink-0 text-emerald-300" />
            <h1 className="truncate text-base font-bold tracking-tight">
              Bivacchi Veneto
            </h1>
          </div>
          <div className="mt-1 flex items-center gap-2 text-xs text-emerald-100/80">
            <span>OpenTopoMap · API FastAPI</span>
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                apiOnline === true
                  ? "bg-emerald-500/20 text-emerald-200"
                  : apiOnline === false
                    ? "bg-red-500/25 text-red-200"
                    : "bg-white/10 text-slate-200"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  apiOnline === true
                    ? "bg-emerald-400"
                    : apiOnline === false
                      ? "bg-red-400"
                      : "bg-slate-300"
                }`}
              />
              {apiOnline === true
                ? "Online"
                : apiOnline === false
                  ? "Offline"
                  : "Connessione"}
            </span>
          </div>
        </div>
        <button
          type="button"
          onClick={onToggleOpen}
          title="Riduci barra laterale"
          aria-label="Riduci barra laterale"
          className="rounded-lg p-1.5 text-emerald-100/80 transition hover:bg-white/10 hover:text-white"
        >
          <ChevronLeft className="h-4 w-4" />
        </button>
      </div>

      {/* Sezione Filtri */}
      <div className="space-y-4 border-b border-slate-200/80 bg-slate-50/70 px-4 py-3.5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-600">
            <Filter className="h-3.5 w-3.5 text-emerald-700" />
            <span>Filtri</span>
          </div>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={onResetFilters}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold text-emerald-700 transition hover:bg-emerald-50"
            >
              <RotateCcw className="h-3 w-3" />
              Ripristina
            </button>
          )}
        </div>

        {/* Filtro Provincia */}
        <div>
          <label className="mb-1.5 block text-xs font-semibold text-slate-700">
            Provincia
          </label>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filtro provincia">
            {PROVINCE_TRIVENETO.map((item) => {
              const active = provincia === item.code;
              return (
                <button
                  key={item.code || "ALL"}
                  type="button"
                  title={
                    item.region
                      ? `${item.fullName} (${item.region})`
                      : item.fullName
                  }
                  onClick={() => onProvinciaChange(item.code)}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-semibold transition ${
                    active
                      ? "border-emerald-700 bg-emerald-700 text-white shadow-sm"
                      : "border-slate-200 bg-white text-slate-700 hover:border-emerald-300 hover:text-emerald-800"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Filtro Quota */}
        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <label className="text-xs font-semibold text-slate-700">
              Quota (m s.l.m.)
            </label>
            <span className="font-mono text-[11px] text-slate-500">
              0 – 4000 m
            </span>
          </div>

          <div className="mb-2 flex flex-wrap gap-1.5">
            {QUOTA_PRESETS.map((preset) => {
              const isPresetActive =
                quotaMin === preset.min && quotaMax === preset.max;
              return (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => onApplyQuotaPreset(preset.min, preset.max)}
                  className={`rounded-md border px-2 py-0.5 text-[11px] font-medium transition ${
                    isPresetActive
                      ? "border-emerald-600 bg-emerald-50 text-emerald-800"
                      : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                  }`}
                >
                  {preset.label}
                </button>
              );
            })}
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label
                htmlFor="quota-min-input"
                className="mb-1 block text-[11px] font-medium text-slate-500"
              >
                Quota min (m)
              </label>
              <input
                id="quota-min-input"
                type="number"
                min={0}
                max={4000}
                step={50}
                placeholder="es. 1800"
                value={quotaMin}
                onChange={(e) => onQuotaMinChange(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-800 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
              />
            </div>
            <div>
              <label
                htmlFor="quota-max-input"
                className="mb-1 block text-[11px] font-medium text-slate-500"
              >
                Quota max (m)
              </label>
              <input
                id="quota-max-input"
                type="number"
                min={0}
                max={4000}
                step={50}
                placeholder="es. 3000"
                value={quotaMax}
                onChange={(e) => onQuotaMaxChange(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-800 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
              />
            </div>
          </div>

          {quotaRangeInvalid && (
            <p className="mt-1.5 text-[11px] font-medium text-red-600">
              La quota minima non può superare la quota massima.
            </p>
          )}
        </div>
      </div>

      {/* Risultati */}
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2 text-xs text-slate-600">
        <span className="font-semibold">
          {loading
            ? "Caricamento bivacchi..."
            : `${bivacchi.length} ${bivacchi.length === 1 ? "bivacco trovato" : "bivacchi trovati"}`}
        </span>
        {loading && (
          <RefreshCw className="h-3.5 w-3.5 animate-spin text-emerald-700" />
        )}
      </div>

      <div className="alpine-scroll flex-1 overflow-y-auto p-2.5">
        {loading && slowLoading && !error && (
          <div className="mb-2.5 flex items-start gap-2 rounded-xl border border-amber-200/90 bg-amber-50/90 px-3 py-2.5 text-xs text-amber-900">
            <RefreshCw className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin text-amber-700" />
            <p className="leading-relaxed">
              Avvio del server in corso, potrebbe volerci fino a 1 minuto...
            </p>
          </div>
        )}

        {error ? (
          <div className="rounded-xl border border-red-200 bg-red-50/80 p-3.5 text-xs text-red-800">
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <div className="space-y-2">
                <p className="font-semibold">Errore caricamento dati</p>
                <p className="leading-relaxed text-red-700">{error}</p>
                <button
                  type="button"
                  onClick={onRetry}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-red-700 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-red-800"
                >
                  <RefreshCw className="h-3 w-3" />
                  Riprova
                </button>
              </div>
            </div>
          </div>
        ) : !loading && bivacchi.length === 0 ? (
          <div className="flex flex-col items-center justify-center px-4 py-10 text-center">
            <Mountain className="mb-2 h-8 w-8 text-slate-300" />
            <p className="text-sm font-semibold text-slate-700">
              Nessun bivacco trovato
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Prova ad allargare i filtri di provincia o quota.
            </p>
          </div>
        ) : (
          <ul className="space-y-1.5">
            {bivacchi.map((bivacco) => {
              const isSelected = bivacco.id === selectedId;
              const statoMeta =
                STATO_BIVACCO_META[bivacco.stato] ??
                STATO_BIVACCO_META.sconosciuto;

              return (
                <li key={bivacco.id}>
                  <button
                    type="button"
                    onClick={() => onSelectBivacco(bivacco)}
                    className={`w-full rounded-xl border p-3 text-left transition ${
                      isSelected
                        ? "border-emerald-600 bg-emerald-50/90 shadow-sm"
                        : "border-slate-200/80 bg-white hover:border-emerald-300 hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-900">
                          {bivacco.nome}
                        </p>
                        <p className="mt-0.5 flex items-center gap-1 truncate text-xs text-slate-500">
                          <MapPin className="h-3 w-3 shrink-0 text-slate-400" />
                          <span>
                            {bivacco.gruppo_montuoso} · {bivacco.comune} (
                            {bivacco.provincia})
                          </span>
                        </p>
                      </div>
                      <span className="shrink-0 rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs font-bold text-slate-800">
                        {bivacco.quota_m} m
                      </span>
                    </div>

                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-600">
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        <span
                          className={`h-2 w-2 rounded-full ${statoMeta.dotClass}`}
                        />
                        {statoMeta.label}
                      </span>
                      {bivacco.posti_letto !== null && (
                        <span className="inline-flex items-center gap-1 text-slate-500">
                          <BedDouble className="h-3 w-3" />
                          {bivacco.posti_letto}{" "}
                          {bivacco.posti_letto === 1 ? "posto" : "posti"}
                        </span>
                      )}
                    </div>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </aside>
  );
}
