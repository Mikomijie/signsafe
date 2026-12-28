import './Catches.css';

const cards = [
  {
    image: '/images/hidden.jpg',
    alt: 'A second page lifting from under a contract',
    title: 'Hidden obligations',
    text: 'Automatic renewals, penalties and duties tucked into the back pages.',
  },
  {
    image: '/images/missing.jpg',
    alt: 'A contract with a section cut out of the page',
    title: 'Missing protections',
    text: 'What the contract leaves out, like a way to end it or settle a dispute.',
  },
  {
    image: '/images/unfair.jpg',
    alt: 'A brass balance scale tipped to one side',
    title: 'Unfair terms',
    text: 'Rules that bind you tightly and leave the other side free.',
  },
];

export default function Catches() {
  return (
    <section id="catches" className="catches">
      <h2>The three things that usually hurt later.</h2>
      <div className="catches-grid">
        {cards.map((card) => (
          <article key={card.title}>
            <img src={card.image} alt={card.alt} />
            <h3>{card.title}</h3>
            <p>{card.text}</p>
          </article>
        ))}
      </div>
    </section>
  );
}