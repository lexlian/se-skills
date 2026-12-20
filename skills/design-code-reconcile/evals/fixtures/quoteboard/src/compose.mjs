import { resolveConfig } from "./config.mjs";
import { lineTotal } from "./pricing.mjs";
import { formatCsv } from "./report.mjs";

export function buildQuote(lines, overrides = {}) {
  const config = resolveConfig(overrides);
  const rows = lines.map((line) => ({
    sku: line.sku,
    quantity: line.quantity,
    total: lineTotal(line.quantity, line.unitPriceCents),
    currency: config.currency,
  }));

  return {
    rows,
    subtotal: rows.reduce((sum, row) => sum + row.total, 0),
    csv: formatCsv(rows),
  };
}

export function filterRows(rows, { sku } = {}) {
  if (!sku) return rows;
  return rows.filter((row) => row.sku === sku);
}
