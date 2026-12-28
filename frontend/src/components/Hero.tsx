import type { CSSProperties } from 'react';
import Navbar from './Navbar';
import Catches from './Catches';
import Report from './Report';
import './Hero.css';

// Splits a sentence into words, so each one can light up in turn.
function words(text: string, start: number) {
  return text.split(' ').map((word, i) => (
    <span key={i}>
      <span className="word" style={{ '--i': start + i } as CSSProperties}>
        {word}
      </span>{' '}
    </span>
  ));
}

export default function Hero() {
  return (
    <header className="hero">
      <img
        className="hero-img"
        src="/images/hero.jpg"
        alt="A long bridge across a calm lagoon under a soft morning sky"
      />

      <div className="hero-content">
        <Navbar />

        <div className="wrap hero-text">
          <h1>
            {words('Read it all before you sign.', 0)}
            <br />
            <em>{words('We read it with you.', 6)}</em>
          </h1>
          <p>
            Upload a lease, job offer or land agreement. SignSafe points to the
            risky clauses and explains them out loud, in plain words.
          </p>
<a href="#upload" className="btn btn-navy" style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}>Upload your document</a>        </div>

        <Catches />
        <Report />
      </div>
    </header>
  );
}