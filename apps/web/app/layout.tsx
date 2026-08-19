import type { Metadata } from "next";
import "maplibre-gl/dist/maplibre-gl.css";

import "./globals.css";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {default: "GROUNDTRUTH — Evidence Intelligence", template: "%s — GROUNDTRUTH"},
  description:
    "An explainable public-works investigation workspace combining procurement, network, temporal, physical, and spatial evidence.",
  applicationName: "GROUNDTRUTH",
  authors: [{name: "GROUNDTRUTH"}],
  keywords: ["public procurement", "Paraguay", "infrastructure", "PostGIS", "satellite evidence", "audit prioritization"],
  alternates: {canonical: "/"},
  openGraph: {
    type: "website",
    url: "/",
    siteName: "GROUNDTRUTH",
    title: "GROUNDTRUTH — Evidence Intelligence",
    description: "Transparent, multi-view signals for prioritizing public infrastructure review.",
  },
  twitter: {card: "summary_large_image", title: "GROUNDTRUTH — Evidence Intelligence", description: "Transparent, multi-view signals for prioritizing public infrastructure review."},
};

export default function RootLayout({children}: Readonly<{children: React.ReactNode}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
