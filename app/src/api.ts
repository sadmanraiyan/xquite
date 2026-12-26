import Constants from 'expo-constants';
import { File as DeviceFile } from 'expo-file-system';
import type { DocumentPickerAsset } from 'expo-document-picker';

import { isWeb } from '@/theme';

function findServer(): string {
  if (process.env.EXPO_PUBLIC_API_URL) return process.env.EXPO_PUBLIC_API_URL;
  if (!__DEV__) return ''; // the built web app is served by the API itself
  // While developing, the API runs on the same computer as Expo.
  const host = isWeb ? 'localhost' : Constants.expoConfig?.hostUri?.split(':')[0];
  return `http://${host ?? 'localhost'}:8000`;
}

const SERVER = findServer();

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

function readProblem(body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .slice(0, 5)
      .map((item) => (typeof item === 'string' ? item : String(item?.msg ?? '').replace(/^Value error, /, '')))
      .join('\n');
  }
  return 'Something went wrong on the server. Try again.';
}

export async function request<T>(
  path: string,
  token: string | null,
  options: { method?: string; json?: unknown; form?: URLSearchParams | FormData } = {},
): Promise<T> {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  let body: string | FormData | undefined;
  if (options.json !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(options.json);
  } else if (options.form instanceof URLSearchParams) {
    headers['Content-Type'] = 'application/x-www-form-urlencoded';
    body = options.form.toString();
  } else {
    body = options.form;
  }

  let response: Response;
  try {
    response = await fetch(`${SERVER}/api${path}`, { method: options.method ?? 'GET', headers, body });
  } catch {
    throw new ApiError("Can't reach the server. Check your connection and try again.", 0);
  }
  if (response.status === 204) return undefined as T;
  const reply = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(readProblem(reply), response.status);
  return reply as T;
}

export function uploadForm(asset: DocumentPickerAsset, csvFormat: string): FormData {
  const form = new FormData();
  // Browsers hand us the file itself. Phones hand us where it is saved.
  const file = asset.file ?? (new DeviceFile(asset.uri) as unknown as Blob);
  form.append('file', file, asset.name);
  form.append('csv_format', csvFormat);
  return form;
}
