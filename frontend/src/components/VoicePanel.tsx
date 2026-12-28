import { useEffect, useRef, useState, type FormEvent } from 'react';
import { PipecatClient } from '@pipecat-ai/client-js';
import { VoqalizeMediaManager, createVoqalizeTransport } from '@voqalize/client-transport';
import { startCall } from '../api';
import './VoicePanel.css';

type Line = { who: 'You' | 'SignSafe'; text: string };

type Props = {
  id: string;
  onClause: (clauseId: number) => void;
  onMessage: (text: string) => void;
};

export default function VoicePanel({ id, onClause, onMessage }: Props) {
  const [state, setState] = useState<'idle' | 'connecting' | 'live'>('idle');
  const [lines, setLines] = useState<Line[]>([]);
  const [typed, setTyped] = useState('');
  const [muted, setMuted] = useState(false);
  const [error, setError] = useState('');
  const call = useRef<PipecatClient | null>(null);
  const speaker = useRef<HTMLAudioElement>(null);
  const log = useRef<HTMLDivElement>(null);

  // keep the newest words in view
  useEffect(() => {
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
    const text = lines.map((l) => `${l.who}: ${l.text}`).join('\n\n');
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
    link.download = 'SignSafe conversation.txt';
    link.click();
    URL.revokeObjectURL(link.href);
  }

  // hang up if the person leaves the page
  useEffect(() => () => { call.current?.disconnect(); call.current = null; }, []);

  function reset() {
    call.current = null;
    setState('idle');
    setMuted(false);
  }

  async function start() {
    setError('');
    setLines([]);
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
        onBotTtsText: (data) => add('SignSafe', data.text),
        onUserTranscript: (data) => {
          if (data.final) add('You', data.text);
        },
        // what the agent wants shown on screen
        onUICommand: ({ command, payload }) => {
          const data = payload as { clause_id?: number; text?: string };
          if (command === 'show_clause' && data.clause_id) onClause(data.clause_id);
          if (command === 'show_message' && data.text) onMessage(data.text);
        },
        onDeviceError: () => setError('Allow the microphone, or type your question instead.'),
        onDisconnected: () => { if (call.current === client) reset(); },
      },
    });
    call.current = client;

    try {
      const params = await startCall(id);
      params.webrtc_request_params.headers = new Headers(params.webrtc_request_params.headers);
      await client.connect(params);
      if (call.current === client) setState('live');
    } catch (err) {
      console.error(err);
      client.disconnect();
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

  return (
    <aside className={`voice is-${state}`}>
      <h2>Talk it through</h2>
      <div className="voice-bars" aria-hidden="true">
        {[0, 1, 2, 3, 4, 5, 6].map((n) => <i key={n} />)}
      </div>
      {state !== 'live' && lines.length === 0 && (
        <p className="voice-caption">
          {state === 'connecting' ? 'Calling SignSafe…' : 'Ask about anything in your document.'}
        </p>
      )}

      {(lines.length > 0 || state === 'live') && (
        <div className="voice-log" ref={log} aria-live="polite">
          {lines.length === 0 && <p>Listening. Speak or type.</p>}
          {lines.map((l, i) => (
            <p key={i} className={l.who === 'You' ? 'mine' : ''}>
              <b>{l.who}</b>
              {l.text}
            </p>
          ))}
        </div>
      )}

      {lines.length > 0 && (
        <button type="button" className="voice-save" onClick={save}>Download conversation</button>
      )}

      {error && <p className="voice-error" role="alert">{error}</p>}

      {state === 'idle' ? (
        <button type="button" className="btn btn-gold" onClick={start}>Start talking</button>
      ) : (
        <div className="voice-row">
          {state === 'live' && (
            <button type="button" className="voice-quiet" onClick={mute}>{muted ? 'Unmute' : 'Mute'}</button>
          )}
          <button type="button" className="btn btn-gold" onClick={end}>End call</button>
        </div>
      )}

      {state === 'live' && (
        <form onSubmit={send}>
          <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="Or type your question" aria-label="Type your question" />
          <button type="submit" className="voice-quiet">Send</button>
        </form>
      )}

      <audio ref={speaker} autoPlay />
    </aside>
  );
}