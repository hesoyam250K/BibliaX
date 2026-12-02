export function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-US").format(value);
}

export function formatDecimal(value: number, digits = 2): string {
  return value.toFixed(digits);
}

export function formatPercent(value: number, digits = 2): string {
  return `${value.toFixed(digits)}%`;
}

export function formatRatioAsPercent(ratio: number, digits = 2): string {
  return `${(ratio * 100).toFixed(digits)}%`;
}

export function formatShortDate(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) {
    return iso;
  }
  return dt.toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function cleanFootnotePreview(rawUsfmFootnote: string): string {
  return rawUsfmFootnote
    .replace(/\\fe?\*?/g, "")
    .replace(/\\\+?fr\s+[^\\]+/g, "")
    .replace(/\\\+?[a-zA-Z0-9]+\*?/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}
