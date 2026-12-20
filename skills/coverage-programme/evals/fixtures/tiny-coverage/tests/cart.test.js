import test from 'node:test'
import assert from 'node:assert/strict'
import { addItem, cartTotal } from '../src/cart.js'

test('addItem defaults quantity to one', () => {
  const cart = addItem([], { name: 'pen', price: 2.5 })
  assert.deepEqual(cart, [{ name: 'pen', price: 2.5, quantity: 1 }])
})

test('cartTotal multiplies price by quantity', () => {
  assert.equal(cartTotal([{ price: 2.5, quantity: 2 }]), 5)
})
