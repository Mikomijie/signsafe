import { useEffect, useRef, useState, type FormEvent } from 'react';
import { PipecatClient } from '@pipecat-ai/client-js';
import { Avatar } from '@voqalize/avatar/react';
import { VoqalizeMediaManager, createVoqalizeTransport } from '@voqalize/client-transport';
import { startCall } from '../api';
import './VoicePanel.css';

type Line = { who: 'You' | 'SignSafe'; text: string };

type Props = {
  id: string;
  tapped: { id: number } | null; // a clause the person chose by hand
  asked: { text: string; clause: number } | null; // a button they tapped
  onCommand: (command: string, data: Command) => void;
  onSpoken: (words: string) => void; // what the agent is saying; empty when it stops
  onPractice: (on: boolean) => void;
};

export type Command = { clause_id?: number; text?: string; tab?: string; number?: number; what?: string };

export default function VoicePanel({ id, tapped, asked, onCommand, onSpoken, onPractice }: Props) {
  const [state, setState] = useState<'idle' | 'connecting' | 'live'>('idle');
  const [lines, setLines] = useState<Line[]>([]);
  const [typed, setTyped] = useState('');
  const [muted, setMuted] = useState(false);
  const [error, setError] = useState('');
  const call = useRef<PipecatClient | null>(null);
  const speaker = useRef<HTMLAudioElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const said = useRef<Line[]>([]); // the latest words, for the call's own handlers
  const leaving = useRef<'' | 'end' | 'new'>(''); // what to do after the goodbye
  const [practising, setPractising] = useState(false);
  const [talking, setTalking] = useState(false); // is the agent speaking?
  const [expanded, setExpanded] = useState(false); // phones: is the conversation open?
  const pending = useRef<Props['asked']>(null); // tapped before the call was ready
  const [client, setClient] = useState<PipecatClient | null>(null); // the face follows this
  const [showFace, setShowFace] = useState(false); // off until they ask for it
  const [face, setFace] = useState('emily'); // matches the voice that is speaking

  // keep the newest words in view
  useEffect(() => {
    said.current = lines;
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [lines]);

  // words from the same speaker join into one line
  function add(who: Line['who'], text: string) {
    if (!text.trim()) return;
    setLines((old) => {
      const last = old[old.length - 1];
      if (last?.who !== who) return [...old, { who, text: text.trim() }];
      return [...old.slice(0, -1), { who, text: `${last.text} ${text.trim()}` }];
    });
  }

  function save() {
    const text = said.current.map((l) => `${l.who}: ${l.text}`).join('\n\n');
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
    link.download = 'SignSafe conversation.txt';
    link.click();
    URL.revokeObjectURL(link.href);
  }

  // hang up if the person leaves the page
  useEffect(() => () => { call.current?.disconnect(); call.current = null; }, []);

  // tell the agent what they tapped, so "this one" makes sense to it
  useEffect(() => {
    if (tapped && call.current?.state === 'ready') {
      call.current.sendUIEvent('clause_opened', { clause_id: tapped.id });
    }
  }, [tapped]);

  useEffect(() => { onPractice(practising); }, [practising]);

  // say a tapped button to the agent, as if they had spoken it
  async function deliver(ask: NonNullable<Props['asked']>) {
    if (!call.current) return;
    call.current.sendUIEvent('clause_opened', { clause_id: ask.clause });
    add('You', ask.text);
    await call.current.sendText(ask.text);
  }

  // a button works even before the call has started
  useEffect(() => {
    if (!asked) return;
    if (call.current?.state === 'ready') {
      deliver(asked);
    } else {
      pending.current = asked;
      if (!call.current) start();
    }
  }, [asked]);

  // arriving straight from the upload: start the call without another click
  useEffect(() => {
    if (sessionStorage.getItem('signsafe_autocall') !== id) return;
    const timer = setTimeout(() => {
      sessionStorage.removeItem('signsafe_autocall');
      start();
    }, 0);
    return () => clearTimeout(timer);
  }, [id]);

  // hang up or move on, once the agent has finished speaking
  function leave() {
    const next = leaving.current;
    if (!next) return;
    leaving.current = '';
    end();
    if (next === 'new') window.location.hash = '#upload';
  }

  function reset() {
    setPractising(false);
    setTalking(false);
    call.current = null;
    setClient(null);
    setFace('emily');
    setState('idle');
    setMuted(false);
  }

  async function start() {
    setError('');
    setLines([]);
    said.current = [];
    leaving.current = '';
    call.current?.disconnect(); // never two calls at once
    setState('connecting');
    // lets Voqalize retry the sound if a phone browser blocks it
    const mediaManager = new VoqalizeMediaManager();
    if (speaker.current) mediaManager.bindOutputElement(speaker.current);

    const client = new PipecatClient({
      transport: createVoqalizeTransport({ mediaManager }),
      enableMic: true,
      callbacks: {
        // the agent's voice
        onTrackStarted: (track, participant) => {
          if (track.kind === 'audio' && !participant?.local && speaker.current) {
            speaker.current.srcObject = new MediaStream([track]);
          }
        },
        // the words, as they are said
        onBotTtsText: (data) => {
          add('SignSafe', data.text);
          onSpoken(data.text);
        },
        onUserTranscript: (data) => {
          if (data.final) add('You', data.text);
        },
        // what the agent wants shown on screen
        onUICommand: ({ command, payload }) => {
          const data = (payload ?? {}) as Command & { on?: boolean };
          if (command === 'practice') setPractising(Boolean(data.on));
          else if (command === 'set_face') setFace((payload as { face: string }).face);
          else if (command === 'download' && data.what === 'conversation') save();
          else if (command === 'end_call' || command === 'new_document') {
            leaving.current = command === 'end_call' ? 'end' : 'new';
            setTimeout(leave, 8000); // in case we never hear it stop
          } else onCommand(command, data);
        },
        onBotStartedSpeaking: () => setTalking(true),
        onBotStoppedSpeaking: () => {
          setTalking(false);
          onSpoken('');
          if (leaving.current) setTimeout(leave, 600);
        },
        onDeviceError: () => setError('Allow the microphone, or type your question instead.'),
        onDisconnected: () => { if (call.current === client) reset(); },
      },
    });
    call.current = client;
    setClient(client);

    try {
      const params = await startCall(id);
      params.webrtc_request_params.headers = new Headers(params.webrtc_request_params.headers);
      await client.connect(params);
      if (call.current === client) {
        setState('live');
        if (pending.current) await deliver(pending.current);
        pending.current = null;
      }
    } catch (err) {
      console.error(err);
      client.disconnect();
      pending.current = null;
      if (call.current === client) {
        reset();
        setError(err instanceof Error ? err.message : 'Could not start the call.');
      }
    }
  }

  function end() {
    call.current?.disconnect();
    reset();
  }

  function mute() {
    call.current?.enableMic(muted);
    setMuted(!muted);
  }

  async function send(e: FormEvent) {
    e.preventDefault();
    const words = typed.trim();
    if (!words || !call.current) return;
    setTyped('');
    add('You', words);
    await call.current.sendText(words);
  }

  const status = state === 'connecting' ? 'Calling' : state === 'idle' ? '' : talking ? 'Speaking' : 'Listening';
  const latest = [...lines].reverse().find((l) => l.who === 'SignSafe')?.text;

  return (
    <aside className={`voice is-${state}${talking ? ' is-talking' : ''}${expanded ? ' is-expanded' : ''}`}>
      <header>
        {showFace && client && (
          <Avatar client={client} character={practising ? 'rohan' : face} motionGain={0.5} className="voice-face" />
        )}
        <div className="voice-title">
          <h2>Your adviser</h2>
          {status && (
            <span className="voice-status">
              <svg width="36" height="16" viewBox="0 0 36 16" aria-hidden="true">
                <path d="M2 6v4" /><path d="M8 3v10" /><path d="M14 1v14" /><path d="M20 4v8" /><path d="M26 2v12" /><path d="M32 6v4" />
              </svg>
              {status}
            </span>
          )}
        </div>
        {state !== 'idle' && (
          <button type="button" className="voice-face-button" aria-pressed={showFace} onClick={() => setShowFace(!showFace)}>
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
              <circle cx="8" cy="5.5" r="3" /><path d="M2.5 14c.8-3 3-4 5.5-4s4.7 1 5.5 4" />
            </svg>
            {showFace ? 'Hide face' : 'Show face'}
          </button>
        )}
      </header>

      {practising && <p className="voice-practice">Practice: you are talking to the other side. Say stop to finish.</p>}
      {/* phones only: the latest words, while the conversation is closed */}
      {state === 'live' && latest && <p className="voice-latest">{latest}</p>}

      <div className="voice-log" ref={log} aria-live="polite">
        {lines.length === 0 && (
          <p className="voice-empty">
            {state === 'live' ? 'Listening. Speak or type.' : state === 'connecting' ? 'Calling SignSafe…' : 'Ask about anything in your document.'}
          </p>
        )}
        {lines.map((l, i) => (
          <p key={i}>
            <b className={l.who === 'You' ? 'mine' : ''}>{l.who}</b>
            {l.text}
          </p>
        ))}
        {lines.length > 0 && (
          <button type="button" className="voice-save" onClick={save}>Download conversation</button>
        )}
      </div>

      <div className="voice-foot">
        {error && <p className="voice-error" role="alert">{error}</p>}
        {state === 'live' && (
          <>
            <p className="voice-hint">Say "next", "let me practise" or "write the message".</p>
            <form onSubmit={send}>
              <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="Or type your question" aria-label="Type your question" />
              <button type="submit">Send</button>
            </form>
          </>
        )}
        <div className="voice-row">
          {state === 'idle' ? (
            <button type="button" className="voice-gold" onClick={start}>Start talking</button>
          ) : (
            <>
              {state === 'live' && <button type="button" onClick={mute}>{muted ? 'Unmute' : 'Mute'}</button>}
              <button type="button" className="voice-open" onClick={() => setExpanded(!expanded)}>
                {expanded ? 'Hide' : 'Conversation'}
              </button>
              <button type="button" className="voice-gold" onClick={end}>End call</button>
            </>
          )}
        </div>
      </div>

      <audio ref={speaker} autoPlay />
    </aside>
  );
}