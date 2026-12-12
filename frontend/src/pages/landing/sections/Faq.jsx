// frontend/src/pages/landing/sections/Faq.jsx
// Static markup, ported 1:1 from the original landing page. The copy is final: never edit any text here.
import { Link } from 'react-router-dom'

export default function Faq() {
  return (
    <section className="lp-faq" id="faq" aria-labelledby="lp-faq-title">
      {' '}
      <div className="lp-section__frame lp-faq__frame">
        {' '}
        <p className="lp-eyebrow">
          <span>FAQ</span>
        </p>
        {' '}
        <div className="lp-heading">
          {' '}
          <h2 className="lp-heading__title" id="lp-faq-title">
            {' '}
            <span className="lp-heading__line">Questions before you start</span>
            {' '}
          </h2>
          {' '}
          <p className="lp-heading__lead">Straight answers, including what LanceraOS doesn’t do.</p>
          {' '}
        </div>
        {' '}
        <ul className="lp-faq__list" role="list">
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">Who is LanceraOS for?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>Freelancers in Pakistan who work with clients abroad. You need to be 18 or older.</p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">Is it free?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>LanceraOS is currently free to use. Paid plans are intended later, and we’ll give notice first.</p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">Does LanceraOS process or hold my money?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>No. Your clients pay you directly, and you record what arrives. LanceraOS isn’t a bank or a payment processor.</p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">Do my clients need an account?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>
                  No. Invoices, proposals, contracts and the client portal open from private links, without a password. Share each link only with the person it’s for.
                </p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">Does it file my taxes or give tax advice?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>
                  No. It estimates the tax your banks took from foreign-currency payments and makes a one-page summary for your accountant. It isn’t tax advice or a tax return.
                </p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">Is the Income Statement an official document?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>
                  No. It is your own declaration, built from your records. LanceraOS doesn’t check or certify it, and a bank, visa office or other body may refuse it or ask for more proof.
                </p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">Are contracts signed here legally binding?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>
                  LanceraOS can’t promise that. It records each typed signature with its time, IP address and browser, and produces a signed PDF with a fingerprint check. It doesn’t verify who is signing, and anyone with the signing link can sign. The templates aren’t legal advice. For anything important, ask a lawyer.
                </p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">What does the AI see when it drafts a proposal?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>
                  {'The job post you paste, your experience notes, your display name, business name and profession. These go to Groq, our AI provider. You read and edit the draft before anything reaches your client. The '}
                  <Link className="lp-faq__link" to="/privacy" discover="none">Privacy Policy</Link>
                  {' lists what each AI feature sends.'}
                </p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">What happens to my data if I delete my account?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>
                  {'You have 30 days to change your mind, and then your personal details are removed. Records about your clients and work, such as invoices, payments, proposals and contracts, aren’t erased automatically, and links you shared may keep working. Delete what you can first, or email '}
                  <a className="lp-faq__link" href="mailto:privacy@lanceraos.com">privacy@lanceraos.com</a>
                  {' and we’ll delete them.'}
                </p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
          <li className="lp-faq__item">
            {' '}
            <details className="lp-faq__details">
              {' '}
              <summary className="lp-faq__summary">
                {' '}
                <span className="lp-faq__question">Can I export my data?</span>
                {' '}
                <span className="lp-faq__mark">
                  <svg
                    className="lp-faq__icon"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                    focusable="false"
                  >
                    <path d="M5 12h14" />
                    <path d="M12 5v14" />
                  </svg>
                </span>
                {' '}
              </summary>
              {' '}
              <div className="lp-faq__answer">
                {' '}
                <p>
                  {'You can download PDFs such as invoices, client statements, Profit & Loss and the Income Statement. There is no one-click export of everything yet. Email '}
                  <a className="lp-faq__link" href="mailto:privacy@lanceraos.com">privacy@lanceraos.com</a>
                  {' to ask for a copy.'}
                </p>
                {' '}
              </div>
              {' '}
            </details>
            {' '}
          </li>
          {' '}
        </ul>
        {' '}
        <p className="lp-faq__more">
          {'Something we didn’t cover? Email '}
          <a className="lp-faq__link" href="mailto:support@lanceraos.com">support@lanceraos.com</a>
          .
        </p>
        {' '}
      </div>
      {' '}
    </section>
  )
}
