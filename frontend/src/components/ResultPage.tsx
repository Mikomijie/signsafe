import { useEffect, useState } from 'react';
import { getAnalysis, getToken, type Analysis } from '../api';
import { TopBar } from './UploadPage';
import VoicePanel, { type Command } from './VoicePanel';
import { Finish, MessageBox, signed } from './Finish';
import './ResultPage.css';

const LEVELS = {
  critical: { label: 'Serious', order: 0 },
  caution: { label: 'To check', order: 1 },
  standard: { label: 'Fine', order: 2 },
};

// "tenancy_agreement" becomes "Tenancy agreement"
function title(type: string) {
  if (!type || type === 'other' || type === 'unknown') return 'Your document';
  const words = type.replace(/_/g, ' ');
  return words[0].toUpperCase() + words.slice(1);
}

type Tab = 'clauses' | 'lawyer' | 'checklist' | 'done';

const TABS = [
  ['clauses', 'Clauses'],
  ['lawyer', 'Questions for a lawyer'],
  ['checklist', 'Before you sign'],
  ['done', 'What now'],
] as const;

const BUTTONS = ['Explain it simpler', 'What would you do?', 'Let me practise', 'Write the message'];

// only the letters and numbers, so spoken words can be matched with written ones
function plain(text: string) {
  return text.toLowerCase().replace(/['’]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
}

// which part of the card is being read out, and how far along it the voice is
function reading(heard: string, meaning: string, asking: string) {
  const words = plain(heard).split(' ');
  // each written word, with the place in the text where it ends
  const index = (text: string) =>
    [...text.matchAll(/\S+/g)].flatMap((m) =>
      plain(m[0]).split(' ').filter(Boolean).map((word) => ({ word, upto: m.index + m[0].length })),
    );
  const parts = [['meaning', index(meaning)], ['asking', index(asking)]] as const;
  for (let end = words.length; end >= 3; end--) {
    const run = words.slice(end - 3, end);
    for (const [part, written] of parts) {
      const at = written.findIndex((_, i) => run.every((word, n) => written[i + n]?.word === word));
      if (at >= 0) return { part, upto: written[at + 2].upto };
    }
  }
  return { part: '', upto: 0 };
}

// the words already spoken are shaded
function Spoken({ text, upto }: { text: string; upto: number }) {
  if (!upto) return <>{text}</>;
  return (
    <>
      <span className="res-said">{text.slice(0, upto)}</span>
      {text.slice(upto)}
    </>
  );
}

// what to ask the other side for (older saved documents have no suggestion)
function ask(c: Analysis['clauses'][number] & { suggestion?: string }) {
  return c.suggestion || c.questions_for_lawyer[0] || '';
}

export default function ResultPage({ id }: { id: string }) {
  const [data, setData] = useState<Analysis | null>(null);
  const [error, setError] = useState('');
  const [open, setOpen] = useState(0); // which clause is on screen
  const [tab, setTab] = useState<Tab>('clauses');
  const [message, setMessage] = useState('');
  const [writing, setWriting] = useState(false); // is the message on screen?
  const [ticked, setTicked] = useState<number[]>([]); // lines done, counting from 1
  const [tapped, setTapped] = useState<{ id: number } | null>(null);
  const [listing, setListing] = useState(false); // is the clause list open?
  const [original, setOriginal] = useState(false); // is the legal wording open?
  const [asked, setAsked] = useState<{ text: string; clause: number } | null>(null);
  const [heard, setHeard] = useState(''); // the agent's latest words
  const [practising, setPractising] = useState(false);
  const [seen, setSeen] = useState<number[]>([]); // clauses they have been shown

  useEffect(() => {
    if (!getToken()) {
      window.location.replace('#login');
      return;
    }
    getAnalysis(id).then(setData).catch((err) => setError(err.message));
  }, [id]);

  // riskiest first
  const clauses = data
    ? [...data.clauses].sort((a, b) => LEVELS[a.severity].order - LEVELS[b.severity].order)
    : [];
  const questions = [...new Set(clauses.flatMap((c) => c.questions_for_lawyer))];
  const clause = clauses[open];
  const lit = clause && !practising ? reading(heard, clause.plain_english, ask(clause)) : { part: '', upto: 0 };

  // count every clause that has been on screen
  useEffect(() => {
    if (clause) setSeen((old) => (old.includes(clause.id) ? old : [...old, clause.id]));
  }, [clause?.id]);


  // the agent is talking about this clause: put it on screen
  function show(clauseId: number) {
    const found = clauses.findIndex((c) => c.id === clauseId);
    if (found < 0) return;
    setTab('clauses');
    setOpen(found);
    setListing(false);
    setWriting(false);
    document.querySelector('.res-sheet')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function draft(text: string) {
    setMessage(signed(text));
    setWriting(true);
    setListing(false);
  }

  // open one of the other pages
  function go(next: Tab) {
    setTab(next);
    setListing(false);
    setWriting(false);
  }

  // a button that asks the agent to do something
  function say(text: string) {
    setAsked({ text, clause: clauses[open].id });
  }

  function download() {
    window.print(); // choose "Save as PDF"; the print styles show everything
  }

  // what the agent asks the page to do
  function obey(command: string, value: Command) {
    if (command === 'show_clause' && value.clause_id) show(value.clause_id);
    if (command === 'show_message' && value.text) draft(value.text);
    if (command === 'show_tab') go(value.tab as Tab);
    if (command === 'tick_item' && value.number) tick(value.number, true);
    if (command === 'download') download();
  }

  function listen(words: string) {
    setHeard((old) => (words ? `${old} ${words}`.trim().split(/\s+/).slice(-8).join(' ') : ''));
  }

  function tick(number: number, done: boolean) {
    setTicked((old) => (done ? [...new Set([...old, number])] : old.filter((n) => n !== number)));
  }

  // chosen by hand
  function choose(index: number) {
    setOpen(index);
    go('clauses');
    setTapped({ id: clauses[index].id });
  }

  return (
    <div className="up res">
      <TopBar />

      {error && <p className="res-status up-error" role="alert">{error}</p>}
      {!data && !error && <p className="res-status">Opening your results…</p>}

      {data && (
        <main>
          <div className="res-head">
            <div>
              <h1>{title(data.document_type)}</h1>
              <p>
                {data.risk_summary.critical} serious and {data.risk_summary.caution} to check. You have seen {seen.length} of {clauses.length}.
              </p>
            </div>
            <div className="res-actions">
              {message && !writing && (
                <button type="button" className="res-line" onClick={() => setWriting(true)}>My message</button>
              )}
              <button type="button" className="res-line" onClick={() => setListing(!listing)} aria-expanded={listing}>
                {listing ? 'Close' : 'All clauses'}
              </button>
              <button type="button" className="res-line res-save" onClick={download}>Download report</button>
            </div>
          </div>

          <div className="res-progress" aria-hidden="true">
            <span style={{ width: `${(seen.length / Math.max(clauses.length, 1)) * 100}%` }} />
          </div>

          <div className="res-grid">
            <aside className={`res-index${listing ? ' is-open' : ''}`}>
              <div className="res-tabs">
                {TABS.map(([key, label]) => (
                  <button key={key} type="button" className={tab === key ? 'is-on' : ''} onClick={() => go(key)}>
                    {label}
                  </button>
                ))}
              </div>
              <ol>
                {clauses.map((c, i) => (
                  <li key={c.id}>
                    <button type="button" className={i === open && tab === 'clauses' ? 'is-on' : ''} onClick={() => choose(i)}>
                      <span>{i + 1}</span>
                      {c.title}
                      {seen.includes(c.id) && (
                        <svg width="14" height="14" viewBox="0 0 14 14" aria-label="Seen">
                          <path d="M2 7.5l3.2 3.2L12 3.5" />
                        </svg>
                      )}
                    </button>
                  </li>
                ))}
              </ol>
            </aside>

            <div className="res-content">
              {writing && <MessageBox text={message} onChange={setMessage} onClose={() => setWriting(false)} />}

              <div className={`res-sheet${writing ? ' is-away' : ''}`}>
                <div className={`res-pane${tab === 'clauses' ? '' : ' is-hidden'}`}>
                  {/* all clauses are here for the saved PDF; only one shows on screen */}
                  {clauses.map((c, i) => (
                    <article key={c.id} className={`res-clause ${c.severity}${i === open ? ' is-on' : ''}`}>
                      <h2>{c.title}</h2>
                      <em>{LEVELS[c.severity].label}</em>
                      <div className={`res-mean${i === open && lit.part === 'meaning' ? ' is-read' : ''}`}>
                        <h3>In simple words</h3>
                        <p className="res-plain">
                          <Spoken text={c.plain_english} upto={i === open && lit.part === 'meaning' ? lit.upto : 0} />
                        </p>
                      </div>
                      {c.severity !== 'standard' && ask(c) && (
                        <section className={i === open && lit.part === 'asking' ? 'is-read' : ''}>
                          <h3>What to ask for</h3>
                          <p>
                            <Spoken text={ask(c)} upto={i === open && lit.part === 'asking' ? lit.upto : 0} />
                          </p>
                        </section>
                      )}
                      <button type="button" className="res-more" onClick={() => setOriginal(!original)}>
                        {original ? 'Hide the legal wording' : 'See the legal wording'}
                      </button>
                      <section className={`res-original${original ? ' is-open' : ''}`}>
                        <h3>As written in your document</h3>
                        <blockquote>{c.original_text}</blockquote>
                      </section>
                    </article>
                  ))}

                  {clause && (
                    <div className="res-acts">
                      {(practising ? ['Stop practising'] : BUTTONS).map((label) => (
                        <button
                          key={label}
                          type="button"
                          onClick={() => setAsked({ text: practising ? 'Stop' : label, clause: clause.id })}
                        >
                          {label}
                        </button>
                      ))}
                    </div>
                  )}

                  {clause && (
                    <div className="res-step">
                      <button type="button" onClick={() => choose(open - 1)} disabled={open === 0}>Previous</button>
                      <span>{open + 1} of {clauses.length}</span>
                      {open < clauses.length - 1 ? (
                        <button type="button" className="go" onClick={() => choose(open + 1)}>Next clause</button>
                      ) : (
                        <button type="button" className="go" onClick={() => { go('done'); say('What now?'); }}>Finish</button>
                      )}
                    </div>
                  )}
                </div>

                <section className={`res-pane res-list-pane${tab === 'lawyer' ? '' : ' is-hidden'}`}>
                  <h2>Questions for a lawyer</h2>
                  <ul>
                    {questions.map((q) => <li key={q}>{q}</li>)}
                  </ul>
                </section>

                <section className={`res-pane res-list-pane${tab === 'checklist' ? '' : ' is-hidden'}`}>
                  <h2>Before you sign</h2>
                  {data.checklist.map((c, i) => (
                    <label key={c.item}>
                      <input type="checkbox" checked={ticked.includes(i + 1)} onChange={(e) => tick(i + 1, e.target.checked)} />
                      <span>{c.item}</span>
                    </label>
                  ))}
                </section>

                <div className={`res-pane res-done${tab === 'done' ? '' : ' is-hidden'}`}>
                  <Finish
                    serious={data.risk_summary.critical}
                    check={data.risk_summary.caution}
                    first={clauses.filter((c) => c.severity !== 'standard').slice(0, 3).map((c) => c.title)}
                    onClause={choose}
                    onWrite={() => say('Write the message')}
                    onPractise={() => { choose(0); setAsked({ text: 'Let me practise', clause: clauses[0].id }); }}
                    onChecklist={() => go('checklist')}
                    onLawyer={() => go('lawyer')}
                    onDownload={download}
                  />
                </div>
              </div>

              <p className="res-note">SignSafe explains documents. It is not a lawyer.</p>
            </div>

            <div className="res-side">
              <VoicePanel
                id={id}
                tapped={tapped}
                asked={asked}
                onCommand={obey}
                onSpoken={listen}
                onPractice={setPractising}
              />
            </div>
          </div>
        </main>
      )}
    </div>
  );
}