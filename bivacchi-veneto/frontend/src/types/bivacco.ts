export type StatoBivacco =
  | "aperto"
  | "chiuso"
  | "inagibile"
  | "in_manutenzione"
  | "sconosciuto";

export interface Bivacco {
  id: string;
  nome: string;
  gruppo_montuoso: string;
  comune: string;
  provincia: string;
  quota_m: number;
  posti_letto: number | null;
  lat: number;
  lon: number;
  acqua_vicina: boolean | null;
  stato: StatoBivacco;
  note_accesso: string | null;
  fonti_url: string[];
}

export interface BivacchiFilterParams {
  provincia?: string;
  quota_min?: number;
  quota_max?: number;
  posti_letto_min?: number;
}

export type RegioneTriveneto =
  | "Veneto"
  | "Friuli-Venezia Giulia"
  | "Trentino-Alto Adige";

export interface ProvinciaOption {
  code: string;
  label: string;
  fullName: string;
  region: RegioneTriveneto | null;
}

export const PROVINCE_TRIVENETO: readonly ProvinciaOption[] = [
  { code: "", label: "Tutte", fullName: "Tutte le province", region: null },
  // Veneto
  { code: "BL", label: "BL", fullName: "Belluno", region: "Veneto" },
  { code: "VI", label: "VI", fullName: "Vicenza", region: "Veneto" },
  { code: "TV", label: "TV", fullName: "Treviso", region: "Veneto" },
  { code: "VR", label: "VR", fullName: "Verona", region: "Veneto" },
  { code: "PD", label: "PD", fullName: "Padova", region: "Veneto" },
  { code: "VE", label: "VE", fullName: "Venezia", region: "Veneto" },
  { code: "RO", label: "RO", fullName: "Rovigo", region: "Veneto" },
  // Friuli-Venezia Giulia
  { code: "UD", label: "UD", fullName: "Udine", region: "Friuli-Venezia Giulia" },
  { code: "PN", label: "PN", fullName: "Pordenone", region: "Friuli-Venezia Giulia" },
  { code: "GO", label: "GO", fullName: "Gorizia", region: "Friuli-Venezia Giulia" },
  { code: "TS", label: "TS", fullName: "Trieste", region: "Friuli-Venezia Giulia" },
  // Trentino-Alto Adige
  { code: "TN", label: "TN", fullName: "Trento", region: "Trentino-Alto Adige" },
  { code: "BZ", label: "BZ", fullName: "Bolzano", region: "Trentino-Alto Adige" },
];

export const REGIONI_TRIVENETO: readonly RegioneTriveneto[] = [
  "Veneto",
  "Friuli-Venezia Giulia",
  "Trentino-Alto Adige",
];

export const STATO_BIVACCO_META: Record<
  StatoBivacco,
  { label: string; colorHex: string; badgeClass: string; dotClass: string }
> = {
  aperto: {
    label: "Aperto",
    colorHex: "#15803d",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200",
    dotClass: "bg-emerald-600",
  },
  chiuso: {
    label: "Chiuso",
    colorHex: "#b91c1c",
    badgeClass: "bg-red-50 text-red-800 border-red-200",
    dotClass: "bg-red-600",
  },
  inagibile: {
    label: "Inagibile",
    colorHex: "#dc2626",
    badgeClass: "bg-rose-50 text-rose-800 border-rose-200",
    dotClass: "bg-rose-600",
  },
  in_manutenzione: {
    label: "In manutenzione",
    colorHex: "#d97706",
    badgeClass: "bg-amber-50 text-amber-800 border-amber-200",
    dotClass: "bg-amber-500",
  },
  sconosciuto: {
    label: "Sconosciuto",
    colorHex: "#475569",
    badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
    dotClass: "bg-slate-500",
  },
};
