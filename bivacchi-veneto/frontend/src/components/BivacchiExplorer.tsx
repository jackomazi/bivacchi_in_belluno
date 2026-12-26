"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Plus, RefreshCw } from "lucide-react";
import BivacchiMap from "@/components/BivacchiMap";
import BivaccoDetailCard from "@/components/BivaccoDetailCard";
import BivaccoFormDrawer, {
  type BivaccoFormMode,
} from "@/components/BivaccoFormDrawer";
import FilterSidebar from "@/components/FilterSidebar";
import { fetchBivacchi, fetchBivaccoById, fetchHealth } from "@/lib/api";
import type { BivacchiFilterParams, Bivacco } from "@/types/bivacco";

function parseQuotaInput(raw: string): number | undefined {
  const trimmed = raw.trim();
  if (trimmed === "") {
    return undefined;
  }
  const parsed = Number(trimmed);
  if (!Number.isFinite(parsed) || parsed < 0 || parsed > 4000) {
    return undefined;
  }
  return Math.round(parsed);
}

export default function BivacchiExplorer() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [provincia, setProvincia] = useState("");
  const [quotaMinInput, setQuotaMinInput] = useState("");
  const [quotaMaxInput, setQuotaMaxInput] = useState("");

  const [bivacchi, setBivacchi] = useState<Bivacco[]>([]);
  const [loading, setLoading] = useState(true);
  const [slowLoading, setSlowLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  const [selectedBivacco, setSelectedBivacco] = useState<Bivacco | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const detailAbortRef = useRef<AbortController | null>(null);

  const [formMode, setFormMode] = useState<BivaccoFormMode | null>(null);
  const [editingBivacco, setEditingBivacco] = useState<Bivacco | null>(null);
  const [pickLocationMode, setPickLocationMode] = useState(false);
  const [pickedCoords, setPickedCoords] = useState<{
    lat: number;
    lon: number;
  } | null>(null);
  const [draftCoords, setDraftCoords] = useState<{
    lat: number;
    lon: number;
  } | null>(null);

  const isFormOpen = formMode !== null;

  const parsedQuotaMin = useMemo(
    () => parseQuotaInput(quotaMinInput),
    [quotaMinInput],
  );
  const parsedQuotaMax = useMemo(
    () => parseQuotaInput(quotaMaxInput),
    [quotaMaxInput],
  );

  const quotaRangeInvalid =
    parsedQuotaMin !== undefined &&
    parsedQuotaMax !== undefined &&
    parsedQuotaMin > parsedQuotaMax;

  const hasActiveFilters =
    provincia !== "" || quotaMinInput.trim() !== "" || quotaMaxInput.trim() !== "";

  // Avviso discreto se il backend impiega >5s (es. cold start Render Free)
  useEffect(() => {
    if (!loading) {
      setSlowLoading(false);
      return;
    }

    const timer = setTimeout(() => {
      setSlowLoading(true);
    }, 5000);

    return () => {
      clearTimeout(timer);
    };
  }, [loading]);

  // Healthcheck iniziale del backend FastAPI
  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then(() => setApiOnline(true))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setApiOnline(false);
      });
    return () => controller.abort();
  }, [reloadNonce]);

  // Caricamento bivacchi filtrati da GET /bivacchi
  useEffect(() => {
    if (quotaRangeInvalid) {
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);

      const params: BivacchiFilterParams = {};
      if (provincia) {
        params.provincia = provincia;
      }
      if (parsedQuotaMin !== undefined) {
        params.quota_min = parsedQuotaMin;
      }
      if (parsedQuotaMax !== undefined) {
        params.quota_max = parsedQuotaMax;
      }

      try {
        const items = await fetchBivacchi(params, controller.signal);
        setBivacchi(items);
        setApiOnline(true);

        // Mantieni selezionato il bivacco se ancora presente nei risultati filtrati
        setSelectedBivacco((prev) => {
          if (!prev) return null;
          return items.find((item) => item.id === prev.id) ?? null;
        });
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setApiOnline(false);
        setError(
          err instanceof Error
            ? err.message
            : "Errore sconosciuto nel caricamento dei bivacchi.",
        );
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }, 200);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [provincia, parsedQuotaMin, parsedQuotaMax, quotaRangeInvalid, reloadNonce]);

  const handleSelectBivacco = useCallback(async (bivacco: Bivacco) => {
    detailAbortRef.current?.abort();
    const controller = new AbortController();
    detailAbortRef.current = controller;

    setFormMode(null);
    setEditingBivacco(null);
    setPickLocationMode(false);
    setDraftCoords(null);
    setPickedCoords(null);

    // Mostra subito i dati disponibili e aggiorna via GET /bivacchi/{id}
    setSelectedBivacco(bivacco);
    setDetailLoading(true);
    setDetailError(null);

    try {
      const fresh = await fetchBivaccoById(bivacco.id, controller.signal);
      if (!controller.signal.aborted) {
        setSelectedBivacco(fresh);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      setDetailError(
        err instanceof Error ? err.message : "Errore caricamento dettaglio",
      );
    } finally {
      if (!controller.signal.aborted) {
        setDetailLoading(false);
      }
    }
  }, []);

  const handleCloseDetail = useCallback(() => {
    detailAbortRef.current?.abort();
    setSelectedBivacco(null);
    setDetailLoading(false);
    setDetailError(null);
  }, []);

  const handleOpenCreate = useCallback(() => {
    detailAbortRef.current?.abort();
    setSelectedBivacco(null);
    setDetailLoading(false);
    setDetailError(null);
    setEditingBivacco(null);
    setPickedCoords(null);
    setPickLocationMode(false);
    setFormMode("create");
  }, []);

  const handleOpenEdit = useCallback((bivacco: Bivacco) => {
    detailAbortRef.current?.abort();
    setDetailLoading(false);
    setDetailError(null);
    setEditingBivacco(bivacco);
    setPickedCoords(null);
    setPickLocationMode(false);
    setFormMode("edit");
  }, []);

  const handleCloseForm = useCallback(() => {
    setFormMode(null);
    setEditingBivacco(null);
    setPickLocationMode(false);
    setPickedCoords(null);
    setDraftCoords(null);
  }, []);

  const handleSaved = useCallback(
    (saved: Bivacco) => {
      setFormMode(null);
      setEditingBivacco(null);
      setPickLocationMode(false);
      setDraftCoords(null);
      setPickedCoords(null);
      if (provincia && saved.provincia !== provincia) {
        setProvincia("");
      }
      if (parsedQuotaMin !== undefined && saved.quota_m < parsedQuotaMin) {
        setQuotaMinInput("");
      }
      if (parsedQuotaMax !== undefined && saved.quota_m > parsedQuotaMax) {
        setQuotaMaxInput("");
      }
      setBivacchi((prev) => {
        const next = [...prev.filter((item) => item.id !== saved.id), saved];
        return next.sort((a, b) => a.nome.localeCompare(b.nome, "it"));
      });
      setSelectedBivacco(saved);
      setReloadNonce((n) => n + 1);
    },
    [provincia, parsedQuotaMin, parsedQuotaMax],
  );

  const handlePickLocation = useCallback((lat: number, lon: number) => {
    setPickedCoords({ lat, lon });
    setPickLocationMode(false);
  }, []);

  const handleResetFilters = useCallback(() => {
    setProvincia("");
    setQuotaMinInput("");
    setQuotaMaxInput("");
  }, []);

  const handleApplyQuotaPreset = useCallback((min: string, max: string) => {
    setQuotaMinInput(min);
    setQuotaMaxInput(max);
  }, []);

  return (
    <main className="relative h-dvh w-screen overflow-hidden bg-slate-200">
      <BivacchiMap
        bivacchi={bivacchi}
        selectedId={selectedBivacco?.id ?? null}
        onSelectBivacco={handleSelectBivacco}
        sidebarOpen={sidebarOpen}
        pickLocationMode={isFormOpen && pickLocationMode}
        draftCoords={isFormOpen ? draftCoords : null}
        onPickLocation={handlePickLocation}
      />

      <FilterSidebar
        isOpen={sidebarOpen}
        onToggleOpen={() => setSidebarOpen((open) => !open)}
        provincia={provincia}
        onProvinciaChange={setProvincia}
        quotaMin={quotaMinInput}
        quotaMax={quotaMaxInput}
        onQuotaMinChange={setQuotaMinInput}
        onQuotaMaxChange={setQuotaMaxInput}
        onApplyQuotaPreset={handleApplyQuotaPreset}
        onResetFilters={handleResetFilters}
        hasActiveFilters={hasActiveFilters}
        quotaRangeInvalid={quotaRangeInvalid}
        bivacchi={bivacchi}
        selectedId={selectedBivacco?.id ?? null}
        onSelectBivacco={handleSelectBivacco}
        loading={loading}
        slowLoading={slowLoading}
        error={error}
        apiOnline={apiOnline}
        onRetry={() => setReloadNonce((n) => n + 1)}
      />

      {!sidebarOpen && loading && slowLoading && !error && (
        <div className="pointer-events-none absolute top-4 left-1/2 z-[610] -translate-x-1/2">
          <div className="flex items-center gap-2 rounded-full border border-amber-200/90 bg-amber-50/95 px-4 py-2 text-xs font-medium text-amber-900 shadow-lg backdrop-blur-md">
            <RefreshCw className="h-3.5 w-3.5 animate-spin text-amber-700" />
            <span>Avvio del server in corso, potrebbe volerci fino a 1 minuto...</span>
          </div>
        </div>
      )}

      {/* Icona '+' cliccabile in alto a destra per inserire un nuovo bivacco */}
      <div className="pointer-events-none absolute top-4 right-4 z-[640]">
        <button
          type="button"
          onClick={isFormOpen ? handleCloseForm : handleOpenCreate}
          title={isFormOpen ? "Chiudi modulo" : "Aggiungi nuovo bivacco"}
          aria-label={isFormOpen ? "Chiudi modulo" : "Aggiungi nuovo bivacco"}
          aria-expanded={isFormOpen}
          className={`pointer-events-auto flex h-11 items-center gap-2 rounded-full border px-3.5 shadow-xl backdrop-blur-md transition ${
            isFormOpen
              ? "border-slate-700 bg-slate-800 text-white hover:bg-slate-900"
              : "border-emerald-800/30 bg-emerald-700 text-white hover:bg-emerald-800"
          }`}
        >
          <Plus
            className={`h-5 w-5 transition-transform duration-200 ${
              isFormOpen ? "rotate-45" : ""
            }`}
          />
          <span className="hidden text-xs font-semibold sm:inline">
            {isFormOpen ? "Chiudi" : "Nuovo bivacco"}
          </span>
        </button>
      </div>

      <BivaccoDetailCard
        bivacco={isFormOpen ? null : selectedBivacco}
        detailLoading={detailLoading}
        detailError={detailError}
        onEdit={handleOpenEdit}
        onClose={handleCloseDetail}
      />

      <BivaccoFormDrawer
        mode={formMode}
        initialBivacco={editingBivacco}
        onClose={handleCloseForm}
        onSaved={handleSaved}
        pickLocationMode={pickLocationMode}
        onTogglePickLocation={() => setPickLocationMode((prev) => !prev)}
        pickedCoords={pickedCoords}
        onCoordsPreviewChange={setDraftCoords}
      />
    </main>
  );
}
