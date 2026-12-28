import './Report.css';

const clauses = [
  {
    title: '3. Deposit',
    text: 'The deposit is refunded within 30 days of moving out.',
    turn: 2,
  },
  {
    title: '8. Repairs',
    text: 'The tenant pays for all repairs, including structural damage.',
    turn: 1,
  },
  {
    title: '14. Renewal',
    text: 'This lease renews for 2 years unless 90 days’ written notice is given.',
    turn: 0,
  },
];

const notes = [
  {
    label: 'High risk, clause 14',
    text: 'Miss the notice date and you’re tied in for two more years.',
  },
  {
    label: 'Check this, clause 8',
    text: 'A cracked wall or a bad roof could come out of your pocket.',
  },
  {
    label: 'Looks fine, clause 3',
    text: 'You get your deposit back within a month. That’s clear.',
  },
];

export default function Report() {
  return (
    <section id="how" className="report">
      <div className="report-page">
        <h3>Sample: tenancy agreement</h3>
        {clauses.map((clause) => (
          <div key={clause.title}>
            <strong>{clause.title}</strong>
            <p>
              <span className={`mark turn-${clause.turn}`}>{clause.text}</span>
            </p>
          </div>
        ))}
      </div>

      <div className="report-notes">
        {notes.map((note, i) => (
          <div className={`note turn-${i}`} key={note.label}>
            <small>{note.label}</small>
            <p>{note.text}</p>
          </div>
        ))}
      </div>
    </section>
  );
}