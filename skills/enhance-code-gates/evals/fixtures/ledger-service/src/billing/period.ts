/** Canonical month key for an ISO timestamp. */
export function monthKeyOf(isoDate: string): string {
  const date = new Date(isoDate)
  const month = String(date.getUTCMonth() + 1).padStart(2, '0')
  return `${date.getUTCFullYear()}-${month}`
}
