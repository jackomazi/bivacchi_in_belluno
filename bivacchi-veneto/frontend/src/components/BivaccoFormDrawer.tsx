"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  Check,
  Crosshair,
  Loader2,
  Pencil,
  Plus,
  X,
} from "lucide-react";
import { createBivacco, updateBivacco } from "@/lib/api";
import {
  PROVINCE_TRIVENETO,
  REGIONI_TRIVENETO,
  STATO_BIVACCO_META,
  type Bivacco,
  type StatoBivacco,
} from "@/types/bivacco";

export type BivaccoFormMode = "create" | "edit";

interface BivaccoFormDrawerProps {
  mode: BivaccoFormMode | null;
  initialBivacco?: Bivacco | null;
  onClose: () => void;
  onSaved: (saved: Bivacco) => void;
  pickLocationMode: boolean;
  onTogglePickLocation: () => void;
  pickedCoords: { lat: number; lon: number } | null;
  onCoordsPreviewChange: (coords: { lat: number; lon: number } | null) => void;
}

const SLUG_REGEX = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const PROVINCE_BY_REGION = REGIONI_TRIVENETO.map((region) => ({
  region,
  options: PROVINCE_TRIVENETO.filter((item) => item.region === region),
}));

function slugifyNome(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 100);
}

function formatAcquaValue(value: boolean | null): "unknown" | "true" | "false" {
  if (value === true) return "true";
  if (value === false) return "false";
  return "unknown";
}

export default function BivaccoFormDrawer({
  mode,
  initialBivacco = null,
  onClose,
  onSaved,
  pickLocationMode,
  onTogglePickLocation,
  pickedCoords,
  onCoordsPreviewChange,
}: BivaccoFormDrawerProps) {
  const isOpen = mode !== null;
  const isEdit = mode === "edit" && initialBivacco !== null;

  const [nome, setNome] = useState("");
  const [id, setId] = useState("");
  const [idManuallyEdited, setIdManuallyEdited] = useState(false);
  const [gruppoMontuoso, setGruppoMontuoso] = useState("");
  const [comune, setComune] = useState("");
  const [provincia, setProvincia] = useState("BL");
  const [quotaM, setQuotaM] = useState("");
  const [postiLetto, setPostiLetto] = useState("");
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [acquaVicina, setAcquaVicina] = useState<"unknown" | "true" | "false">(
    "unknown",
  );
  const [stato, setStato] = useState<StatoBivacco>("aperto");
  const [noteAccesso, setNoteAccesso] = useState("");
  const [fontiInput, setFontiInput] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  // Inizializza o ripristina i campi all'apertura / cambio bivacco
  useEffect(() => {
    if (!isOpen) {
      return;
    }

    setSubmitError(null);

    if (isEdit && initialBivacco) {
      setNome(initialBivacco.nome);
      setId(initialBivacco.id);
      setIdManuallyEdited(true);
      setGruppoMontuoso(initialBivacco.gruppo_montuoso);
      setComune(initialBivacco.comune);
      setProvincia(initialBivacco.provincia);
      setQuotaM(String(initialBivacco.quota_m));
      setPostiLetto(
        initialBivacco.posti_letto !== null
          ? String(initialBivacco.posti_letto)
          : "",
      );
      setLat(String(initialBivacco.lat));
      setLon(String(initialBivacco.lon));
      setAcquaVicina(formatAcquaValue(initialBivacco.acqua_vicina));
      setStato(initialBivacco.stato);
      setNoteAccesso(initialBivacco.note_accesso ?? "");
      setFontiInput(initialBivacco.fonti_url.join("\n"));
    } else {
      setNome("");
      setId("");
      setIdManuallyEdited(false);
      setGruppoMontuoso("");
      setComune("");
      setProvincia("BL");
      setQuotaM("");
      setPostiLetto("");
      setLat("");
      setLon("");
      setAcquaVicina("unknown");
      setStato("aperto");
      setNoteAccesso("");
      setFontiInput("");
    }
  }, [isOpen, isEdit, initialBivacco]);

  // Sincronizza coordinate scelte cliccando sulla mappa
  useEffect(() => {
    if (pickedCoords) {
      setLat(String(pickedCoords.lat));
      setLon(String(pickedCoords.lon));
    }
  }, [pickedCoords]);

  // Aggiorna anteprima pin sulla mappa quando lat/lon sono validi
  useEffect(() => {
    if (!isOpen) {
      onCoordsPreviewChange(null);
      return;
    }
    const parsedLat = Number(lat);
    const parsedLon = Number(lon);
    if (
      lat.trim() !== "" &&
      lon.trim() !== "" &&
      Number.isFinite(parsedLat) &&
      Number.isFinite(parsedLon) &&
      parsedLat >= -90 &&
      parsedLat <= 90 &&
      parsedLon >= -180 &&
      parsedLon <= 180
    ) {
      onCoordsPreviewChange({ lat: parsedLat, lon: parsedLon });
    } else {
      onCoordsPreviewChange(null);
    }
  }, [isOpen, lat, lon, onCoordsPreviewChange]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) {
    return null;
  }

  const handleNomeChange = (value: string) => {
    setNome(value);
    if (!isEdit && !idManuallyEdited) {
      setId(slugifyNome(value));
    }
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitError(null);

    const trimmedNome = nome.trim();
    const trimmedId = (isEdit && initialBivacco ? initialBivacco.id : id)
      .trim()
      .toLowerCase();
    const trimmedGruppo = gruppoMontuoso.trim();
    const trimmedComune = comune.trim();

    if (!trimmedNome || !trimmedGruppo || !trimmedComune) {
      setSubmitError("Compila tutti i campi obbligatori.");
      return;
    }
    if (!SLUG_REGEX.test(trimmedId)) {
      setSubmitError(
        "L'ID slug deve contenere solo lettere minuscole, numeri e trattini (es. bivacco-nuovo).",
      );
      return;
    }

    const parsedQuota = Number(quotaM);
    if (
      quotaM.trim() === "" ||
      !Number.isInteger(parsedQuota) ||
      parsedQuota < 0 ||
      parsedQuota > 4000
    ) {
      setSubmitError("La quota deve essere un numero intero tra 0 e 4000 m.");
      return;
    }

    let parsedPosti: number | null = null;
    if (postiLetto.trim() !== "") {
      const n = Number(postiLetto);
      if (!Number.isInteger(n) || n < 0 || n > 100) {
        setSubmitError("I posti letto devono essere un intero tra 0 e 100.");
        return;
      }
      parsedPosti = n;
    }

    const parsedLat = Number(lat);
    const parsedLon = Number(lon);
    if (
      lat.trim() === "" ||
      lon.trim() === "" ||
      !Number.isFinite(parsedLat) ||
      !Number.isFinite(parsedLon) ||
      parsedLat < -90 ||
      parsedLat > 90 ||
      parsedLon < -180 ||
      parsedLon > 180
    ) {
      setSubmitError(
        "Inserisci coordinate valide (latitudine -90..90, longitudine -180..180).",
      );
      return;
    }

    const fontiUrl = fontiInput
      .split(/[\n,]+/)
      .map((u) => u.trim())
      .filter(Boolean);

    for (const rawUrl of fontiUrl) {
      try {
        const parsed = new URL(rawUrl);
        if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
          throw new Error("Protocollo non valido");
        }
      } catch {
        setSubmitError(
          `URL fonte non valido: "${rawUrl}". Deve iniziare con http:// o https://`,
        );
        return;
      }
    }

    const payload: Bivacco = {
      id: trimmedId,
      nome: trimmedNome,
      gruppo_montuoso: trimmedGruppo,
      comune: trimmedComune,
      provincia,
      quota_m: parsedQuota,
      posti_letto: parsedPosti,
      lat: parsedLat,
      lon: parsedLon,
      acqua_vicina:
        acquaVicina === "unknown" ? null : acquaVicina === "true",
      stato,
      note_accesso: noteAccesso.trim() ? noteAccesso.trim() : null,
      fonti_url: fontiUrl,
    };

    setSubmitting(true);
    try {
      const saved =
        isEdit && initialBivacco
          ? await updateBivacco(initialBivacco.id, payload)
          : await createBivacco(payload);
      onCoordsPreviewChange(null);
      onSaved(saved);
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Errore durante il salvataggio del bivacco.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section
      aria-label={isEdit ? "Modifica bivacco" : "Inserisci nuovo bivacco"}
      className="pointer-events-auto absolute top-3 right-3 bottom-3 left-3 z-[660] flex flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white/98 shadow-2xl backdrop-blur-md sm:top-[4.5rem] sm:right-4 sm:bottom-4 sm:left-auto sm:w-[420px]"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3 border-b border-slate-200/80 bg-gradient-to-r from-emerald-900 to-teal-900 px-4 py-3.5 text-white">
        <div>
          <div className="flex items-center gap-2">
            {isEdit ? (
              <Pencil className="h-4 w-4 text-emerald-300" />
            ) : (
              <Plus className="h-4 w-4 text-emerald-300" />
            )}
            <h2 className="text-base font-bold">
              {isEdit ? "Modifica Bivacco" : "Nuovo Bivacco"}
            </h2>
          </div>
          <p className="mt-0.5 text-xs text-emerald-100/85">
            {isEdit && initialBivacco
              ? `Aggiorna i dati (PUT /bivacchi/${initialBivacco.id})`
              : "Inserisci i dati nel database (POST /bivacchi)"}
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Chiudi modulo bivacco"
          className="rounded-lg p-1.5 text-emerald-100/80 transition hover:bg-white/10 hover:text-white"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Form */}
      <form
        onSubmit={handleSubmit}
        className="alpine-scroll flex flex-1 flex-col overflow-y-auto p-4"
      >
        <div className="space-y-3.5">
          {submitError && (
            <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <p className="leading-relaxed">{submitError}</p>
            </div>
          )}

          <div>
            <label
              htmlFor="bivacco-nome"
              className="mb-1 block text-xs font-semibold text-slate-700"
            >
              Nome bivacco *
            </label>
            <input
              id="bivacco-nome"
              type="text"
              required
              maxLength={200}
              placeholder="es. Bivacco Valdo"
              value={nome}
              onChange={(e) => handleNomeChange(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
            />
          </div>

          <div>
            <div className="mb-1 flex items-center justify-between">
              <label
                htmlFor="bivacco-id"
                className="block text-xs font-semibold text-slate-700"
              >
                ID univoco (slug) *
              </label>
              {isEdit && (
                <span className="text-[11px] font-medium text-slate-400">
                  Non modificabile
                </span>
              )}
            </div>
            <input
              id="bivacco-id"
              type="text"
              required
              readOnly={isEdit}
              maxLength={100}
              placeholder="es. bivacco-valdo"
              value={id}
              onChange={(e) => {
                if (isEdit) return;
                setIdManuallyEdited(true);
                setId(e.target.value.toLowerCase());
              }}
              className={`w-full rounded-lg border border-slate-200 px-3 py-1.5 font-mono text-xs outline-none transition ${
                isEdit
                  ? "cursor-not-allowed bg-slate-100 text-slate-500"
                  : "bg-slate-50 text-slate-800 focus:border-emerald-600 focus:bg-white focus:ring-2 focus:ring-emerald-600/20"
              }`}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label
                htmlFor="bivacco-gruppo"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Gruppo montuoso *
              </label>
              <input
                id="bivacco-gruppo"
                type="text"
                required
                maxLength={150}
                placeholder="es. Dolomiti Bellunesi"
                value={gruppoMontuoso}
                onChange={(e) => setGruppoMontuoso(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
              />
            </div>

            <div>
              <label
                htmlFor="bivacco-comune"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Comune *
              </label>
              <input
                id="bivacco-comune"
                type="text"
                required
                maxLength={120}
                placeholder="es. Auronzo di Cadore"
                value={comune}
                onChange={(e) => setComune(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2.5">
            <div>
              <label
                htmlFor="bivacco-provincia"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Provincia *
              </label>
              <select
                id="bivacco-provincia"
                value={provincia}
                onChange={(e) => setProvincia(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs font-semibold text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
              >
                {PROVINCE_BY_REGION.map((group) => (
                  <optgroup key={group.region} label={group.region}>
                    {group.options.map((p) => (
                      <option key={p.code} value={p.code}>
                        {p.code} · {p.fullName}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="bivacco-quota"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Quota (m) *
              </label>
              <input
                id="bivacco-quota"
                type="number"
                required
                min={0}
                max={4000}
                placeholder="2350"
                value={quotaM}
                onChange={(e) => setQuotaM(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 font-mono text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
              />
            </div>

            <div>
              <label
                htmlFor="bivacco-posti"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Posti letto
              </label>
              <input
                id="bivacco-posti"
                type="number"
                min={0}
                max={100}
                placeholder="9"
                value={postiLetto}
                onChange={(e) => setPostiLetto(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 font-mono text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
              />
            </div>
          </div>

          {/* Coordinate + Pick da mappa */}
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3">
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-slate-700">
                Coordinate WGS84 *
              </span>
              <button
                type="button"
                onClick={onTogglePickLocation}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition ${
                  pickLocationMode
                    ? "border-teal-700 bg-teal-700 text-white shadow-sm"
                    : "border-slate-200 bg-white text-slate-700 hover:border-teal-500 hover:text-teal-800"
                }`}
              >
                <Crosshair className="h-3.5 w-3.5" />
                {pickLocationMode ? "Clicca sulla mappa..." : "Scegli da mappa"}
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label
                  htmlFor="bivacco-lat"
                  className="mb-1 block text-[11px] font-medium text-slate-500"
                >
                  Latitudine
                </label>
                <input
                  id="bivacco-lat"
                  type="number"
                  required
                  step="any"
                  min={-90}
                  max={90}
                  placeholder="46.48210"
                  value={lat}
                  onChange={(e) => setLat(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
                />
              </div>

              <div>
                <label
                  htmlFor="bivacco-lon"
                  className="mb-1 block text-[11px] font-medium text-slate-500"
                >
                  Longitudine
                </label>
                <input
                  id="bivacco-lon"
                  type="number"
                  required
                  step="any"
                  min={-180}
                  max={180}
                  placeholder="12.14560"
                  value={lon}
                  onChange={(e) => setLon(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
                />
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label
                htmlFor="bivacco-stato"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Stato
              </label>
              <select
                id="bivacco-stato"
                value={stato}
                onChange={(e) => setStato(e.target.value as StatoBivacco)}
                className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
              >
                {(Object.keys(STATO_BIVACCO_META) as StatoBivacco[]).map(
                  (key) => (
                    <option key={key} value={key}>
                      {STATO_BIVACCO_META[key].label}
                    </option>
                  ),
                )}
              </select>
            </div>

            <div>
              <label
                htmlFor="bivacco-acqua"
                className="mb-1 block text-xs font-semibold text-slate-700"
              >
                Acqua vicina
              </label>
              <select
                id="bivacco-acqua"
                value={acquaVicina}
                onChange={(e) =>
                  setAcquaVicina(
                    e.target.value as "unknown" | "true" | "false",
                  )
                }
                className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
              >
                <option value="unknown">Non nota</option>
                <option value="true">Sì</option>
                <option value="false">No</option>
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="bivacco-note"
              className="mb-1 block text-xs font-semibold text-slate-700"
            >
              Note di accesso / sentieri
            </label>
            <textarea
              id="bivacco-note"
              rows={2}
              placeholder="es. Sentiero CAI 260 da Val d'Oten (difficoltà EE)..."
              value={noteAccesso}
              onChange={(e) => setNoteAccesso(e.target.value)}
              className="w-full resize-none rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
            />
          </div>

          <div>
            <label
              htmlFor="bivacco-fonti"
              className="mb-1 block text-xs font-semibold text-slate-700"
            >
              Fonti URL (una per riga o separate da virgola)
            </label>
            <textarea
              id="bivacco-fonti"
              rows={2}
              placeholder="https://www.cai.it/"
              value={fontiInput}
              onChange={(e) => setFontiInput(e.target.value)}
              className="w-full resize-none rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20"
            />
          </div>
        </div>

        <div className="mt-4 flex items-center justify-end gap-2 border-t border-slate-200/80 pt-3">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
          >
            Annulla
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-700 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-800 disabled:opacity-60"
          >
            {submitting ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Salvataggio...
              </>
            ) : (
              <>
                <Check className="h-3.5 w-3.5" />
                {isEdit ? "Salva modifiche" : "Salva bivacco"}
              </>
            )}
          </button>
        </div>
      </form>
    </section>
  );
}
