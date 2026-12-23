export type Confidence = "high" | "check" | "none";

export interface TenderSummary {
  id: string;
  name: string;
  summary: string;
}

/** One row as the backend sends it. */
export interface Row {
  id: number;
  page: number;
  category: string;
  section: string;
  ref: string;
  description: string;
  type: string;
  qty: number | null;
  unit: string;
  rate: number | null;
  suggestion: number | null;
  matched: string;
  conf: Confidence;
}

/** A row on the review screen, with the user's choices added. */
export interface EditableRow extends Row {
  keep: boolean;
  rateTyped: boolean;
}

export interface TenderDetail {
  id: string;
  name: string;
  rate_note: string;
  rows: Row[];
}

export interface UploadResult {
  id: string;
  name: string;
  replaced: boolean;
}