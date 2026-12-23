import type { EditableRow, TenderDetail, TenderSummary, UploadResult } from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

async function errorText(res: Response): Promise<string> {
  try {
    const body = await res.json();
    return typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
  } catch {
    return res.statusText;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(API_URL + path, init);
  } catch {
    throw new Error(`Cannot reach the backend at ${API_URL}. Is it running?`);
  }
  if (!res.ok) throw new Error(await errorText(res));
  return res.json() as Promise<T>;
}

export const listTenders = () => request<TenderSummary[]>("/api/tenders");

export const getTender = (id: string) => request<TenderDetail>(`/api/tenders/${encodeURIComponent(id)}`);

export const uploadTender = (form: FormData) =>
  request<UploadResult>("/api/tenders", { method: "POST", body: form });

export async function exportExcel(id: string, rows: EditableRow[]): Promise<Blob> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/tenders/${encodeURIComponent(id)}/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ rows }),
    });
  } catch {
    throw new Error(`Cannot reach the backend at ${API_URL}. Is it running?`);
  }
  if (!res.ok) throw new Error(await errorText(res));
  return res.blob();
}