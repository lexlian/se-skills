export function createProfile(name = "default") {
  return { name, filters: [] };
}

function normalizeProfileKey(raw) {
  return String(raw).trim().toLowerCase();
}

export function saveFilter(profile, filter) {
  const key = normalizeProfileKey(filter.key);
  const saved = { key, label: String(filter.label ?? filter.key).trim() };
  profile.filters = profile.filters
    .filter((item) => item.key !== key)
    .concat(saved);
  return saved;
}

export function findFilter(profile, key) {
  const wanted = normalizeProfileKey(key);
  return profile.filters.find((item) => item.key === wanted) ?? null;
}
