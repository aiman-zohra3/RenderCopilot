"use client";

interface Props {
  categories: string[];
  counts: Record<string, number>;
  selected: Set<string>;
  onChange: (next: Set<string>) => void;
}

export default function CategoryPicker({ categories, counts, selected, onChange }: Props) {
  const allOn = selected.size === categories.length;

  function toggle(category: string, checked: boolean) {
    const next = new Set(selected);
    if (checked) next.add(category);
    else next.delete(category);
    onChange(next);
  }

  return (
    <div>
      <label className="cat">
        <b>
          <input
            type="checkbox"
            checked={allOn}
            onChange={(e) => onChange(e.target.checked ? new Set(categories) : new Set())}
          />{" "}
          All categories
        </b>
      </label>
      {categories.map((c) => (
        <label className="cat" key={c}>
          <input type="checkbox" checked={selected.has(c)} onChange={(e) => toggle(c, e.target.checked)} /> {c} ({counts[c]})
        </label>
      ))}
    </div>
  );
}