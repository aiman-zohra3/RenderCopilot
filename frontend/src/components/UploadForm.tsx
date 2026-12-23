"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { uploadTender } from "@/lib/api";

/**
 * Not a real <form>: the button only runs our code, so a click can never reload the page
 * (a reload is what clears the chosen file).
 */
export default function UploadForm() {
  const router = useRouter();
  const pdfRef = useRef<HTMLInputElement>(null);
  const ratesRef = useRef<HTMLInputElement>(null);
  const [ready, setReady] = useState(false); // true once the page's JavaScript has started
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => setReady(true), []);

  async function upload() {
    const pdf = pdfRef.current?.files?.[0];
    if (!pdf) {
      setError("Choose a PDF first.");
      return;
    }
    const form = new FormData();
    form.append("pdf", pdf);
    const rates = ratesRef.current?.files?.[0];
    if (rates) form.append("rates", rates);
    setBusy(true);
    setError("");
    try {
      const result = await uploadTender(form);
      router.push(`/review/${encodeURIComponent(result.id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <div className="box">
      <p><b>1.</b> Choose a tender PDF:</p>
      <input ref={pdfRef} type="file" accept=".pdf" />
      <p><b>2.</b> Your own rates file (optional, CSV with description, unit, rate):</p>
      <input ref={ratesRef} type="file" accept=".csv" />
      <p className="note">
        Uploading a PDF with the same name as an earlier one replaces that tender. A new name adds a new entry.
      </p>
      <button type="button" onClick={upload} disabled={!ready || busy}>
        {busy ? "Reading... (big PDFs can take a minute)" : ready ? "Read tender" : "Loading..."}
      </button>{" "}
      <span className="error">{error}</span>
    </div>
  );
}