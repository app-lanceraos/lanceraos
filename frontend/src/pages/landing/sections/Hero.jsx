// frontend/src/pages/landing/sections/Hero.jsx
// Static markup, ported 1:1 from the original landing page. The copy is final: never edit any text here.
import { Link } from 'react-router-dom'

import heroDashboard from '../heroDashboard'
import heroModuleIcons from '../heroModuleIcons'
import heroPhone from '../heroPhone'

// A 1 x 1 transparent GIF, for the <source> that stops phones from downloading the desktop picture.
const EMPTY_PIXEL = 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=='

// The tilted phone's body is 26 flat-coloured copies of its outline, one behind the other (landing.css, ".lp-phone__slice").
const PHONE_SLICES = Array.from({ length: 26 }, (_, n) => n)

// The five modules beside the phone: the same words as the list above, in the same order.
const SHOWCASE_MODULES = [
  { label: 'Clients', icon: heroModuleIcons.clients },
  { label: 'Invoices', icon: heroModuleIcons.invoices },
  { label: 'Payments', icon: heroModuleIcons.payments },
  { label: 'Contracts', icon: heroModuleIcons.contracts },
  { label: 'Proposals', icon: heroModuleIcons.proposals },
]

export default function Hero() {
  return (
    <section className="lp-hero" aria-labelledby="lp-hero-title">
      {' '}
      <div className="lp-hero__inner">
        {' '}
        <div className="lp-hero__intro">
          {' '}
          <h1 className="lp-hero__title" id="lp-hero-title">
            {' '}
            <span className="lp-hero__line">
              {'Run Your '}
              <span className="lp-hero__accent">Freelance</span>
              {' Business'}
            </span>
            {' '}
            <span className="lp-hero__line">From one place.</span>
            {' '}
          </h1>
          {' '}
          <p className="lp-hero__lead">
            {' LanceraOS simplifies business management by bringing invoicing, client management, and financial tracking into one powerful platform. Spend less time managing operations and more time growing your business. '}
          </p>
          {' '}
        </div>
        {' '}
        <div className="lp-hero__cta-row">
          {' '}
          <div className="lp-hero__actions">
            {' '}
            <Link className="lp-button lp-button--solid" to="/register" discover="none">Get Started free</Link>
            {' '}
            <a className="lp-button lp-button--outline" href="#features">See features</a>
            {' '}
          </div>
          {' '}
          <svg
            className="lp-hero__chevrons"
            width="200"
            height="50"
            viewBox="1204 244 200 50"
            fill="none"
            aria-hidden="true"
            focusable="false"
          >
            <path d="M1229 244H1254L1229 269L1254 294H1229L1204 269L1229 244Z" />
            <path d="M1279 244H1304L1279 269L1304 294H1279L1254 269L1279 244Z" />
            <path d="M1329 244H1354L1329 269L1354 294H1329L1304 269L1329 244Z" />
            <path d="M1379 244H1404L1379 269L1404 294H1379L1354 269L1379 244Z" />
          </svg>
          {' '}
        </div>
        {' '}
        <ul className="lp-features" aria-label="What LanceraOS includes">
          {' '}
          <li className="lp-features__item">
            {' '}
            <span className="lp-features__icon">
              {' '}
              {heroModuleIcons.clients}
              {' '}
            </span>
            {' '}
            <span className="lp-features__label">Clients</span>
            {' '}
          </li>
          {' '}
          <li className="lp-features__item">
            {' '}
            <span className="lp-features__icon">
              {' '}
              {heroModuleIcons.invoices}
              {' '}
            </span>
            {' '}
            <span className="lp-features__label">Invoices</span>
            {' '}
          </li>
          {' '}
          <li className="lp-features__item">
            {' '}
            <span className="lp-features__icon">
              {' '}
              {heroModuleIcons.payments}
              {' '}
            </span>
            {' '}
            <span className="lp-features__label">Payments</span>
            {' '}
          </li>
          {' '}
          <li className="lp-features__item">
            {' '}
            <span className="lp-features__icon">
              {' '}
              {heroModuleIcons.contracts}
              {' '}
            </span>
            {' '}
            <span className="lp-features__label">Contracts</span>
            {' '}
          </li>
          {' '}
          <li className="lp-features__item">
            {' '}
            <span className="lp-features__icon">
              {' '}
              {heroModuleIcons.proposals}
              {' '}
            </span>
            {' '}
            <span className="lp-features__label">Proposals</span>
            {' '}
          </li>
          {' '}
        </ul>
        {' '}
        <div className="lp-device">
          {' '}
          <div className="lp-device__frame">
            {' '}
            <div className="lp-device__screen">
              {' '}
              {/* Phones hide this picture (they show the phone below), and a hidden <img> is still downloaded. The source
                  swaps in a one-pixel transparent picture at 720px and below, so a phone never fetches the 600 kB file. */}
              <picture>
                <source media="(max-width: 720px)" srcSet={EMPTY_PIXEL} />
                <img
                  className="lp-device__image"
                  src={heroDashboard.src}
                  width={heroDashboard.width}
                  height={heroDashboard.height}
                  fetchPriority="high"
                  alt={heroDashboard.alt}
                />
              </picture>
              {' '}
              <svg className="lp-device__notch" viewBox="624.29 543 193.02 32.173" aria-hidden="true" focusable="false">
                <path d="M624.29 542V543C633.541 543 641.04 550.202 641.04 559.087C641.04 567.971 648.538 575.173 657.789 575.173H783.806C793.056 575.173 800.555 567.971 800.555 559.087C800.555 550.202 808.054 543 817.304 543V542H624.29Z" />
              </svg>
              {' '}
            </div>
            {' '}
            <svg className="lp-device__camera" viewBox="704 535 32 17" aria-hidden="true" focusable="false">
              <circle cx="712.817" cy="543.54" r="7.1832" fill="#4E535C" stroke="#1F2229" strokeWidth="1.596" />
              <circle cx="731.174" cy="544.338" r="3.1925" fill="#20BA42" stroke="#002B07" strokeWidth="1.596" />
            </svg>
            {' '}
          </div>
          {' '}
        </div>
        {' '}
        {/* Tilted phone and the five modules. Shown on phones (720px and below) instead of the device above. Static: no state,
            no effects, nothing focusable. */}
        <div className="lp-showcase">
          <div className="lp-showcase__scene">
            <ul className="lp-showcase__words" aria-label="What LanceraOS includes">
              {SHOWCASE_MODULES.map(({ label, icon }, i) => (
                <li className="lp-showcase__item" style={{ '--i': i }} key={label}>
                  <span className="lp-showcase__icon">{icon}</span>
                  <span className="lp-showcase__label">{label}</span>
                </li>
              ))}
            </ul>
            <div className="lp-phone" role="img" aria-label={heroPhone.alt}>
              <span className="lp-phone__glow" aria-hidden="true" />
              {PHONE_SLICES.map((n) => (
                <i className="lp-phone__slice" style={{ '--n': n }} key={n} />
              ))}
              <span className="lp-phone__btn lp-phone__btn--power" aria-hidden="true" />
              <span className="lp-phone__btn lp-phone__btn--action" aria-hidden="true" />
              <span className="lp-phone__btn lp-phone__btn--up" aria-hidden="true" />
              <span className="lp-phone__btn lp-phone__btn--down" aria-hidden="true" />
              <div className="lp-phone__face">
                <div className="lp-phone__bezel">
                  <div className="lp-phone__screen">
                    <img
                      className="lp-phone__image"
                      src={heroPhone.src}
                      width={heroPhone.width}
                      height={heroPhone.height}
                      loading="lazy"
                      alt=""
                    />
                    <div className="lp-phone__status" aria-hidden="true">
                      <span className="lp-phone__time">9:41</span>
                      <span className="lp-phone__island">
                        <i />
                      </span>
                      <svg className="lp-phone__icons" viewBox="0 0 54 12" focusable="false">
                        <g fill="currentColor">
                          <rect x="0" y="7" width="3" height="5" rx="1" />
                          <rect x="5" y="5" width="3" height="7" rx="1" />
                          <rect x="10" y="2.5" width="3" height="9.5" rx="1" />
                          <rect x="15" y="0" width="3" height="12" rx="1" />
                        </g>
                        <path
                          d="M24.5 4.2a7.6 7.6 0 0 1 10 0M26.6 6.6a4.7 4.7 0 0 1 5.8 0"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.5"
                          strokeLinecap="round"
                        />
                        <circle cx="29.5" cy="9.4" r="1.3" fill="currentColor" />
                        <rect x="38.3" y="1.2" width="14.2" height="9.6" rx="2.6" fill="none" stroke="currentColor" strokeWidth="1.1" opacity=".55" />
                        <rect x="39.8" y="2.7" width="9.6" height="6.6" rx="1.4" fill="currentColor" />
                      </svg>
                    </div>
                    <span className="lp-phone__glare" aria-hidden="true" />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
        {' '}
      </div>
      {' '}
    </section>
  )
}
