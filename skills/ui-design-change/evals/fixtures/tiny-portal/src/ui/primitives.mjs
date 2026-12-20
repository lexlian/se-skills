export function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function missingValue(value, fallback) {
  if (value === null || value === undefined || value === "") {
    return `<span class="app-missing">${escapeHtml(fallback)}</span>`;
  }
  return escapeHtml(value);
}

export function renderTable(columns, rows) {
  const headers = columns
    .map((column) => `<th scope="col">${escapeHtml(column.label)}</th>`)
    .join("");
  const body = rows
    .map((row) => {
      const cells = columns.map((column) => `<td>${column.render(row)}</td>`).join("");
      return `<tr>${cells}</tr>`;
    })
    .join("");
  return `<table class="app-table"><thead><tr>${headers}</tr></thead><tbody>${body}</tbody></table>`;
}
