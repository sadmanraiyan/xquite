const saved = (key: string, place: () => Storage) => ({
  get: async () => place().getItem(key),
  set: async (value: string) => place().setItem(key, value),
  clear: async () => place().removeItem(key),
});

// Browsers have no keychain. The token runs out after an hour, and closing the
// tab clears it. Display settings aren't secret, so they stay.
export const storage = saved('xquite_token', () => sessionStorage);
export const preferences = saved('xquite_display', () => localStorage);
