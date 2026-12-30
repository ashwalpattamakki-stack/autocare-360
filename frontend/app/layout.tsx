import "@fontsource-variable/overpass";
import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "AutoCare 360",
  description: "Services, documents and costs for every car you own.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
