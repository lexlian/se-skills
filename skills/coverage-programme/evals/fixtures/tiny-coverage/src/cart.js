// SPDX-License-Identifier: MIT
import { parsePrice } from './discount.js'

export function addItem(cart, item) {
  const price = parsePrice(item.price)
  const quantity = Number.isInteger(item.quantity) ? item.quantity : 1
  if (quantity < 1) {
    throw new RangeError('quantity must be at least 1')
  }
  return [...cart, { ...item, price, quantity }]
}

export function cartTotal(cart) {
  let total = 0
  for (const item of cart) {
    total += item.price * item.quantity
  }
  return Math.round(total * 100) / 100
}

export function removeOutOfStock(cart) {
  return cart.filter((item) => {
    if (item.inStock === false) {
      return false
    }
    return true
  })
}
