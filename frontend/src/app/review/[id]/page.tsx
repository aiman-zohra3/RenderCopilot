"use client";

import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import CategoryPicker from "@/components/CategoryPicker";
import RowsTable, { money } from "@/components/RowsTable";
import { exportExcel, getTender } from "@/lib/api";
import type { EditableRow } from "@/lib/types";

export default function ReviewPage() {
  const { id } = useParams<{ id: string }>();
  const [name, setName] = useState("Loading...");
  const [rateNote, setRateNote] = useState("");
  const [rows, setRows] = useState<EditableRow[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [status, setStatus] = useState("");
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    getTender(id)
      .then((data) => {
        setName(data.name);
        setRateNote(data.rate_note);
        setRows(data.rows.map((r) => ({ ...r, keep: true, rateTyped: false })));
        setSelected(new Set(data.rows.map((r) => r.category)));
        setLoaded(true);
      })
      .catch((e: Error) => {
        setName("Could not load this tender");
        setStatus(e.message);
      });
  }, [id]);

  const categories = useMemo(() => [...new Set(rows.map((r) => r.category))], [rows]);
  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    rows.forEach((r) => (c[r.category] = (c[r.category] ?? 0) + 1));
    return c;
  }, [rows]);
  const total = rows
    .filter((r) => r.keep && selected.has(r.category) && r.qty != null && r.rate != null)
    .reduce((sum, r) => sum + (r.qty as number) * (r.rate as number), 0);

  function update(rowId: number, patch: Partial<EditableRow>) {
    setRows((current) => current.map((r) => (r.id === rowId ? { ...r, ...patch } : r)));
  }

  async function download() {
    setStatus("Making Excel...");
    try {
      const send = rows.map((r) => ({ ...r, keep: r.keep && selected.has(r.category) }));
      const blob = await exportExcel(id, send);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `${name}-boq.xlsx`;
      link.click();
      URL.revokeObjectURL(link.href);
      setStatus("Downloaded. Rates you typed were saved for next time.");
    } catch (e) {
      setStatus("Something went wrong: " + (e instanceof Error ? e.message : String(e)));
    }
  }

  return (
    <>
      <div className="box">
        <b>{name}</b> {loaded && <span>— {rows.length} rows found.</span>} <span className="note">{rateNote}</span>
        <p className="note">
          Fix anything that is wrong, type rates in the yellow boxes, tick the categories you want, then download.
        </p>
        <CategoryPicker categories={categories} counts={counts} selected={selected} onChange={setSelected} />
        <p style={{ margin: "12px 0 0" }}>
          <button onClick={download} disabled={!loaded}>Download Excel</button>
          <span className="note" style={{ marginLeft: 12 }}>{status}</span>
        </p>
      </div>
      <div className="box" style={{ padding: 0, overflow: "auto", maxHeight: "70vh" }}>
        <RowsTable rows={rows} categories={categories} selected={selected} onChange={update} />
      </div>
      <div className="total">Total of priced rows shown: {money(total)}</div>
      <p className="note">Untick &quot;Keep&quot; to leave a row out. Rates you type are saved and reused on later tenders.</p>
    </>
  );
}