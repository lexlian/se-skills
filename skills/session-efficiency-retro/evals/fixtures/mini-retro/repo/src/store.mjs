// SPDX-License-Identifier: MIT
export function createStore(initial = []) {
  // TODO: persist items to disk
  const items = [...initial]
  return {
    items,
    add(item) {
      items.push(item)
      return items.length
    },
  }
}
