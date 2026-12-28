import { useEffect, useState } from 'react';
import Hero from './components/Hero';
import Talk from './components/Talk';
import Footer from './components/Footer';
import Legal from './components/Legal';

export default function App() {
  const [hash, setHash] = useState(window.location.hash);

  useEffect(() => {
    const onChange = () => setHash(window.location.hash);
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);

  useEffect(() => {
    if (hash === '#privacy' || hash === '#terms') window.scrollTo(0, 0);
    else if (hash.length > 1) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [hash]);

  if (hash === '#privacy') return <Legal page="privacy" />;
  if (hash === '#terms') return <Legal page="terms" />;

  return (
    <>
      <Hero />
      <Talk />
      <Footer />
    </>
  );
}