import './Footer.css';

export default function Footer() {
  return (
    <footer className="footer">
      <div className="wrap footer-grid">
        <div>
          <p className="footer-name">SignSafe</p>
          <p className="footer-about">
            Plain-language help with leases, job offers, land agreements and
            other papers you are asked to sign. Ask by voice or by typing.
          </p>
        </div>

        <div>
          <h3>Product</h3>
          <a href="#how">How it works</a>
          <a href="#catches">What it catches</a>
          <a href="#talk">Talk or type</a>
        </div>

        <div>
          <h3>Account</h3>
          <a href="#login">Log in</a>
          <a href="#signup">Sign up</a>
        </div>

        <div>
          <h3>Legal</h3>
          <a href="#privacy">Privacy policy</a>
          <a href="#terms">Terms of use</a>
        </div>
      </div>

      <div className="wrap footer-bottom">
        <span>© 2026 SignSafe</span>
        <span>SignSafe explains documents. It does not replace a lawyer.</span>
      </div>
    </footer>
  );
}