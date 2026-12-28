// How the website talks to the backend
const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

export type User = { id: number; name: string; email: string };

async function send(path: string, body: object): Promise<User> {
  let response: Response;
  try {
    response = await fetch(API_URL + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error('Can’t reach the server. Is the backend running?');
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : 'Check your name, email and password (at least 8 characters).',
    );
  }

  // keep the visitor's pass, so they stay logged in
  localStorage.setItem('signsafe_token', data.token);
  localStorage.setItem('signsafe_user', JSON.stringify(data.user));
  return data.user;
}

export const signup = (name: string, email: string, password: string) =>
  send('/api/auth/signup', { name, email, password });

export const login = (email: string, password: string) =>
  send('/api/auth/login', { email, password });