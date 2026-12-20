export const DEFAULT_CONFIG = Object.freeze({
  storageDir: "notes",
  maxTags: 20,
});

export function resolveConfig(overrides = {}) {
  return { ...DEFAULT_CONFIG, ...overrides };
}
