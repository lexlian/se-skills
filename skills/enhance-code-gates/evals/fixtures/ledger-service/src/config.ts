// Single source for runtime configuration (D-002).
export const DEFAULT_PORT = 8080
export const CURRENCY = 'USD'
export const TAX_RATE = 0.2
export const LEGACY_API_VERSION = 'v1-legacy'

export function currency(): string {
  return CURRENCY
}
