"use client";

import { useEffect, useRef, useState } from "react";
import type * as LeafletNS from "leaflet";
import { Crosshair, Layers, LocateFixed } from "lucide-react";
import { STATO_BIVACCO_META, type Bivacco } from "@/types/bivacco";

interface DraftCoordinates {
  lat: number;
  lon: number;
}

interface BivacchiMapProps {
  bivacchi: Bivacco[];
  selectedId: string | null;
  onSelectBivacco: (bivacco: Bivacco) => void;
  sidebarOpen: boolean;
  pickLocationMode?: boolean;
  draftCoords?: DraftCoordinates | null;
  onPickLocation?: (lat: number, lon: number) => void;
}

type BaseLayerKind = "opentopomap" | "osm";

const VENETO_DEFAULT_CENTER: [number, number] = [46.32, 12.0];
const VENETO_DEFAULT_ZOOM = 9;

function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function buildMarkerHtml(bivacco: Bivacco, isSelected: boolean): string {
  const statoMeta =
    STATO_BIVACCO_META[bivacco.stato] ?? STATO_BIVACCO_META.sconosciuto;
  const ringStyle = isSelected
    ? "box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.35), 0 8px 20px rgba(15, 23, 42, 0.38); transform: scale(1.1);"
    : "box-shadow: 0 4px 12px rgba(15, 23, 42, 0.28);";
  const borderColor = isSelected ? "#0f172a" : "#ffffff";

  return `
    <div style="display:flex;flex-direction:column;align-items:center;cursor:pointer;${isSelected ? "z-index:1000;" : ""}">
      <div style="
        display:flex;
        align-items:center;
        gap:4px;
        padding:4px 8px;
        border-radius:9999px;
        background:${statoMeta.colorHex};
        color:#ffffff;
        border:2px solid ${borderColor};
        font-size:11px;
        font-weight:700;
        letter-spacing:-0.01em;
        white-space:nowrap;
        transition:transform 140ms ease;
        ${ringStyle}
      ">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M3 20h18" />
          <path d="M4 20 12 5l8 15" />
          <path d="M9.5 20v-5.5a2.5 2.5 0 0 1 5 0V20" />
        </svg>
        <span>${bivacco.quota_m} m</span>
      </div>
      <div style="
        width:0;
        height:0;
        border-left:5px solid transparent;
        border-right:5px solid transparent;
        border-top:6px solid ${borderColor};
        margin-top:-1px;
      "></div>
    </div>
  `;
}

function buildDraftMarkerHtml(): string {
  return `
    <div style="display:flex;flex-direction:column;align-items:center;">
      <div style="
        display:flex;
        align-items:center;
        gap:4px;
        padding:4px 9px;
        border-radius:9999px;
        background:#0f766e;
        color:#ffffff;
        border:2px dashed #ffffff;
        font-size:11px;
        font-weight:700;
        white-space:nowrap;
        box-shadow: 0 0 0 4px rgba(15, 118, 110, 0.3), 0 6px 16px rgba(15, 23, 42, 0.35);
      ">
        <span>Posizione scelta</span>
      </div>
      <div style="
        width:0;
        height:0;
        border-left:5px solid transparent;
        border-right:5px solid transparent;
        border-top:6px solid #ffffff;
        margin-top:-1px;
      "></div>
    </div>
  `;
}

export default function BivacchiMap({
  bivacchi,
  selectedId,
  onSelectBivacco,
  sidebarOpen,
  pickLocationMode = false,
  draftCoords = null,
  onPickLocation,
}: BivacchiMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const leafletRef = useRef<typeof LeafletNS | null>(null);
  const mapRef = useRef<LeafletNS.Map | null>(null);
  const markersLayerRef = useRef<LeafletNS.LayerGroup | null>(null);
  const draftMarkerRef = useRef<LeafletNS.Marker | null>(null);
  const tileLayerRef = useRef<LeafletNS.TileLayer | null>(null);
  const hasInitialFitRef = useRef(false);
  const onSelectRef = useRef(onSelectBivacco);
  const onPickRef = useRef(onPickLocation);
  const pickModeRef = useRef(pickLocationMode);

  const [baseLayer, setBaseLayer] = useState<BaseLayerKind>("opentopomap");
  const [mapReady, setMapReady] = useState(false);

  useEffect(() => {
    onSelectRef.current = onSelectBivacco;
  }, [onSelectBivacco]);

  useEffect(() => {
    onPickRef.current = onPickLocation;
  }, [onPickLocation]);

  useEffect(() => {
    pickModeRef.current = pickLocationMode;
  }, [pickLocationMode]);

  // Inizializzazione mappa Leaflet solo client-side
  useEffect(() => {
    let cancelled = false;

    async function initMap() {
      if (!containerRef.current || mapRef.current) {
        return;
      }

      const L = await import("leaflet");
      if (cancelled || !containerRef.current) {
        return;
      }

      leafletRef.current = L;

      const map = L.map(containerRef.current, {
        center: VENETO_DEFAULT_CENTER,
        zoom: VENETO_DEFAULT_ZOOM,
        zoomControl: false,
        minZoom: 7,
        maxZoom: 17,
      });

      L.control.zoom({ position: "bottomright" }).addTo(map);
      L.control.scale({ imperial: false, position: "bottomright" }).addTo(map);

      map.on("click", (event: LeafletNS.LeafletMouseEvent) => {
        if (pickModeRef.current && onPickRef.current) {
          onPickRef.current(
            Number(event.latlng.lat.toFixed(5)),
            Number(event.latlng.lng.toFixed(5)),
          );
        }
      });

      const markersLayer = L.layerGroup().addTo(map);
      mapRef.current = map;
      markersLayerRef.current = markersLayer;
      setMapReady(true);
    }

    initMap();

    return () => {
      cancelled = true;
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
        markersLayerRef.current = null;
        draftMarkerRef.current = null;
        tileLayerRef.current = null;
        leafletRef.current = null;
      }
    };
  }, []);

  // Cursore mirino durante la selezione coordinate sulla mappa
  useEffect(() => {
    if (!containerRef.current) {
      return;
    }
    containerRef.current.style.cursor = pickLocationMode ? "crosshair" : "";
  }, [pickLocationMode]);

  // Marker temporaneo per le coordinate del nuovo bivacco
  useEffect(() => {
    if (!mapReady || !mapRef.current || !leafletRef.current) {
      return;
    }
    const L = leafletRef.current;
    const map = mapRef.current;

    if (draftMarkerRef.current) {
      map.removeLayer(draftMarkerRef.current);
      draftMarkerRef.current = null;
    }

    if (
      draftCoords &&
      Number.isFinite(draftCoords.lat) &&
      Number.isFinite(draftCoords.lon)
    ) {
      const icon = L.divIcon({
        className: "bivacco-div-icon",
        html: buildDraftMarkerHtml(),
        iconSize: [110, 34],
        iconAnchor: [55, 32],
      });
      draftMarkerRef.current = L.marker([draftCoords.lat, draftCoords.lon], {
        icon,
        zIndexOffset: 1200,
      }).addTo(map);
    }
  }, [draftCoords, mapReady]);

  // Gestione cambio layer OpenTopoMap / OpenStreetMap
  useEffect(() => {
    if (!mapReady || !mapRef.current || !leafletRef.current) {
      return;
    }
    const L = leafletRef.current;
    const map = mapRef.current;

    if (tileLayerRef.current) {
      map.removeLayer(tileLayerRef.current);
      tileLayerRef.current = null;
    }

    const layer =
      baseLayer === "opentopomap"
        ? L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", {
            subdomains: ["a", "b", "c"],
            maxZoom: 17,
            attribution:
              'Map data: &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, <a href="https://viewfinderpanoramas.org">SRTM</a> | Map style: &copy; <a href="https://opentopomap.org">OpenTopoMap</a> (<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC-BY-SA</a>)',
          })
        : L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            subdomains: ["a", "b", "c"],
            maxZoom: 19,
            attribution:
              '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
          });

    layer.addTo(map);
    tileLayerRef.current = layer;
  }, [baseLayer, mapReady]);

  // Aggiornamento marker per ogni bivacco
  useEffect(() => {
    if (!mapReady || !leafletRef.current || !markersLayerRef.current || !mapRef.current) {
      return;
    }

    const L = leafletRef.current;
    const markersLayer = markersLayerRef.current;
    const map = mapRef.current;

    markersLayer.clearLayers();

    for (const bivacco of bivacchi) {
      const isSelected = bivacco.id === selectedId;
      const icon = L.divIcon({
        className: "bivacco-div-icon",
        html: buildMarkerHtml(bivacco, isSelected),
        iconSize: [84, 34],
        iconAnchor: [42, 32],
      });

      const marker = L.marker([bivacco.lat, bivacco.lon], {
        icon,
        zIndexOffset: isSelected ? 1000 : 0,
      });

      marker.bindTooltip(
        `<strong>${escapeHtml(bivacco.nome)}</strong><br/>${escapeHtml(bivacco.gruppo_montuoso)} · ${bivacco.quota_m} m`,
        {
          direction: "top",
          offset: [0, -28],
          className: "bivacco-tooltip",
        },
      );

      marker.on("click", () => {
        if (!pickModeRef.current) {
          onSelectRef.current(bivacco);
        }
      });

      marker.addTo(markersLayer);
    }

    // Inquadratura iniziale sui bivacchi caricati
    if (!hasInitialFitRef.current && bivacchi.length > 0) {
      hasInitialFitRef.current = true;
      const bounds = L.latLngBounds(bivacchi.map((b) => [b.lat, b.lon]));
      map.fitBounds(bounds, {
        paddingTopLeft: [sidebarOpen ? 390 : 48, 48],
        paddingBottomRight: [48, 48],
        maxZoom: 12,
      });
    }
  }, [bivacchi, selectedId, mapReady, sidebarOpen]);

  // Centra la mappa sul bivacco selezionato
  useEffect(() => {
    if (!mapReady || !mapRef.current || !selectedId) {
      return;
    }
    const target = bivacchi.find((b) => b.id === selectedId);
    if (!target) {
      return;
    }
    const map = mapRef.current;
    const nextZoom = Math.max(map.getZoom(), 12);
    map.flyTo([target.lat, target.lon], nextZoom, {
      duration: 0.55,
    });
  }, [selectedId, bivacchi, mapReady]);

  const handleFitAll = () => {
    if (!mapRef.current || !leafletRef.current || bivacchi.length === 0) {
      return;
    }
    const bounds = leafletRef.current.latLngBounds(
      bivacchi.map((b) => [b.lat, b.lon]),
    );
    mapRef.current.fitBounds(bounds, {
      paddingTopLeft: [sidebarOpen ? 390 : 48, 48],
      paddingBottomRight: [48, 48],
      maxZoom: 12,
    });
  };

  return (
    <div className="relative h-full w-full">
      <div
        ref={containerRef}
        className="h-full w-full"
        aria-label="Mappa OpenTopoMap dei bivacchi del Veneto"
      />

      {pickLocationMode && (
        <div className="pointer-events-none absolute top-4 left-1/2 z-[620] -translate-x-1/2">
          <div className="flex items-center gap-2 rounded-full border border-teal-700/30 bg-teal-900/95 px-4 py-2 text-xs font-semibold text-white shadow-xl backdrop-blur-md">
            <Crosshair className="h-3.5 w-3.5 text-teal-300" />
            <span>Clicca sulla mappa per impostare latitudine e longitudine</span>
          </div>
        </div>
      )}

      {/* Controlli mappa flottanti in basso al centro/destra */}
      <div className="pointer-events-none absolute bottom-5 left-1/2 z-[500] flex -translate-x-1/2 items-center gap-2">
        <div className="pointer-events-auto flex items-center gap-1 rounded-full border border-slate-200/90 bg-white/95 p-1 shadow-lg backdrop-blur-md">
          <span className="flex items-center gap-1.5 pl-2.5 pr-1 text-xs font-medium text-slate-500">
            <Layers className="h-3.5 w-3.5 text-emerald-700" />
            Mappa
          </span>
          <button
            type="button"
            onClick={() => setBaseLayer("opentopomap")}
            className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
              baseLayer === "opentopomap"
                ? "bg-emerald-700 text-white shadow-sm"
                : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            OpenTopoMap
          </button>
          <button
            type="button"
            onClick={() => setBaseLayer("osm")}
            className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
              baseLayer === "osm"
                ? "bg-emerald-700 text-white shadow-sm"
                : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            OSM
          </button>
        </div>

        {bivacchi.length > 0 && (
          <button
            type="button"
            onClick={handleFitAll}
            title="Inquadra tutti i bivacchi filtrati"
            className="pointer-events-auto flex items-center gap-1.5 rounded-full border border-slate-200/90 bg-white/95 px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-lg backdrop-blur-md transition hover:bg-white hover:text-emerald-800"
          >
            <LocateFixed className="h-3.5 w-3.5 text-emerald-700" />
            <span className="hidden sm:inline">Inquadra ({bivacchi.length})</span>
          </button>
        )}
      </div>
    </div>
  );
}
