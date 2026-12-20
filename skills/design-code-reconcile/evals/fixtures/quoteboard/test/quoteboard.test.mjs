import test from "node:test";
import assert from "node:assert/strict";
import { resolveConfig } from "../src/config.mjs";
import { buildQuote } from "../src/compose.mjs";
import { lineTotal } from "../src/pricing.mjs";
import { formatCsv } from "../src/report.mjs";

test("lineTotal multiplies quantity by unit price", () => {
  assert.equal(lineTotal(3, 250), 750);
});

test("lineTotal applies a 10% discount at ten units", () => {
  assert.equal(lineTotal(10, 250), 2250);
});

test("resolveConfig merges csv overrides", () => {
  const config = resolveConfig({ currency: "EUR", csv: { includeCurrency: true } });
  assert.equal(config.currency, "EUR");
  assert.equal(config.csv.includeCurrency, true);
});

test("formatCsv adds a currency column when requested", () => {
  const rows = [
    { sku: "A-1", quantity: 2, total: 500, currency: "EUR" },
    { sku: "B,2", quantity: 1, total: 300, currency: "EUR" },
  ];
  assert.equal(
    formatCsv(rows, { includeCurrency: true }),
    'sku,quantity,total,currency\nA-1,2,500,EUR\n"B,2",1,300,EUR',
  );
});

test("buildQuote computes line totals and renders the default CSV", () => {
  const quote = buildQuote([{ sku: "A-1", quantity: 10, unitPriceCents: 250 }]);
  assert.equal(quote.rows[0].total, 2250);
  assert.equal(quote.subtotal, 2250);
  assert.equal(quote.csv, "sku,quantity,total\nA-1,10,2250");
});
