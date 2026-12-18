import type { Metadata, Viewport } from "next";
import "@fontsource-variable/inter";
import "@fontsource/hind-siliguri/400.css";
import "@fontsource/hind-siliguri/600.css";
import "@fontsource/hind-siliguri/700.css";
import "./globals.css";
import { AppProvider } from "@/lib/app";

export const metadata: Metadata = { title: "KothaKhata", description: "Voice-to-ledger for yarn traders", icons: "/icon.svg" };
export const viewport: Viewport = { themeColor: "#0f766e", width: "device-width", initialScale: 1 };

export default function Root({ children }: { children: React.ReactNode }) {
  return <html lang="bn"><body><AppProvider>{children}</AppProvider></body></html>;
}
