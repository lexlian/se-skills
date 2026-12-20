export function normalizeTag(tag) {
  return String(tag ?? "");
}

export function parseTags(input) {
  return String(input ?? "")
    .split(",")
    .map((part) => normalizeTag(part.trim()))
    .filter((tag) => tag.length > 0);
}

export function formatNote(note, options = {}) {
  const title = String(note?.title ?? "").trim();
  const body = String(note?.body ?? "").trim();
  const tags = parseTags(note?.tags ?? "");
  const tagSuffix = tags.length > 0 ? ` [${tags.join(", ")}]` : "";
  return `${title}\n${body}${tagSuffix}`;
}
