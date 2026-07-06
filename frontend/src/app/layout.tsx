import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "YouTube RAG WebScraper",
  description:
    "Scrape YouTube transcripts and chat with them using Retrieval-Augmented Generation.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
