import type { Metadata } from "next";
import "maplibre-gl/dist/maplibre-gl.css";

import "./globals.css";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {default: "GROUNDTRUTH — Punjab Infrastructure Audit & Procurement Mining", template: "%s — GROUNDTRUTH"},
  description:
    "An explainable public-works audit workspace for Punjab (eproc.punjab.gov.in) combining procurement, network, temporal, physical, and spatial evidence.",
  applicationName: "GROUNDTRUTH",
  authors: [{name: "GROUNDTRUTH"}],
  keywords: ["public procurement", "Punjab", "India", "eproc.punjab.gov.in", "infrastructure", "PostGIS", "satellite evidence", "audit prioritization"],
  alternates: {canonical: "/"},
  openGraph: {
    type: "website",
    url: "/",
    siteName: "GROUNDTRUTH",
    title: "GROUNDTRUTH — Punjab Infrastructure Procurement Intelligence",
    description: "Transparent, multi-view signals for prioritizing Punjab public infrastructure review.",
  },
  twitter: {card: "summary_large_image", title: "GROUNDTRUTH — Punjab Infrastructure Procurement Intelligence", description: "Transparent, multi-view signals for prioritizing Punjab public infrastructure review."},
};

export default function RootLayout({children}: Readonly<{children: React.ReactNode}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
