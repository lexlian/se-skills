// SPDX-License-Identifier: MIT
import { cartTotal } from './cart.js'
import { formatPrice } from './discount.js'

export function renderReceipt(cart, { currency = 'USD', showTotal = true } = {}) {
  const lines = cart.map((item) => `${item.name} x${item.quantity}`)
  if (showTotal) {
    lines.push(`Total: ${formatPrice(cartTotal(cart), currency)}`)
  }
  return lines.join('\n')
}

export function summaryLine(cart) {
  if (cart.length === 0) {
    return 'Cart is empty'
  }
  return `${cart.length} item${cart.length === 1 ? '' : 's'}`
}
