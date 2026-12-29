import { useEffect, useState } from 'react';
import { getDocuments, getToken, type SavedDocument } from '../api';
import { TopBar } from './UploadPage';
import './DocumentsPage.css';

const LEVEL: Record<string, string> = { high: 'High risk', medium: 'Check carefully', low: 'Low risk' };

// the server stores times in UTC but leaves off the Z
function when(time: string) {
  const utc = /[Z+]/.test(time) ? time : `${time}Z`;
  return new Date(utc).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<SavedDocument[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!getToken()) return window.location.replace('#login');
    getDocuments()
      .then(setDocuments)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div className="up">
      <TopBar />

      <main className="docs">
        <h1>My documents</h1>
        <p className="docs-sub">Open one again without uploading it.</p>

        {error && <p className="up-error" role="alert">{error}</p>}
        {!error && !documents && <p className="docs-sub">Loading…</p>}
        {documents?.length === 0 && <p className="docs-sub">Nothing here yet.</p>}

        <ul>
          {documents?.map((d) => (
            <li key={d.analysis_id}>
              <a href={`#result/${d.analysis_id}`}>
                <strong>{d.title}</strong>
                <small>{when(d.created_at)}</small>
                <span className={`docs-risk is-${d.risk_summary.overall}`}>
                  {LEVEL[d.risk_summary.overall]}
                </span>
              </a>
            </li>
          ))}
        </ul>

        <a href="#upload" className="btn btn-navy docs-new">Check a new document</a>
      </main>
    </div>
  );
}