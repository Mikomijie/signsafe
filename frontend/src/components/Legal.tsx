import Footer from './Footer';
import './Legal.css';

const privacy = [
  ['What you give us', 'The documents or text you upload, the questions you speak or type, and your voice while a call is on.'],
  ['What we use it for', 'Only to explain your document, answer your questions and prepare your lawyer checklist. We do not sell it.'],
  ['Who else processes it', 'Voqalize runs the voice calls, and Google and OpenRouter provide the AI. They receive what they need to do that, under their own terms, and may keep it or use it to improve their services.'],
  ['Storage', 'Your document and its results may be stored on our server or with these services. SignSafe is an early project, so we cannot promise high-level security.'],
  ['Be careful', 'Do not upload ID numbers, bank details, passwords, medical records or anything secret. Remove names and personal details where you can.'],
  ['Other people', 'Only upload a document if you are allowed to share it.'],
];

const terms = [
  ['What SignSafe is', 'A tool that explains documents in plain words. It is an early project built for a hackathon.'],
  ['Not legal advice', 'SignSafe is not a lawyer. Speak to a qualified lawyer before you sign or refuse anything important.'],
  ['It can be wrong', 'The AI can miss a risky clause or explain one wrongly. “Looks fine” does not mean safe. Always read the document yourself.'],
  ['Your part', 'Upload only documents you are allowed to share, and do not use SignSafe for anything unlawful or to harm the service.'],
  ['No guarantee', 'The service is provided as it is. It may change, stop or be unavailable. As far as the law allows, we are not responsible for losses from relying on it.'],
];

export default function Legal({ page }: { page: 'privacy' | 'terms' }) {
  const sections = page === 'privacy' ? privacy : terms;

  return (
    <>
      <main className="legal">
        <a href="#">Back to home</a>
        <h1>{page === 'privacy' ? 'Privacy policy' : 'Terms of use'}</h1>
        <p>Last updated: 28 December 2026</p>

        {sections.map(([title, text]) => (
          <section key={title}>
            <h2>{title}</h2>
            <p>{text}</p>
          </section>
        ))}

        <h2>Questions</h2>
        <p>
          Open an issue on{' '}
          <a href="https://github.com/Mikomijie/signsafe/issues">our GitHub page</a>.
          It is public, so do not post your document there.
        </p>
      </main>
      <Footer />
    </>
  );
}