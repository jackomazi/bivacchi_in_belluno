import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Bivacchi Veneto — Mappa Alpina",
  description:
    "Mappa interattiva OpenTopoMap dei bivacchi alpini del Veneto con filtri per provincia e quota.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="it">
      <body className="antialiased selection:bg-emerald-700 selection:text-white">
        {children}
      </body>
    </html>
  );
}
