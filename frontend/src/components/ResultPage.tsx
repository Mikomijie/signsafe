import { useEffect, useState } from 'react';
import { getAnalysis, getToken, type Analysis } from '../api';
import { TopBar } from './UploadPage';
import VoicePanel from './VoicePanel';
import './ResultPage.css';

const LEVELS = {
  critical: { label: 'Risky', order: 0 },
  caution: { label: 'To check', order: 1 },
  standard: { label: 'Fine', order: 2 },
};

// "tenancy_agreement" becomes "Tenancy agreement"
function title(type: string) {
  if (!type || type === 'other' || type === 'unknown') return 'Your document';
  const words = type.replace(/_/g, ' ');
  return words[0].toUpperCase() + words.slice(1);
}

export default function ResultPage({ id }: { id: string }) {
  const [data, setData] = useState<Analysis | null>(null);
  const [error, setError] = useState('');
  const [lit, setLit] = useState<number | null>(null);
  const [message, setMessage] = useState('');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      window.location.replace('#login');
      return;
    }
    getAnalysis(id).then(setData).catch((err) => setError(err.message));
  }, [id]);

  // the agent is talking about this clause: open it and bring it into view
  function show(clauseId: number) {
    setLit(clauseId);
    const box = document.getElementById(`clause-${clauseId}`);
    box?.setAttribute('open', '');
    box?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }

  function draft(text: string) {
    setMessage(text);
    setCopied(false);
  }

  function download() {
    // open every clause so the saved copy has everything
    document.querySelectorAll('.res details').forEach((d) => d.setAttribute('open', ''));
    window.print(); // choose "Save as PDF" in the window that opens
  }

  const clauses = data
    ? [...data.clauses].sort((a, b) => LEVELS[a.severity].order - LEVELS[b.severity].order)
    : [];
  const questions = [...new Set(clauses.flatMap((c) => c.questions_for_lawyer))];

  return (
    <div className="up res">
      <TopBar />

      <main className="res-main">
        <a href="#upload" className="res-back">Check another document</a>

        {error && <p className="up-error" role="alert">{error}</p>}
        {!data && !error && <p>Opening your results…</p>}

        {data && (
          <>
            <h1>{title(data.document_type)}</h1>
            <p className="res-summary">{data.summary}</p>

            <ul className="res-counts">
              <li className="bad"><b>{data.risk_summary.critical}</b>risky</li>
              <li className="warn"><b>{data.risk_summary.caution}</b>to check</li>
              <li className="good"><b>{data.risk_summary.standard}</b>fine</li>
            </ul>

            <button type="button" className="btn btn-navy res-download" onClick={download}>
              Download report
            </button>

            <div className="res-grid">
              <div className="res-side">
                <VoicePanel id={id} onClause={show} onMessage={draft} />
              </div>
              <div>
                {message && (
                  <section className="res-box res-message" aria-live="polite">
                    <strong>Your message</strong>
                    <p>{message}</p>
                    <button type="button" onClick={() => navigator.clipboard.writeText(message).then(() => setCopied(true))}>
                      {copied ? 'Copied' : 'Copy'}
                    </button>
                    <a href={`https://wa.me/?text=${encodeURIComponent(message)}`} target="_blank" rel="noreferrer">
                      Open in WhatsApp
                    </a>
                  </section>
                )}

                <h2>Clause by clause</h2>
                {clauses.map((c) => (
                  <details key={c.id} id={`clause-${c.id}`} className={`res-clause ${c.severity}${lit === c.id ? ' is-lit' : ''}`} open={c.severity === 'critical'}>
                    <summary>
                      <span>{c.title}</span>
                      <em>{LEVELS[c.severity].label}</em>
                    </summary>
                    <p>{c.plain_english}</p>
                    {c.red_flags.length > 0 && (
                      <ul>
                        {c.red_flags.map((flag) => <li key={flag}>{flag}</li>)}
                      </ul>
                    )}
                    <blockquote>{c.original_text}</blockquote>
                  </details>
                ))}

                {questions.length > 0 && (
                  <>
                    <h2>Ask your lawyer</h2>
                    <ul className="res-box">
                      {questions.map((q) => <li key={q}>{q}</li>)}
                    </ul>
                  </>
                )}

                {data.checklist.length > 0 && (
                  <>
                    <h2>Before you sign</h2>
                    <div className="res-box">
                      {data.checklist.map((c) => (
                        <label key={c.item}>
                          <input type="checkbox" />
                          <span>{c.item}</span>
                        </label>
                      ))}
                    </div>
                  </>
                )}

                <p className="up-note">SignSafe explains documents. It is not a lawyer.</p>
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}