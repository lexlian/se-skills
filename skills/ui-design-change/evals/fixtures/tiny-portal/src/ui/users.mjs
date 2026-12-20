import { escapeHtml, renderTable } from "./primitives.mjs";

export const COLUMNS = [
  { key: "name", label: "Name", render: (user) => escapeHtml(user.name) },
  { key: "email", label: "Email", render: (user) => escapeHtml(user.email) },
  { key: "role", label: "Role", render: (user) => escapeHtml(user.role) },
];

export function renderUsers(users) {
  return renderTable(COLUMNS, users);
}
