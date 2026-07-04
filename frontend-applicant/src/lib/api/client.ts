/** Base fetch wrapper — attaches the bearer token when present,
 *  raises on non-2xx with the server's error detail. Kept small and
 *  self-contained per portal (no shared library) so a compromised
 *  applicant bundle can never leak staff API helpers. */

const AUTH_TOKEN_KEY = 'eparole_applicant_token';

export function getToken(): string | null {
  return localStorage.getItem(AUTH_TOKEN_KEY);
}

export function setToken(token: string | null) {
  if (token === null) localStorage.removeItem(AUTH_TOKEN_KEY);
  else localStorage.setItem(AUTH_TOKEN_KEY, token);
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers);
  headers.set('Content-Type', 'application/json');
  if (token) headers.set('Authorization', `Bearer ${token}`);

  const res = await fetch(path, { ...options, headers });
  if (res.status === 401) {
    setToken(null);
    if (window.location.pathname !== '/login') window.location.href = '/login';
    throw new Error('Session expired — please log in again.');
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && typeof body.detail === 'string') detail = body.detail;
    } catch { /* ignore */ }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}
