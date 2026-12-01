import type { Metadata } from "next";
import { Toaster } from "sonner";
import "./globals.css";

export const metadata: Metadata = {
  title: "Bagheera's Camp — Jawai | ERP & Management Console",
  description: "Complete Hospitality ERP for Bagheera's Camp, Jawai: Reservations, Kitchen Inventory, Departmental Ledger & WhatsApp.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-slate-100/70 text-slate-800 antialiased">
        {children}
        <Toaster position="top-right" richColors />
      </body>
    </html>
  );
}
