// frontend/src/pages/landing/LandingPage.jsx
//
// The public landing page at "/", ported 1:1 from the original static HTML, CSS and JavaScript (DESIGN.md, "Landing page").
// Lazy-loaded by components/RootRoute.jsx, so people using the app never download it.
//
// The markup is static and the behaviour is the original scripts, run as hooks on the page element. LandingView has no state
// and no context and takes one stable ref, so React never renders it again and never overwrites what those scripts set.
import { memo, useRef } from 'react'
import { preload } from 'react-dom'
import { useNavigationType } from 'react-router-dom'

import './fonts/dm-sans.css'
import './landing.css'
import heroBackground from './assets/hero-bg.png'
import useFeatureTabs from './hooks/useFeatureTabs'
import useGlassCards from './hooks/useGlassCards'
import useHubLight from './hooks/useHubLight'
import useLandingDocument from './hooks/useLandingDocument'
import useMobileMenu from './hooks/useMobileMenu'
import useScrollPosition from './hooks/useScrollPosition'
import useServicesStrip from './hooks/useServicesStrip'
import useSmoothAnchors from './hooks/useSmoothAnchors'
import Connects from './sections/Connects'
import Faq from './sections/Faq'
import Features from './sections/Features'
import FinalCta from './sections/FinalCta'
import Footer from './sections/Footer'
import Header from './sections/Header'
import Hero from './sections/Hero'
import How from './sections/How'
import ServicesStrip from './sections/ServicesStrip'
import Why from './sections/Why'

const LandingView = memo(function LandingView({ rootRef }) {
  useLandingDocument()
  // Same order as the original script.
  useMobileMenu(rootRef)
  useSmoothAnchors(rootRef)
  useServicesStrip(rootRef)
  useFeatureTabs(rootRef)
  useHubLight(rootRef)
  useGlassCards(rootRef)

  // The {' '} between elements is the space the original HTML had there.
  return (
    <div className="lp-page" ref={rootRef}>
      {' '}
      <Header />
      {' '}
      <main>
        {' '}
        <Hero />
        {' '}
        {' '}
        <ServicesStrip />
        {' '}
        {' '}
        <Features />
        {' '}
        {' '}
        <Connects />
        {' '}
        {' '}
        <Why />
        {' '}
        <How />
        {' '}
        {' '}
        <Faq />
        {' '}
        {' '}
        <FinalCta />
        {' '}
      </main>
      {' '}
      <Footer />
      {' '}
    </div>
  )
})

export default function LandingPage() {
  const rootRef = useRef(null)
  useScrollPosition(rootRef, useNavigationType())

  preload(heroBackground, { as: 'image', type: 'image/png', fetchPriority: 'high' })

  return (
    <>
      {/* Only correct for "/", so they live here and leave with the page. The rest of the head is in index.html. */}
      <link rel="canonical" href="https://lanceraos.com/" />
      <meta property="og:url" content="https://lanceraos.com/" />
      <meta name="theme-color" content="#060314" />
      <LandingView rootRef={rootRef} />
    </>
  )
}
