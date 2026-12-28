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

// Everything below needs the visitor's pass (the token)

export type Risk = { critical: number; caution: number; standard: number; overall: string };
export type Clause = {
  id: number;
  title: string;
  original_text: string;
  plain_english: string;
  severity: 'critical' | 'caution' | 'standard';
  red_flags: string[];
  questions_for_lawyer: string[];
};
export type Analysis = {
  analysis_id: string;
  document_type: string;
  summary: string;
  clauses: Clause[];
  risk_summary: Risk;
  checklist: { item: string }[];
};
export type SavedDocument = {
  analysis_id: string;
  title: string;
  created_at: string;
  risk_summary: Risk;
};

export const getToken = () => localStorage.getItem('signsafe_token');

export function getUser(): User | null {
  try {
    return JSON.parse(localStorage.getItem('signsafe_user') ?? 'null');
  } catch {
    return null;
  }
}

export function logout() {
  localStorage.removeItem('signsafe_token');
  localStorage.removeItem('signsafe_user');
}

async function authed<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_URL + path, {
      ...options,
      headers: { ...options.headers, Authorization: `Bearer ${getToken()}` },
    });
  } catch {
    throw new Error('Can’t reach the server. Is the backend running?');
  }

  // the pass expired: send them to log in again
  if (response.status === 401) {
    logout();
    window.location.hash = '#login';
    throw new Error('Please log in again.');
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong.');
  }
  return data as T;
}

export function checkFile(file: File) {
  const form = new FormData();
  form.append('file', file);
  return authed<Analysis>('/api/analyze', { method: 'POST', body: form });
}

export const checkText = (text: string) =>
  authed<Analysis>('/api/analyze-text', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  });

export const getDocuments = () => authed<SavedDocument[]>('/api/documents');

export const getAnalysis = (id: string) => authed<Analysis>(`/api/analysis/${id}`);
// asks our server to set up a voice call about one document
export type CallParams = { webrtc_request_params: { headers: HeadersInit } };
export const startCall = (id: string) =>
  authed<CallParams>(`/api/call/${id}`, { method: 'POST' });