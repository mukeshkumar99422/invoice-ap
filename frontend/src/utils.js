export const fmt = (n) =>
  n === null || n === undefined || n === ""
    ? "—"
    : Number(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const val = (v) => (v === null || v === undefined || v === "" ? "—" : v);

export const LEVEL_STYLES = {
  1: "bg-green-100 text-green-800",
  2: "bg-amber-100 text-amber-800",
  3: "bg-red-100 text-red-800",
};
export const LEVEL_LABELS = { 1: "Matched", 2: "Minor differences", 3: "Significant differences" };
