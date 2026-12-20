/** Formats integer minor units as a major-unit currency string (D-001). */
export function formatMoney(minorUnits: number, currencyCode: string): string {
  const sign = minorUnits < 0 ? '-' : ''
  const absolute = Math.abs(minorUnits)
  const whole = Math.floor(absolute / 100)
  const cents = String(absolute % 100).padStart(2, '0')
  return `${sign}${currencyCode} ${whole}.${cents}`
}
