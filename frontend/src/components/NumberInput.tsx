"use client";

import { useEffect, useState } from "react";

function parse(text: string): number | null {
  if (text.trim() === "") return null;
  const n = Number(text);
  return Number.isNaN(n) ? null : n;
}

interface Props {
  value: number | null;
  onChange: (value: number | null) => void;
  className?: string;
}

/** A number box that lets you type "6." on the way to "6.5" without the value being rewritten. */
export default function NumberInput({ value, onChange, className }: Props) {
  const [text, setText] = useState(value == null ? "" : String(value));

  useEffect(() => {
    if (parse(text) !== value) setText(value == null ? "" : String(value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  return (
    <input
      className={`c ${className ?? ""}`}
      value={text}
      inputMode="decimal"
      onChange={(e) => {
        setText(e.target.value);
        onChange(parse(e.target.value));
      }}
    />
  );
}