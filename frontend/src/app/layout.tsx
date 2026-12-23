import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Tender Copilot",
  description: "Turn tender PDFs into reviewable bills of quantities.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header>
          <Link href="/">Tender Copilot</Link>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}