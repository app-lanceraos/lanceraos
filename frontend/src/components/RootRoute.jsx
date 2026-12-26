// frontend/src/components/RootRoute.jsx
//
// "/": the landing page for a visitor who is not signed in; a signed-in person goes to the dashboard.
//
// The session check is a network call, so there is a moment when the answer is unknown. The backend sets a readable hint
// cookie next to the session cookies, and it decides what to show meanwhile: without it there is certainly no session, so the
// landing is drawn at once; with it, the app's loading screen holds until the check answers, so the landing never flashes by.
import { lazy, Suspense, useEffect, useLayoutEffect, useState } from 'react'
import { Navigate } from 'react-router-dom'

import ErrorBoundary from '@/components/ErrorBoundary'
import { LoadingScreen } from '@/components/PrivateRoute'
import { getCookie } from '@/lib/api'
import { APP_TITLE } from '@/lib/appTitle'
import useAuthStore from '@/store/authStore'

const LandingPage = lazy(() => import('@/pages/landing/LandingPage'))

export default function RootRoute() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const isInitializing = useAuthStore((s) => s.isInitializing)
  const initError = useAuthStore((s) => s.initError)
  const [mayBeSignedIn] = useState(() => Boolean(getCookie('lanceraos_has_session')))

  // initError means the server could not be reached, not "signed out": /dashboard shows the retry screen.
  const toDashboard = isAuthenticated || Boolean(initError)
  const waiting = isInitializing && mayBeSignedIn

  // index.html's title is the landing's (link previews read it), so set the app's own for someone on their way in.
  useLayoutEffect(() => {
    if (toDashboard || waiting) document.title = APP_TITLE
  }, [toDashboard, waiting])

  // Arriving here signed out is where an explicit sign-out ends (PrivateRoute sent the person here), so the "signing out" flag has
  // done its job: a later visit to a protected address goes to /login again, as it always did (FIX-1).
  useEffect(() => {
    if (!isAuthenticated && !isInitializing && useAuthStore.getState().signingOut) useAuthStore.setState({ signingOut: false })
  }, [isAuthenticated, isInitializing])

  if (toDashboard) return <Navigate to="/dashboard" replace />
  if (waiting) return <LoadingScreen />

  return (
    <ErrorBoundary>
      <Suspense fallback={<div style={{ minHeight: '100vh', background: '#060314' }} />}>
        <LandingPage />
      </Suspense>
    </ErrorBoundary>
  )
}
