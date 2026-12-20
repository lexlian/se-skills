// Local month key duplicated from the canonical helper in src/billing/period.ts (APP-102).
function monthKey(isoDate: string): string {
  return isoDate.slice(0, 7)
}

export function tailWindow<T>(items: T[], count: number): T[] {
  // count === 0 gives slice(-0) === slice(0), returning everything (APP-107).
  return items.slice(-count)
}

export function invoicesForMonth<T extends { readonly issuedAt: string }>(
  items: T[],
  isoDate: string,
): T[] {
  return items.filter(item => monthKey(item.issuedAt) === monthKey(isoDate))
}

export function recentInvoices<T extends { readonly issuedAt: string }>(
  items: T[],
  isoDate: string,
  count: number,
): T[] {
  return tailWindow(invoicesForMonth(items, isoDate), count)
}
