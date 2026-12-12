// frontend/src/pages/landing/sections/FinalCta.jsx
// Static markup, ported 1:1 from the original landing page. The copy is final: never edit any text here.
import { Link } from 'react-router-dom'

export default function FinalCta() {
  return (
    <section className="lp-final" aria-labelledby="lp-final-title">
      {' '}
      <svg className="lp-final__grid" viewBox="0 0 1440 504" preserveAspectRatio="none" aria-hidden="true" focusable="false">
        <defs>
          <filter
            id="lp-final-blur"
            x="-170.6"
            y="-33.6"
            width="1781.2"
            height="571.2"
            filterUnits="userSpaceOnUse"
            colorInterpolationFilters="sRGB"
          >
            <feGaussianBlur stdDeviation="85.3" />
          </filter>
          <mask id="lp-final-lines" maskUnits="userSpaceOnUse" x="0" y="0" width="1440" height="504">
            <path
              d="M0 0V504M130.909 0V504M261.818 0V504M392.727 0V504M523.636 0V504M654.545 0V504M785.454 0V504M916.364 0V504M1047.27 0V504M1178.18 0V504M1309.09 0V504M1440 0V504M0 0H1440M0 126H1440M0 252H1440M0 378H1440M0 504H1440"
              stroke="#fff"
              strokeWidth="1"
              vectorEffect="non-scaling-stroke"
            />
          </mask>
        </defs>
        <g mask="url(#lp-final-lines)">
          <g filter="url(#lp-final-blur)">
            <path
              d="M1440 252C1440 315.513 1117.65 367 720 367C322.355 367 0 315.513 0 252C0 188.487 322.355 137 720 137C1117.65 137 1440 188.487 1440 252Z"
              fill="#7152F5"
            />
          </g>
        </g>
      </svg>
      {' '}
      <div className="lp-final__frame">
        {' '}
        <h2 className="lp-final__title" id="lp-final-title">
          {' '}
          <span className="lp-final__stroke" aria-hidden="true" data-text={"Ready to Simplify\nYour Freelancing?"} />
          {' '}
          <span className="lp-final__fill">
            <span>Ready to Simplify</span>
            {' '}
            <span>Your Freelancing?</span>
          </span>
          {' '}
        </h2>
        {' '}
        <div className="lp-final__pill">
          {' '}
          <Link className="lp-button lp-button--outline" to="/login" discover="none">Login</Link>
          {' '}
          <Link className="lp-button lp-button--solid" to="/register" discover="none">Get Started free</Link>
          {' '}
        </div>
        {' '}
        <p className="lp-final__note">LanceraOS is currently free to use.</p>
        {' '}
      </div>
      {' '}
    </section>
  )
}
