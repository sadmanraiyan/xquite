import * as SecureStore from 'expo-secure-store';

// The iPhone keychain or Android keystore.
const saved = (key: string) => ({
  get: () => SecureStore.getItemAsync(key),
  set: (value: string) => SecureStore.setItemAsync(key, value),
  clear: () => SecureStore.deleteItemAsync(key),
});

export const storage = saved('xquite_token');
export const preferences = saved('xquite_display');
