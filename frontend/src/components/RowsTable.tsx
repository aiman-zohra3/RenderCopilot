"use client";

import NumberInput from "./NumberInput";
import type { EditableRow } from "@/lib/types";

export const money = (n: number) =>
  n.toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

interface Props {
  rows: EditableRow[];
  categories: string[];
  selected: Set<string>;
  onChange: (id: number, patch: Partial<EditableRow>) => void;
}

export default function RowsTable({ rows, categories, selected, onChange }: Props) {
  return (
    <table>
      <thead>
        <tr>
          <th>Keep</th><th>Pg</th><th>Ref</th><th>Description</th><th>Qty</th><th>Unit</th>
          <th>Rate</th><th>Amount</th><th>Match</th>
        </tr>
      </thead>
      <tbody>
        {categories.filter((c) => selected.has(c)).map((category) => {
          let section: string | null = null;
          return (
            <CategoryRows key={category} category={category}>
              {rows.filter((r) => r.category === category).map((r) => {
                const showSection = r.section !== "" && r.section !== section;
                if (showSection) section = r.section;
                const amount = r.qty != null && r.rate != null ? money(r.qty * r.rate) : "";
                return (
                  <RowFragment key={r.id} showSection={showSection ? r.section : null}>
                    <tr className={r.keep ? "" : "gone"}>
                      <td><input type="checkbox" checked={r.keep} onChange={(e) => onChange(r.id, { keep: e.target.checked })} /></td>
                      <td>{r.page}</td>
                      <td>{r.ref}</td>
                      <td><input className="c" value={r.description} onChange={(e) => onChange(r.id, { description: e.target.value })} /></td>
                      <td><NumberInput className="num" value={r.qty} onChange={(qty) => onChange(r.id, { qty })} /></td>
                      <td><input className="c" value={r.unit} onChange={(e) => onChange(r.id, { unit: e.target.value })} /></td>
                      <td><NumberInput className="rate" value={r.rate} onChange={(rate) => onChange(r.id, { rate, rateTyped: true })} /></td>
                      <td style={{ textAlign: "right" }}>{amount}</td>
                      <td>
                        {r.suggestion != null && r.rate == null && (
                          <button className="light" title="Use this rate"
                            onClick={() => onChange(r.id, { rate: r.suggestion, rateTyped: true, conf: "high" })}>
                            use {r.suggestion}
                          </button>
                        )}{" "}
                        {r.conf !== "none" && <span className={`tag ${r.conf}`} title={r.matched}>{r.conf}</span>}
                      </td>
                    </tr>
                  </RowFragment>
                );
              })}
            </CategoryRows>
          );
        })}
      </tbody>
    </table>
  );
}

function CategoryRows({ category, children }: { category: string; children: React.ReactNode }) {
  return (
    <>
      <tr className="catrow"><td colSpan={9}>{category}</td></tr>
      {children}
    </>
  );
}

function RowFragment({ showSection, children }: { showSection: string | null; children: React.ReactNode }) {
  return (
    <>
      {showSection && <tr className="secrow"><td colSpan={9}>{showSection}</td></tr>}
      {children}
    </>
  );
}