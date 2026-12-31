// the "What now" page at the end, and the panel for the message
import { useState } from 'react';
import { getUser } from '../api';
import './Finish.css';

// end the message with the person's own name
export function signed(text: string) {
  const name = getUser()?.name;
  if (!name || /(regards|sincerely|faithfully)/i.test(text)) return text;
  return `${text}\n\nKind regards,\n${name}`;
}

type BoxProps = { text: string; onChange: (text: string) => void; onClose: () => void };

export function MessageBox({ text, onChange, onClose }: BoxProps) {
  const [copied, setCopied] = useState(false);
  const body = encodeURIComponent(text);

  function copy() {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  }

  return (
        <section className="my-message">
      <header>
        <h2>Your message</h2>
        <button type="button" onClick={onClose}>Close</button>
      </header>
      <textarea value={text} onChange={(e) => onChange(e.target.value)} aria-label="Your message, you can change it" />
      <footer>
        <button type="button" className="go" onClick={copy}>{copied ? 'Copied' : 'Copy'}</button>
        <a href={`mailto:?subject=${encodeURIComponent('Changes before I sign')}&body=${body}`}>Email it</a>
        <a href={`https://wa.me/?text=${body}`} target="_blank" rel="noreferrer">Send on WhatsApp</a>
        <small>Read it first. SignSafe never sends it for you.</small>
      </footer>
    </section>
  );
}

type FinishProps = {
  serious: number;
  check: number;
  first: string[]; // titles of the clauses to fix first
  onClause: (index: number) => void;
  onWrite: () => void;
  onPractise: () => void;
  onChecklist: () => void;
  onLawyer: () => void;
  onDownload: () => void;
};

export function Finish(p: FinishProps) {
  const steps = [
    ['Ask for changes', 'Write the message to send', p.onWrite],
    ['Practise', 'Say it out loud first', p.onPractise],
    ['Before you sign', 'Go through the checklist', p.onChecklist],
    ['Ask a lawyer', 'See the questions to take along', p.onLawyer],
    ['Keep a copy', 'Download the report', p.onDownload],
  ] as const;

  return (
    <div className="done">
      <h2>What now</h2>
      <p>{p.serious} serious and {p.check} to check. Please don't sign until the serious ones are sorted.</p>

      {p.first.length > 0 && (
        <>
          <h3>Fix these first</h3>
          <ol className="done-first">
            {p.first.map((title, i) => (
              <li key={title}>
                <button type="button" onClick={() => p.onClause(i)}>{title}</button>
              </li>
            ))}
          </ol>
        </>
      )}

      <h3>Your next steps</h3>
      <div className="done-steps">
        {steps.map(([name, hint, run]) => (
          <button key={name} type="button" onClick={run}>
            <strong>{name}</strong>
            <span>{hint}</span>
          </button>
        ))}
      </div>

      <a href="#upload">Check another document</a>
    </div>
  );
}