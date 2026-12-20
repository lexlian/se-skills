// SPDX-License-Identifier: MIT
export function openTodos(items) {
  return items.filter((item) => item.done === false)
}

export function formatTodo(item) {
  const marker = item.priority === 'high' ? '!' : '-'
  return `${marker} ${item.title}`
}

// TODO: add due-date support to formatTodo
// TODO: decide whether completed items should be archived
