import { escapeHtml, missingValue, renderTable } from "./primitives.mjs";

export const STATUS_LABELS = {
  active: "Active",
  archived: "Archived",
};

export const COLUMNS = [
  { key: "name", label: "Name", render: (project) => escapeHtml(project.name) },
  {
    key: "status",
    label: "Status",
    render: (project) =>
      `<span class="app-badge">${escapeHtml(STATUS_LABELS[project.status] ?? project.status)}</span>`,
  },
  {
    key: "description",
    label: "Description",
    render: (project) => missingValue(project.description, "No description"),
  },
];

export function renderProjects(projects) {
  return renderTable(COLUMNS, projects);
}
