import test from 'node:test'
import assert from 'node:assert/strict'
import { applyDiscount, formatPrice, parsePrice } from '../src/discount.js'

test('parsePrice accepts numeric strings', () => {
  assert.equal(parsePrice('12.5'), 12.5)
})

test('applyDiscount subtracts a percentage', () => {
  assert.equal(applyDiscount(100, 20), 80)
  assert.equal(applyDiscount(19.99, 10), 17.99)
})

test('formatPrice renders a price', () => {
  formatPrice(12.5)
})
