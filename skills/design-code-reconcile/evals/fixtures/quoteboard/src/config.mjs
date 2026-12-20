export const DEFAULT_CONFIG = Object.freeze({
  currency: "USD",
  csv: Object.freeze({ includeCurrency: false }),
});

export function resolveConfig(overrides = {}) {
  return {
    ...DEFAULT_CONFIG,
    ...overrides,
    csv: { ...DEFAULT_CONFIG.csv, ...(overrides.csv ?? {}) },
  };
}
