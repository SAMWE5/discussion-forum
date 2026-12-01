import { supabase } from './supabase';

const API = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

// Every data request goes to Django, with the Supabase access token attached.
export async function api(path, { method = 'GET', body } = {}) {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;

  let res;
  try {
    res = await fetch(`${API}/api${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Is Django running?');
  }

  if (res.status === 204) return null;

  let json = null;
  try {
    json = await res.json();
  } catch {}

  if (!res.ok) {
    throw new ApiError(res.status, json?.detail || `Request failed (${res.status})`);
  }
  return json;
}