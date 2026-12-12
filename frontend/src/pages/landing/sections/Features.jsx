// frontend/src/pages/landing/sections/Features.jsx
// Static markup, ported 1:1 from the original landing page. The copy is final: never edit any text here.

export default function Features() {
  return (
    <section className="lp-tools" id="features" aria-labelledby="lp-tools-title">
      {' '}
      <div className="lp-section__frame">
        {' '}
        <p className="lp-eyebrow">Features</p>
        {' '}
        <div className="lp-heading">
          {' '}
          <h2 className="lp-heading__title" id="lp-tools-title">
            {' '}
            <span className="lp-heading__line">Win work. Get paid.</span>
            {' '}
            <span className="lp-heading__line">Know your money.</span>
            {' '}
          </h2>
          {' '}
          <p className="lp-heading__lead">Ten connected tools for freelancers, from the first proposal to your statement of income.</p>
          {' '}
        </div>
        {' '}
        <div className="lp-tabs">
          {' '}
          <div className="lp-tabs__list">
            {' '}
            <a className="lp-tab" id="lp-tab-win" href="#lp-panel-win">
              {' '}
              <span className="lp-tab__icon">
                <svg
                  className="lp-tab__glyph"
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
                  <path d="m11 17 2 2a1 1 0 1 0 3-3" />
                  <path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.25L21 4" />
                  <path d="m21 3 1 11h-2" />
                  <path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3" />
                  <path d="M3 4h8" />
                </svg>
              </span>
              {' '}
              <span className="lp-tab__body">
                {' '}
                <span className="lp-tab__title" id="lp-tab-win-title">Win work</span>
                {' '}
                <span className="lp-tab__summary">
                  {' '}
                  <span className="lp-tab__tools">
                    {' '}
                    <span>Proposals</span>
                    {' '}
                    <span>Contracts</span>
                    {' '}
                  </span>
                  {' '}
                  <span className="lp-tab__text">Draft a proposal, send a link, and turn a yes into a contract and an invoice.</span>
                  {' '}
                </span>
                {' '}
              </span>
              {' '}
              <span className="lp-tab__more">
                {' '}
                <span className="lp-tab__see">
                  {'See details '}
                  <svg
                    className="lp-tab__arrow"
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
                    <path d="M12 5v14" />
                    <path d="m19 12-7 7-7-7" />
                  </svg>
                </span>
                {' '}
                <span className="lp-tab__shown">Shown below</span>
                {' '}
              </span>
              {' '}
            </a>
            {' '}
            <a className="lp-tab is-selected" id="lp-tab-paid" href="#lp-panel-paid">
              {' '}
              <span className="lp-tab__icon">
                <svg
                  className="lp-tab__glyph"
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
                  <path d="M11 15h2a2 2 0 1 0 0-4h-3c-.6 0-1.1.2-1.4.6L3 17" />
                  <path d="m7 21 1.6-1.4c.3-.4.8-.6 1.4-.6h4c1.1 0 2.1-.4 2.8-1.2l4.6-4.4a2 2 0 0 0-2.75-2.91l-4.2 3.9" />
                  <path d="m2 16 6 6" />
                  <circle cx="16" cy="9" r="2.9" />
                  <circle cx="6" cy="5" r="3" />
                </svg>
              </span>
              {' '}
              <span className="lp-tab__body">
                {' '}
                <span className="lp-tab__title" id="lp-tab-paid-title">Get paid</span>
                {' '}
                <span className="lp-tab__summary">
                  {' '}
                  <span className="lp-tab__tools">
                    {' '}
                    <span>Clients</span>
                    {' '}
                    <span>Invoices</span>
                    {' '}
                    <span>Payments</span>
                    {' '}
                  </span>
                  {' '}
                  <span className="lp-tab__text">Keep client records, send invoices and record the payments you receive.</span>
                  {' '}
                </span>
                {' '}
              </span>
              {' '}
              <span className="lp-tab__more">
                {' '}
                <span className="lp-tab__see">
                  {'See details '}
                  <svg
                    className="lp-tab__arrow"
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
                    <path d="M12 5v14" />
                    <path d="m19 12-7 7-7-7" />
                  </svg>
                </span>
                {' '}
                <span className="lp-tab__shown">Shown below</span>
                {' '}
              </span>
              {' '}
            </a>
            {' '}
            <a className="lp-tab" id="lp-tab-money" href="#lp-panel-money">
              {' '}
              <span className="lp-tab__icon">
                <svg
                  className="lp-tab__glyph"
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
                  <path d="M3 3v16a2 2 0 0 0 2 2h16" />
                  <path d="M18 17V9" />
                  <path d="M13 17V5" />
                  <path d="M8 17v-3" />
                </svg>
              </span>
              {' '}
              <span className="lp-tab__body">
                {' '}
                <span className="lp-tab__title" id="lp-tab-money-title">Know your money</span>
                {' '}
                <span className="lp-tab__summary">
                  {' '}
                  <span className="lp-tab__tools">
                    {' '}
                    <span>Expenses</span>
                    {' '}
                    <span>{'Profit & Loss'}</span>
                    {' '}
                    <span>Tax</span>
                    {' '}
                    <span>Health Score</span>
                    {' '}
                    <span>Income Statement</span>
                    {' '}
                  </span>
                  {' '}
                  <span className="lp-tab__text">See what you earned and spent, and prepare the summaries you need.</span>
                  {' '}
                </span>
                {' '}
              </span>
              {' '}
              <span className="lp-tab__more">
                {' '}
                <span className="lp-tab__see">
                  {'See details '}
                  <svg
                    className="lp-tab__arrow"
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
                    <path d="M12 5v14" />
                    <path d="m19 12-7 7-7-7" />
                  </svg>
                </span>
                {' '}
                <span className="lp-tab__shown">Shown below</span>
                {' '}
              </span>
              {' '}
            </a>
            {' '}
          </div>
          {' '}
          <div className="lp-tabs__panels">
            {' '}
            <div className="lp-panel lp-panel--win" id="lp-panel-win">
              {' '}
              <h3 className="lp-panel__title">Win work</h3>
              {' '}
              <p className="lp-panel__lead">Draft a proposal, send a link, and turn a yes into a contract and an invoice.</p>
              {' '}
              <div className="lp-panel__columns">
                {' '}
                <div className="lp-panel__column">
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <path d="M2 3h20" />
                        <path d="M21 3v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V3" />
                        <path d="m7 21 5-5 5 5" />
                      </svg>
                      Proposals
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>
                        Write one yourself, or get an AI draft from a pasted job post in a Professional, Friendly or Technical tone. The AI writes text only. Prices and dates stay yours.
                      </li>
                      {' '}
                      <li>A score and tips show what is missing before you send. It doesn’t predict whether you’ll win.</li>
                      {' '}
                      <li>Send by email or link. Your client accepts or declines without an account, and you can see when it’s viewed.</li>
                      {' '}
                      <li>Turn an accepted proposal into a draft invoice, a contract or both.</li>
                      {' '}
                    </ul>
                    {' '}
                  </div>
                  {' '}
                </div>
                {' '}
                <div className="lp-panel__column">
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <path d="M14.364 13.634a2 2 0 0 0-.506.854l-.837 2.87a.5.5 0 0 0 .62.62l2.87-.837a2 2 0 0 0 .854-.506l4.013-4.009a1 1 0 0 0-3.004-3.004z" />
                        <path d="M14.487 7.858A1 1 0 0 1 14 7V2" />
                        <path d="M20 19.645V20a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l2.516 2.516" />
                        <path d="M8 18h1" />
                      </svg>
                      Contracts
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>Start from a template: Web Development, Design, Consulting, Content Writing or Custom.</li>
                      {' '}
                      <li>Edit the sections, fill in the blanks and set the key terms.</li>
                      {' '}
                      <li>You and your client each sign by typing a name. Your client needs no account and can decline.</li>
                      {' '}
                      <li>
                        Your client is emailed the signed PDF, and so are you if that notice is on. LanceraOS keeps a signature record and a fingerprint check.
                      </li>
                      {' '}
                    </ul>
                    {' '}
                  </div>
                  {' '}
                </div>
                {' '}
              </div>
              {' '}
            </div>
            {' '}
            <div className="lp-panel lp-panel--paid" id="lp-panel-paid">
              {' '}
              <h3 className="lp-panel__title">Get paid</h3>
              {' '}
              <p className="lp-panel__lead">Keep client records, send invoices and record the payments you receive.</p>
              {' '}
              <div className="lp-panel__columns">
                {' '}
                <div className="lp-panel__column">
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                        <path d="M16 3.128a4 4 0 0 1 0 7.744" />
                        <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
                        <circle cx="9" cy="7" r="4" />
                      </svg>
                      Clients
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>Search, filter and tag clients, keep private notes, and flag or archive them.</li>
                      {' '}
                      <li>A reliability badge comes from settled invoices. It is not a credit check.</li>
                      {' '}
                      <li>Download a client statement as a PDF.</li>
                      {' '}
                      <li>
                        A saved client gets a private portal with no password. There they see delivered invoices and payments, acknowledge invoices, report a payment, message you or ask to change their details.
                      </li>
                      {' '}
                    </ul>
                    {' '}
                  </div>
                  {' '}
                </div>
                {' '}
                <div className="lp-panel__column">
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />
                        <path d="M14 2v5a1 1 0 0 0 1 1h5" />
                        <path d="M10 9H8" />
                        <path d="M16 13H8" />
                        <path d="M16 17H8" />
                      </svg>
                      Invoices
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>Build one in three steps, with drafts saved as you go. Add tax, discount, notes, payment terms and a late fee.</li>
                      {' '}
                      <li>Invoice in USD, EUR, GBP or PKR, with your business name and logo.</li>
                      {' '}
                      <li>Pick a layout from the template gallery, preview the PDF, save presets and duplicate.</li>
                      {' '}
                      <li>Email the PDF from your own address or ours, copy the link, or mark it sent if you shared it yourself.</li>
                      {' '}
                      <li>A QR code on the PDF opens your payment details and the amount due.</li>
                      {' '}
                      <li>Automatic reminders can follow up on overdue invoices sent through LanceraOS. A formal notice is never sent automatically.</li>
                      {' '}
                      <li>Set up recurring invoices, record part payments and refunds, and follow each status, including Viewed and Overdue.</li>
                      {' '}
                      <li>Reply to client comments, confirm or reject reported payments, and open invoice analytics.</li>
                      {' '}
                    </ul>
                    {' '}
                  </div>
                  {' '}
                </div>
                {' '}
                <div className="lp-panel__column">
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <rect width="20" height="14" x="2" y="5" rx="2" />
                        <line x1="2" x2="22" y1="10" y2="10" />
                        <path d="M6 14h2" />
                      </svg>
                      Payments
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>Record money from Payoneer, Wise, JazzCash, Easypaisa, your bank, cash or elsewhere.</li>
                      {' '}
                      <li>Link a payment to one or more invoices, with exact matches suggested and a warning for likely duplicates.</li>
                      {' '}
                      <li>
                        Import a CSV statement, check every row first, and undo the import if needed. Rows it recognises as conversions, top-ups, fees or money going out are never imported.
                      </li>
                      {' '}
                      <li>Payments keep an exchange rate from near their own date. These are reference rates, not your bank’s.</li>
                      {' '}
                    </ul>
                    {' '}
                    <p className="lp-tool__note">LanceraOS records payments. It doesn’t process or hold money.</p>
                    {' '}
                  </div>
                  {' '}
                </div>
                {' '}
              </div>
              {' '}
            </div>
            {' '}
            <div className="lp-panel lp-panel--money" id="lp-panel-money">
              {' '}
              <h3 className="lp-panel__title">Know your money</h3>
              {' '}
              <p className="lp-panel__lead">See what you earned and spent, and prepare the summaries you need.</p>
              {' '}
              <div className="lp-panel__columns">
                {' '}
                <div className="lp-panel__column">
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <path d="M12 3v18" />
                        <path d="M17 5H9.5a1 1 0 000 7h5a1 1 0 010 7H6" />
                      </svg>
                      Expenses
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>Record costs in 12 categories with a vendor and description, and mark the ones you treat as deductible to see their total.</li>
                      {' '}
                    </ul>
                    {' '}
                  </div>
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <path d="M16 7h6v6" />
                        <path d="m22 7-8.5 8.5-5-5L2 17" />
                      </svg>
                      {'Profit & Loss'}
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>Choose a period of up to 60 months, including the July to June tax year, and a currency.</li>
                      {' '}
                      <li>See income, expenses and net by month, source and category, on a cash basis. Download the PDF.</li>
                      {' '}
                    </ul>
                    {' '}
                  </div>
                  {' '}
                </div>
                {' '}
                <div className="lp-panel__column">
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <path d="M10 18v-7" />
                        <path d="M11.119 2.205a2 2 0 0 1 1.762 0l7.84 3.846A.5.5 0 0 1 20.5 7h-17a.5.5 0 0 1-.22-.949z" />
                        <path d="M14 18v-7" />
                        <path d="M18 18v-7" />
                        <path d="M3 22h18" />
                        <path d="M6 18v-7" />
                      </svg>
                      Tax
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>Estimate the tax your banks took from foreign-currency payments, month by month.</li>
                      {' '}
                      <li>See the return date and a checklist, and download a one-page summary for your accountant.</li>
                      {' '}
                      <li>A calculator shows tax band by band for non-salaried individuals.</li>
                      {' '}
                    </ul>
                    {' '}
                    <p className="lp-tool__note">Estimates only. Not tax advice or a tax return.</p>
                    {' '}
                  </div>
                  {' '}
                </div>
                {' '}
                <div className="lp-panel__column">
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <circle cx="12" cy="12" r="10" />
                        <path d="m16 9-5.5 5.5L8 12" />
                      </svg>
                      Health Score
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>A score out of 100 with a grade, covering income consistency, profit margin, tax compliance, income growth and client diversity.</li>
                      {' '}
                      <li>
                        It shows where to start improving. Software calculates it, not AI. Its tax area checks what you have recorded, not whether you filed a return.
                      </li>
                      {' '}
                    </ul>
                    {' '}
                  </div>
                  {' '}
                  <div className="lp-tool">
                    {' '}
                    <h4 className="lp-tool__name">
                      <svg
                        className="lp-tool__icon"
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
                        <path d="M12 17V7" />
                        <path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8" />
                        <path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z" />
                      </svg>
                      Income Statement
                    </h4>
                    {' '}
                    <ul className="lp-tool__list">
                      {' '}
                      <li>
                        A Statement of Income PDF in USD and PKR, for when a bank, visa office or PSEB asks about your income. Add your CNIC or NTN if you choose.
                      </li>
                      {' '}
                    </ul>
                    {' '}
                    <p className="lp-tool__note">You declare it yourself. LanceraOS doesn’t verify it, and an office may refuse it.</p>
                    {' '}
                  </div>
                  {' '}
                </div>
                {' '}
              </div>
              {' '}
            </div>
            {' '}
          </div>
          {' '}
        </div>
        {' '}
        <div className="lp-across">
          {' '}
          <h3 className="lp-across__title">
            {'Across '}
            <svg className="lp-wordmark" viewBox="94.32 50.28 139.44 20.45" fill="none" aria-hidden="true" focusable="false">
              <path
                d="M96.88 68.036H109.744V70.468H94.32V50.532H96.88V68.036ZM137.131 70.468V63.236C137.131 61.7 136.811 60.452 136.171 59.492C135.531 58.532 134.389 58.0947 132.747 58.18C131.488 58.2653 130.197 58.9693 128.875 60.292C128.533 60.612 127.797 61.4547 126.667 62.82C125.28 64.5053 124.245 65.7107 123.563 66.436V70.468H121.003V68.676C120.661 69.0173 120.032 69.4547 119.115 69.988C118.197 70.5 117.141 70.7347 115.947 70.692C114.368 70.6493 113.077 70.2547 112.075 69.508C111.093 68.74 110.581 67.6627 110.539 66.276C110.496 64.7187 111.04 63.4813 112.171 62.564C113.301 61.6467 114.869 61.188 116.875 61.188H120.971C120.971 60.1213 120.651 59.396 120.011 59.012C119.392 58.6067 118.496 58.404 117.323 58.404H112.459V55.972H117.195C119.328 55.972 120.885 56.3773 121.867 57.188C122.869 57.9987 123.424 59.3 123.531 61.092V61.572L121.003 64.42V63.62H116.875C115.744 63.62 114.859 63.8227 114.219 64.228C113.6 64.6333 113.28 65.1987 113.259 65.924C113.237 66.6067 113.44 67.1507 113.867 67.556C114.315 67.94 114.923 68.164 115.691 68.228C116.501 68.3133 117.376 68.1107 118.315 67.62C119.253 67.108 120.149 66.4147 121.003 65.54C122.219 64.3027 123.605 62.692 125.163 60.708C125.291 60.5373 125.365 60.4413 125.387 60.42V55.972H127.947V57.796C129.333 56.4947 130.933 55.812 132.747 55.748C135.136 55.6627 136.885 56.324 137.995 57.732C139.125 59.14 139.691 60.9747 139.691 63.236V70.468H137.131ZM125.387 65.636L128.043 62.404L127.947 70.468H125.387V65.636ZM159.377 69.956C158.353 69.444 157.489 68.7507 156.785 67.876C156.785 67.876 156.294 68.1533 155.313 68.708C154.353 69.2413 153.244 69.7213 151.985 70.148C150.748 70.5533 149.553 70.7453 148.401 70.724C147.057 70.6813 145.809 70.3293 144.657 69.668C143.526 68.9853 142.62 68.0787 141.937 66.948C141.276 65.8173 140.945 64.58 140.945 63.236C140.945 61.892 141.276 60.644 141.937 59.492C142.62 58.34 143.526 57.4333 144.657 56.772C145.809 56.1107 147.057 55.78 148.401 55.78C149.766 55.78 151.025 56.1213 152.177 56.804C153.329 57.4653 154.236 58.3613 154.897 59.492L152.625 60.964C152.22 60.196 151.633 59.588 150.865 59.14C150.118 58.6707 149.297 58.436 148.401 58.436C147.078 58.436 145.948 58.9053 145.009 59.844C144.07 60.7827 143.601 61.9133 143.601 63.236C143.601 64.58 144.038 65.7107 144.913 66.628C145.809 67.5453 147.014 68.0573 148.529 68.164C149.852 68.2493 151.153 68.0253 152.433 67.492C153.713 66.9373 155.43 66.0733 157.585 64.9C157.798 64.7933 157.948 64.708 158.033 64.644C159.804 63.7053 161.596 62.6813 163.409 61.572C165.222 60.4627 166.129 59.908 166.129 59.908C165.169 58.9267 164.017 58.436 162.673 58.436C161.35 58.436 160.22 58.9053 159.281 59.844C158.342 60.7827 157.873 61.9133 157.873 63.236C157.873 63.4067 157.884 63.5773 157.905 63.748L155.409 64.996C155.345 64.804 155.302 64.612 155.281 64.42C155.217 64.036 155.185 63.6413 155.185 63.236C155.185 61.892 155.516 60.644 156.177 59.492C156.86 58.34 157.766 57.4333 158.897 56.772C160.049 56.1107 161.308 55.78 162.673 55.78C164.444 55.78 166.033 56.3773 167.441 57.572C167.889 57.956 168.284 58.3827 168.625 58.852C168.988 59.3 169.265 59.716 169.457 60.1C169.649 60.4627 169.745 60.644 169.745 60.644L159.249 66.628C160.188 67.5667 161.329 68.036 162.673 68.036C163.569 68.036 164.39 67.812 165.137 67.364C165.884 66.8947 166.46 66.2867 166.865 65.54L169.137 66.98C168.476 68.1107 167.569 69.0173 166.417 69.7C165.265 70.3827 164.017 70.724 162.673 70.724C161.5 70.724 160.401 70.468 159.377 69.956ZM182.368 57.988L180.544 59.908C179.904 58.7347 178.986 58.1587 177.792 58.18C176.682 58.2013 175.701 58.724 174.848 59.748C174.016 60.7507 173.6 61.7213 173.6 62.66L173.567 70.468H171.007V55.972H173.6V57.796C174.197 57.1773 174.773 56.6973 175.327 56.356C175.904 55.9933 176.607 55.7907 177.439 55.748C179.509 55.5773 181.152 56.324 182.368 57.988ZM183.646 55.972H188.382C190.644 55.972 192.265 56.4307 193.246 57.348C194.249 58.2653 194.75 59.7587 194.75 61.828V70.468H192.19V68.676C192.169 68.6973 192.148 68.7187 192.126 68.74C191.593 69.316 191.049 69.7747 190.494 70.116C189.94 70.436 189.14 70.628 188.094 70.692C186.26 70.82 184.745 70.5 183.55 69.732C182.377 68.964 181.769 67.812 181.726 66.276C181.684 64.7187 182.228 63.492 183.358 62.596C184.489 61.6787 186.057 61.22 188.062 61.22H192.158C192.158 60.132 191.838 59.396 191.198 59.012C190.58 58.6067 189.684 58.404 188.51 58.404H183.646V55.972ZM192.19 63.62H188.062C186.932 63.62 186.046 63.8333 185.406 64.26C184.788 64.6653 184.468 65.22 184.446 65.924C184.404 66.82 184.745 67.46 185.47 67.844C186.196 68.228 187.124 68.3347 188.254 68.164C188.98 68.0573 189.63 67.8013 190.206 67.396C190.782 66.9693 191.252 66.5213 191.614 66.052C191.998 65.5827 192.19 65.348 192.19 65.348V63.62ZM200.503 51.652C202.081 50.7347 203.799 50.276 205.655 50.276C207.489 50.276 209.185 50.7347 210.743 51.652C212.3 52.5693 213.537 53.8067 214.454 55.364C215.372 56.9213 215.831 58.628 215.831 60.484C215.831 62.3187 215.372 64.0253 214.454 65.604C213.537 67.1613 212.3 68.3987 210.743 69.316C209.185 70.2333 207.489 70.692 205.655 70.692C203.799 70.692 202.081 70.2333 200.503 69.316C198.945 68.3987 197.708 67.1613 196.79 65.604C195.873 64.0253 195.414 62.3187 195.414 60.484C195.414 58.628 195.873 56.9213 196.79 55.364C197.708 53.8067 198.945 52.5693 200.503 51.652ZM209.398 53.988C208.246 53.3053 206.999 52.964 205.655 52.964C204.289 52.964 203.031 53.3053 201.879 53.988C200.727 54.6493 199.809 55.556 199.127 56.708C198.465 57.86 198.134 59.1187 198.134 60.484C198.134 61.8493 198.465 63.108 199.127 64.26C199.809 65.3907 200.727 66.2973 201.879 66.98C203.031 67.6413 204.289 67.972 205.655 67.972C206.999 67.972 208.246 67.6413 209.398 66.98C210.55 66.2973 211.457 65.3907 212.118 64.26C212.801 63.108 213.143 61.8493 213.143 60.484C213.143 59.1187 212.801 57.86 212.118 56.708C211.457 55.556 210.55 54.6493 209.398 53.988ZM200.503 51.652C202.081 50.7347 203.799 50.276 205.655 50.276C207.489 50.276 209.185 50.7347 210.743 51.652C212.3 52.5693 213.537 53.8067 214.454 55.364C215.372 56.9213 215.831 58.628 215.831 60.484C215.831 62.3187 215.372 64.0253 214.454 65.604C213.537 67.1613 212.3 68.3987 210.743 69.316C209.185 70.2333 207.489 70.692 205.655 70.692C203.799 70.692 202.081 70.2333 200.503 69.316C198.945 68.3987 197.708 67.1613 196.79 65.604C195.873 64.0253 195.414 62.3187 195.414 60.484C195.414 58.628 195.873 56.9213 196.79 55.364C197.708 53.8067 198.945 52.5693 200.503 51.652ZM209.398 53.988C208.246 53.3053 206.999 52.964 205.655 52.964C204.289 52.964 203.031 53.3053 201.879 53.988C200.727 54.6493 199.809 55.556 199.127 56.708C198.465 57.86 198.134 59.1187 198.134 60.484C198.134 61.8493 198.465 63.108 199.127 64.26C199.809 65.3907 200.727 66.2973 201.879 66.98C203.031 67.6413 204.289 67.972 205.655 67.972C206.999 67.972 208.246 67.6413 209.398 66.98C210.55 66.2973 211.457 65.3907 212.118 64.26C212.801 63.108 213.143 61.8493 213.143 60.484C213.143 59.1187 212.801 57.86 212.118 56.708C211.457 55.556 210.55 54.6493 209.398 53.988ZM230.109 67.46C230.813 67.0547 231.133 66.3613 231.069 65.38C231.026 64.356 230.482 63.5987 229.437 63.108C228.413 62.596 226.834 62.0733 224.701 61.54C222.973 61.1133 221.565 60.708 220.477 60.324C219.41 59.9187 218.482 59.3427 217.693 58.596C216.925 57.828 216.509 56.8467 216.445 55.652C216.381 54.3507 216.808 53.1773 217.725 52.132C218.642 51.0653 220.2 50.532 222.397 50.532H232.765V52.964H222.365C221.448 52.964 220.658 53.1773 219.997 53.604C219.336 54.0307 219.048 54.7027 219.133 55.62C219.197 56.4947 219.698 57.1453 220.637 57.572C221.597 57.9773 223.058 58.404 225.021 58.852C226.856 59.2787 228.338 59.6947 229.469 60.1C230.621 60.5053 231.613 61.1347 232.445 61.988C233.277 62.82 233.714 63.94 233.757 65.348C233.778 66.6493 233.341 67.8333 232.445 68.9C231.549 69.9453 230.002 70.468 227.805 70.468H216.765V68.036H227.613C228.594 68.036 229.426 67.844 230.109 67.46Z"
                fill="white"
              />
            </svg>
            <span className="lp-visually-hidden">LanceraOS</span>
          </h3>
          {' '}
          <ul className="lp-across__list">
            {' '}
            <li className="lp-across__item">
              {' '}
              <svg
                className="lp-across__icon"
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
                <rect width="7" height="9" x="3" y="3" rx="1" />
                <rect width="7" height="5" x="14" y="3" rx="1" />
                <rect width="7" height="9" x="14" y="12" rx="1" />
                <rect width="7" height="5" x="3" y="16" rx="1" />
              </svg>
              {' '}
              <h4 className="lp-across__name">Dashboard</h4>
              {' '}
              <p className="lp-across__text">Money outstanding, overdue and paid this month, what needs attention, an income chart and rupee exchange rates.</p>
              {' '}
            </li>
            {' '}
            <li className="lp-across__item">
              {' '}
              <svg
                className="lp-across__icon"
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
                <path d="M10.268 21a2 2 0 0 0 3.464 0" />
                <path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326" />
              </svg>
              {' '}
              <h4 className="lp-across__name">Notifications</h4>
              {' '}
              <p className="lp-across__text">A live bell, plus email notices you choose.</p>
              {' '}
            </li>
            {' '}
            <li className="lp-across__item">
              {' '}
              <svg
                className="lp-across__icon"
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
                <path d="M12 2v2" />
                <path d="M14.837 16.385a6 6 0 1 1-7.223-7.222c.624-.147.97.66.715 1.248a4 4 0 0 0 5.26 5.259c.589-.255 1.396.09 1.248.715" />
                <path d="M16 12a4 4 0 0 0-4-4" />
                <path d="m19 5-1.256 1.256" />
                <path d="M20 12h2" />
              </svg>
              {' '}
              <h4 className="lp-across__name">Light and dark</h4>
              {' '}
              <p className="lp-across__text">Use whichever theme you prefer.</p>
              {' '}
            </li>
            {' '}
            <li className="lp-across__item">
              {' '}
              <svg
                className="lp-across__icon"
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
                <circle cx="12" cy="12" r="10" />
                <path d="M9 9.5a3 2.5 0 016 0c0 2-2 2-3 3.5" />
                <path d="M12 17h.01" />
              </svg>
              {' '}
              <h4 className="lp-across__name">Built-in help</h4>
              {' '}
              <p className="lp-across__text">Searchable guides inside the app.</p>
              {' '}
            </li>
            {' '}
          </ul>
          {' '}
        </div>
        {' '}
      </div>
      {' '}
    </section>
  )
}
