import { useEffect, useState } from 'react';
import Hero from './components/Hero';
import Talk from './components/Talk';
import Footer from './components/Footer';
import Legal from './components/Legal';
import AuthPage from './components/AuthPage';
import UploadPage from './components/UploadPage';
import ResultPage from './components/ResultPage';
import DocumentsPage from './components/DocumentsPage';

// addresses that open their own page
const PAGES = ['#privacy', '#terms', '#login', '#signup', '#upload', '#documents'];

export default function App() {
  const [hash, setHash] = useState(window.location.hash);

  useEffect(() => {
    const onChange = () => setHash(window.location.hash);
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);

  useEffect(() => {
    if (PAGES.includes(hash) || hash.startsWith('#result/')) window.scrollTo(0, 0);
    else if (hash.length > 1) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [hash]);

  if (hash === '#privacy') return <Legal page="privacy" />;
  if (hash === '#terms') return <Legal page="terms" />;
  if (hash === '#login') return <AuthPage key="login" mode="login" />;
  if (hash === '#signup') return <AuthPage key="signup" mode="signup" />;
  if (hash === '#upload') return <UploadPage />;
  if (hash === '#documents') return <DocumentsPage />;
  if (hash.startsWith('#result/')) return <ResultPage key={hash} id={hash.slice(8)} />;

  return (
    <>
      <Hero />
      <Talk />
      <Footer />
    </>
  );
}