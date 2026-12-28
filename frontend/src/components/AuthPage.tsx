import { useState, type FormEvent } from 'react';
import { login, signup } from '../api';
import './AuthPage.css';

export default function AuthPage({ mode }: { mode: 'login' | 'signup' }) {
  const isSignup = mode === 'signup';
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [error, setError] = useState('');
  const [welcome, setWelcome] = useState('');
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const user = isSignup
        ? await signup(name, email, password)
        : await login(email, password);
      setWelcome(user.name);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth">
      <aside className="auth-side">
        <a href="#" className="auth-logo">SignSafe</a>

        <div className="auth-story">
          <svg className="auth-art" viewBox="0 0 220 230" aria-hidden="true">
            <rect x="44" y="22" width="140" height="184" rx="10" fill="none" stroke="#C79C5A" strokeWidth="2" transform="rotate(6 114 114)" />
            <rect x="34" y="16" width="140" height="184" rx="10" fill="#FAF8F5" />
            <rect x="52" y="38" width="70" height="8" rx="4" fill="#102542" />
            <g fill="#C9BFAE">
              <rect x="52" y="64" width="104" height="5" rx="2.5" />
              <rect x="52" y="80" width="92" height="5" rx="2.5" />
              <rect x="52" y="140" width="104" height="5" rx="2.5" />
              <rect x="52" y="156" width="70" height="5" rx="2.5" />
            </g>
            <rect className="art-mark" x="48" y="98" width="112" height="26" rx="4" fill="#F1DDB8" />
            <g fill="#855F24">
              <rect x="52" y="104" width="100" height="5" rx="2.5" />
              <rect x="52" y="115" width="76" height="5" rx="2.5" />
            </g>
            <circle cx="170" cy="190" r="30" fill="#C79C5A" />
            <path className="art-tick" d="M156 191l10 10 19-21" fill="none" stroke="#102542" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
          </svg>

          <h2>Read it all before you sign.</h2>
          <p className="auth-tag">Risky clauses, explained out loud in plain words.</p>
        </div>
      </aside>

      <section className="auth-form">
        {welcome ? (
          <div className="auth-card">
            <h1>You’re in, {welcome}.</h1>
            <p className="auth-sub">The upload screen is coming next.</p>
            <a href="#">Back to home</a>
          </div>
        ) : (
          <form className="auth-card" onSubmit={handleSubmit}>
            <h1>{isSignup ? 'Create your account' : 'Welcome back'}</h1>
            <p className="auth-sub">
              {isSignup
                ? 'Check your first document in a few minutes.'
                : 'Log in to see your documents.'}
            </p>

            {isSignup && (
              <label>
                Full name
                <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Ada Okafor" autoComplete="name" required minLength={2} />
              </label>
            )}
            <label>
              Email
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" required />
            </label>

            <label htmlFor="password">Password</label>
            <div className="auth-password">
              <input
                id="password"
                type={show ? 'text' : 'password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={isSignup ? 'At least 8 characters' : 'Your password'}
                autoComplete={isSignup ? 'new-password' : 'current-password'}
                required
                minLength={isSignup ? 8 : 1}
              />
              <button type="button" onClick={() => setShow(!show)} aria-label={show ? 'Hide password' : 'Show password'}>
                {show ? 'Hide' : 'Show'}
              </button>
            </div>

            {error && <p className="auth-error" role="alert">{error}</p>}

            <button className="btn btn-navy" disabled={busy}>
              {busy ? 'Please wait…' : isSignup ? 'Sign up' : 'Log in'}
            </button>

            <p className="auth-switch">
              {isSignup ? 'Already have an account? ' : 'New here? '}
              <a href={isSignup ? '#login' : '#signup'}>{isSignup ? 'Log in' : 'Sign up'}</a>
            </p>
          </form>
        )}
      </section>
    </main>
  );
}