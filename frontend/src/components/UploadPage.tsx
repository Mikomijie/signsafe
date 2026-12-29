import { useEffect, useState, type DragEvent } from 'react';
import { checkFile, checkText, getToken, getUser, logout } from '../api';
import Reading from './Reading';
import './UploadPage.css';

const MAX_SIZE = 10 * 1024 * 1024; // same limit as the backend

// the header for logged-in pages
export function TopBar() {
  function leave() {
    logout();
    window.location.hash = '';
  }

  return (
    <header className="up-top">
      <a href="#" className="up-logo">SignSafe</a>
      <nav>
        <span className="up-name">{getUser()?.name}</span>
        <a href="#documents">My documents</a>
        <button type="button" onClick={leave}>Log out</button>
      </nav>
    </header>
  );
}

export default function UploadPage() {
  const [pasting, setPasting] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState('');
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  // only logged-in people may be here
  useEffect(() => {
    if (!getToken()) window.location.replace('#login');
  }, []);

  const ready = pasting ? text.trim().length >= 50 : file !== null;

  function pick(chosen: File | undefined) {
    if (!chosen) return;
    setError('');
    setFile(null);
    if (!chosen.name.toLowerCase().endsWith('.pdf')) return setError('Please choose a PDF file.');
    if (chosen.size > MAX_SIZE) return setError('That file is over 10 MB.');
    setFile(chosen);
  }

  function drop(e: DragEvent) {
    e.preventDefault();
    setOver(false);
    if (!busy) pick(e.dataTransfer.files[0]);
  }

  async function next() {
    setError('');
    setBusy(true);
    try {
      const result = pasting ? await checkText(text) : await checkFile(file!);
      sessionStorage.setItem('signsafe_autocall', result.analysis_id); // start talking straight away
      window.location.hash = `#result/${result.analysis_id}`;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.');
      setBusy(false);
    }
  }

  return (
    <div className="up">
      <TopBar />

      <main className="up-main">
        <h1>What are you about to sign?</h1>
        <p className="up-sub">A lease, a job offer, a loan, a deed. Add it here.</p>

        {busy ? (
          <Reading name={pasting ? 'Your pasted text' : file!.name} />
        ) : pasting ? (
          <textarea
            className="up-text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste the words of your document here"
            aria-label="Document text"
            maxLength={200000}
            disabled={busy}
          />
        ) : (
          <label
            className={`up-drop${over ? ' is-over' : ''}${busy ? ' is-busy' : ''}`}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }}
            onDragLeave={() => setOver(false)}
            onDrop={drop}
          >
            <input type="file" accept=".pdf,application/pdf" disabled={busy} onChange={(e) => pick(e.target.files?.[0])} />
            <svg className="up-art" viewBox="0 0 120 104" aria-hidden="true">
              <rect x="14" y="2" width="92" height="100" rx="8" fill="#FAF8F5" stroke="#855F24" strokeWidth="1.5" />
              <rect className="up-flag" x="21" y="42" width="78" height="20" rx="4" />
              <g fill="#c9bfae">
                <rect x="26" y="24" width="46" height="5" rx="2.5" />
                <rect x="26" y="50" width="46" height="5" rx="2.5" />
                <rect x="26" y="76" width="46" height="5" rx="2.5" />
              </g>
              <path className="up-mark up-m1" d="M81 26l5 5 9-11" />
              <path className="up-mark up-m2" d="M83 47l11 11M94 47l-11 11" />
              <path className="up-mark up-m3" d="M81 78l5 5 9-11" />
            </svg>
            <strong>{file ? file.name : 'Drop your PDF here'}</strong>
            <small>{file ? 'Ready. Press Next to check it.' : 'PDF only, up to 10 MB'}</small>
            <span className="up-choose">{file ? 'Change file' : 'Choose a file'}</span>
          </label>
        )}

        {error && <p className="up-error" role="alert">{error}</p>}

        {ready && !busy && (
          <button type="button" className="btn btn-navy up-next" onClick={next} disabled={busy}>
            {busy ? 'Reading your document…' : 'Next'}
          </button>
        )}

        <button
          type="button"
          className="up-switch"
          disabled={busy}
          onClick={() => { setPasting(!pasting); setError(''); }}
        >
          {pasting ? 'Upload a PDF instead' : 'No file? Paste the text instead'}
        </button>

        <p className="up-note">
          We delete your file after reading it and keep only the results.
          <br />
          SignSafe explains documents. It is not a lawyer.
        </p>
      </main>
    </div>
  );
}