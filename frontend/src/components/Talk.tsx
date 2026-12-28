import './Talk.css';

export default function Talk() {
  return (
    <section id="talk" className="wrap talk">
      <img
        src="/images/voice.jpg"
        alt="A woman holding a document and speaking to her laptop at a wooden table"
      />

      <div>
        <h2>Ask it like you’d ask a friend.</h2>
        <p>
          Speak or type your question. The clause lights up on screen while
          SignSafe answers, and you leave with a list of questions for your
          lawyer.
        </p>

        <div className="questions">
          <span>“What happens if I move out early?”</span>
          <span>“Can they raise my rent halfway?”</span>
          <span>“Who pays if the roof leaks?”</span>
        </div>

        <a href="#upload" className="btn btn-navy" style={{ marginTop: 24, display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}>
  Upload your document
</a>
      </div>
    </section>
  );
}