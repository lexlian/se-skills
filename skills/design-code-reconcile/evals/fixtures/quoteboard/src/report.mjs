function csvField(value, delimiter) {
  const text = String(value);
  const needsQuotes = text.includes('"') || text.includes(delimiter) || text.includes("\n");
  return needsQuotes ? `"${text.replaceAll('"', '""')}"` : text;
}

export function formatCsv(rows, options = {}) {
  const { includeCurrency = false, delimiter = "," } = options;
  const header = includeCurrency
    ? ["sku", "quantity", "total", "currency"]
    : ["sku", "quantity", "total"];
  const lines = [header.join(delimiter)];

  for (const row of rows) {
    const fields = [row.sku, row.quantity, row.total];
    if (includeCurrency) fields.push(row.currency);
    lines.push(fields.map((value) => csvField(value, delimiter)).join(delimiter));
  }

  return lines.join("\n");
}
