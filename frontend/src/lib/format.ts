const naiveDateTime = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/;

function parseDateValue(value: string): Date {
  const trimmed = value.trim();
  // Backends may serialize UTC timestamps without a zone suffix; treat those as UTC.
  return new Date(naiveDateTime.test(trimmed) ? `${trimmed.replace(" ", "T")}Z` : trimmed);
}

export function formatDateTime(value?: string | null): string {
  if (!value) return "—";
  const date = parseDateValue(value);
  if (Number.isNaN(date.getTime())) return "—";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}
