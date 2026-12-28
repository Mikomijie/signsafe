import './Navbar.css';

const buttonStyle = {
  display: 'inline-flex',
  alignItems: 'center',
  textDecoration: 'none',
};

export default function Navbar() {
  return (
    <nav className="wrap navbar">
      <a href="#" className="logo" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <img src="/favicon.svg" alt="" style={{ width: 40, height: 40 }} />
        SignSafe
      </a>

      <div className="nav-links">
        <a href="#how">How it works</a>
        <a href="#catches">What it catches</a>
        <a href="#talk">Talk or type</a>
      </div>

      <div className="nav-actions">
        <a href="#login" className="btn btn-ghost" style={{ ...buttonStyle, color: 'var(--navy)' }}>
          Log in
        </a>
        <a href="#signup" className="btn btn-navy" style={buttonStyle}>
          Sign up
        </a>
      </div>
    </nav>
  );
}