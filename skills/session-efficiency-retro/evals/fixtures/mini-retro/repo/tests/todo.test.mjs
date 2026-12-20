import test from 'node:test'
import assert from 'node:assert/strict'
import { formatTodo, openTodos } from '../src/todo.mjs'

test('openTodos keeps unfinished items', () => {
  const items = [
    { title: 'write retro', done: false },
    { title: 'ship helper', done: true },
  ]
  assert.deepEqual(openTodos(items), [{ title: 'write retro', done: false }])
})
