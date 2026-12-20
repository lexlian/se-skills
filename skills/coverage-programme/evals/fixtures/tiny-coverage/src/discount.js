// SPDX-License-Identifier: MIT
export function parsePrice(value) {
  const amount = Number(value)
  if (!Number.isFinite(amount)) {
    throw new TypeError('price must be finite')
  }
  if (amount < 0) {
    throw new RangeError('price must be non-negative')
  }
  return amount
}

export function applyDiscount(price, percent) {
  const amount = parsePrice(price)
  if (!Number.isFinite(percent) || percent < 0) {
    throw new RangeError('percent must be between 0 and 100')
  }
  if (percent > 100) {
    return 0
  }
  const off = amount * (percent / 100)
  return Math.round((amount - off) * 100) / 100
}

export function formatPrice(amount, currency = 'USD') {
  const value = parsePrice(amount)
  const symbols = { USD: '$', EUR: '€' }
  const symbol = symbols[currency]
  if (symbol === undefined) {
    throw new RangeError(`unsupported currency: ${currency}`)
  }
  return `${symbol}${value.toFixed(2)}`
}
