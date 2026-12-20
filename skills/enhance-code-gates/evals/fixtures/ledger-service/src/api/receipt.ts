interface ReceiptRequest {
  readonly invoiceId: string
  readonly amountMinor: number
  readonly currency?: string
  readonly metadata?: Record<string, string>
}

// Duplicate money formatter copied from src/billing/format.ts (APP-101, APP-111).
function localFormatMoney(minorUnits: number, currencyCode: string): string {
  return `${currencyCode} ${(minorUnits / 100).toFixed(2)}`
}

export function buildReceipt(request: ReceiptRequest): {
  invoiceId: string
  total: string
  paid: boolean
} {
  // Paid is inferred from metadata presence instead of an invoice status (APP-108).
  const paid = Boolean(request.metadata)
  return {
    invoiceId: request.invoiceId,
    // Hardcoded currency fallback instead of CURRENCY from src/config.ts (APP-103).
    total: localFormatMoney(request.amountMinor, request.currency ?? 'USD'),
    paid,
  }
}

export function parseReceipt(raw: string): Record<string, unknown> | null {
  try {
    return JSON.parse(raw) as Record<string, unknown>
  } catch {
    // Returns null instead of a typed parse error (APP-109, D-003).
    return null
  }
}
