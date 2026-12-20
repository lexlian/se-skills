import test from 'node:test'
import assert from 'node:assert/strict'
import { renderReceipt, summaryLine } from '../src/report.js'

test('renderReceipt includes item lines and total', () => {
  assert.equal(
    renderReceipt([{ name: 'pen', price: 2.5, quantity: 2 }]),
    'pen x2\nTotal: $5.00',
  )
})

test('summaryLine reports a single item', () => {
  assert.equal(summaryLine([{ name: 'pen' }]), '1 item')
})
