"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { listTenders } from "@/lib/api";
import type { TenderSummary } from "@/lib/types";

export default function TenderList() {
  const [tenders, setTenders] = useState<TenderSummary[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    listTenders().then(setTenders).catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <p className="error">{error}</p>;
  if (tenders.length === 0) return null;
  return (
    <div className="box">
      <b>Your tenders</b>
      <ul className="tenders">
        {tenders.map((t) => (
          <li key={t.id}>
            <Link href={`/review/${encodeURIComponent(t.id)}`}>{t.name}</Link>{" "}
            <span className="note">{t.summary}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}