import { useEffect, useState } from 'react';
import './Reading.css';

const STEPS = [
  'Opening your document',
  'Reading each clause',
  'Looking for hidden penalties',
  'Checking fees and notice periods',
  'Putting it in plain words',
  'Preparing your questions',
];

// shown while the document is being checked
export default function Reading({ name }: { name: string }) {
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  // a new message every 5 seconds; the last one stays
  const step = STEPS[Math.min(Math.floor(seconds / 5), STEPS.length - 1)];

  return (
    <div className="rd">
      <div className="rd-ring">
        <svg viewBox="0 0 64 80" aria-hidden="true">
          <rect x="2" y="2" width="60" height="76" rx="7" fill="#FAF8F5" stroke="#855F24" strokeWidth="2" />
          <g fill="#c9bfae">
            <rect x="12" y="18" width="40" height="4" rx="2" />
            <rect x="12" y="32" width="32" height="4" rx="2" />
            <rect x="12" y="46" width="40" height="4" rx="2" />
            <rect x="12" y="60" width="24" height="4" rx="2" />
          </g>
          <rect className="rd-scan" x="7" y="12" width="50" height="6" rx="3" fill="#C79C5A" opacity="0.55" />
        </svg>
      </div>
      <p className="rd-step" role="status" key={step}>{step}</p>
      <p className="rd-name">{name}</p>
      <div className="rd-bar" aria-hidden="true"><span /></div>
      <p className="rd-time">{seconds}s. This can take a minute or two.</p>
    </div>
  );
}