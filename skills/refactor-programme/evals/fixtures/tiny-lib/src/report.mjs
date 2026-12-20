function normalizeQueryKey(raw) {
  return String(raw).trim().toLowerCase().replace(/\s+/g, "-");
}

export function findRows(rows, rawKey) {
  if (rawKey == null || rawKey === "") return rows;
  const wanted = normalizeQueryKey(rawKey);
  return rows.filter((row) => row.key === wanted);
}

export function renderSavedReport(rows, savedFilter) {
  if (!savedFilter) return rows;
  return rows.filter((row) => row.key === savedFilter.key);
}
