/** Canonical invoice status list. */
export const INVOICE_STATUSES = ['open', 'paid', 'void', 'archived'] as const

export type InvoiceStatus = (typeof INVOICE_STATUSES)[number]

export function isInvoiceStatus(value: string): value is InvoiceStatus {
  return (INVOICE_STATUSES as readonly string[]).includes(value)
}
