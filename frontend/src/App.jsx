// src/App.jsx
import { useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import useAuthStore from '@/store/authStore'
import PrivateRoute from '@/components/PrivateRoute'
import PublicRoute from '@/components/PublicRoute'
import RootRoute from '@/components/RootRoute'
import AppShell from '@/components/AppShell'
import useAuthInitRetry from '@/hooks/useAuthInitRetry'

import Login from '@/pages/Login'
import Register from '@/pages/Register'
import ForgotPassword from '@/pages/ForgotPassword'
import ResetPassword from '@/pages/ResetPassword'
import VerifyEmail from '@/pages/VerifyEmail'
import EmailVerificationPending from '@/pages/EmailVerificationPending'
import TwoFAVerify from '@/pages/TwoFAVerify'
import ChangeEmail from '@/pages/ChangeEmail'
import ActivateEmail from '@/pages/ActivateEmail'
import AddPassword from '@/pages/AddPassword'
import DeletionReview from '@/pages/DeletionReview'
import Settings from '@/pages/Settings'
import Profile from '@/pages/Profile'
import Dashboard from '@/pages/Dashboard'
import Clients from '@/pages/Clients'
import Expenses from '@/pages/Expenses'
import ProfitAndLoss from '@/pages/ProfitAndLoss'
import IncomeStatement from '@/pages/IncomeStatement'
import HealthScore from '@/pages/HealthScore'
import Tax from '@/pages/Tax'
import Help from '@/pages/Help'
import Payments from '@/pages/Payments'
import Invoices from '@/pages/Invoices'
import InvoiceAnalytics from '@/pages/InvoiceAnalytics'
import TemplateGallery from '@/pages/TemplateGallery'
import Proposals from '@/pages/Proposals'
import ProposalNew from '@/pages/ProposalNew'
import ProposalEditor from '@/pages/ProposalEditor'
import Onboarding from '@/pages/Onboarding'
import PrivacyPolicy from '@/pages/PrivacyPolicy'
import TermsOfService from '@/pages/TermsOfService'
import ClientPortal from '@/pages/portal/ClientPortal'
import PortalMyDetails from '@/pages/portal/PortalMyDetails'
import PortalEnter from '@/pages/portal/PortalEnter'
import PortalShell from '@/pages/portal/PortalShell'
import PortalOverview from '@/pages/portal/PortalOverview'
import PortalPayments from '@/pages/portal/PortalPayments'
import PortalThemeRoot from '@/pages/portal/PortalThemeRoot'
import InvoiceView from '@/pages/InvoiceView'
import PaymentDetails from '@/pages/PaymentDetails'
import ProposalPublic from '@/pages/ProposalPublic'
import Contracts from '@/pages/Contracts'
import ContractNew from '@/pages/ContractNew'
import ContractEditor from '@/pages/ContractEditor'
import ContractPublic from '@/pages/ContractPublic'
import InvoicePreviewPdf from '@/pages/InvoicePreviewPdf'

export default function App() {
  const initialize = useAuthStore((s) => s.initialize)

  useEffect(() => {
    initialize()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // If the first session check could not reach the server, retry when the
  // browser comes back online / the tab is visible again.
  useAuthInitRetry()

  return (
    <BrowserRouter>
      <Routes>
        {/* Public — redirect away if already logged in */}
        <Route path="/login" element={<PublicRoute><Login /></PublicRoute>} />
        <Route path="/register" element={<PublicRoute><Register /></PublicRoute>} />

        {/* Stateless action-link flows — work regardless of auth state,
            since the person may or may not be logged in on this device
            when they click the email link. */}
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password/:uid/:token" element={<ResetPassword />} />
        <Route path="/verify-email/:uid/:token" element={<VerifyEmail />} />
        <Route path="/verify-email-pending" element={<EmailVerificationPending />} />
        <Route path="/2fa-verify" element={<TwoFAVerify />} />
        <Route path="/change-email/:ecr_uid/:token" element={<ChangeEmail />} />
        <Route path="/activate-email/:ecr_uid/:token" element={<ActivateEmail />} />
        <Route path="/add-password/:uidb64/:token" element={<AddPassword />} />

        {/* Legal pages — auth-state-agnostic like the routes above: an
            authenticated user shouldn't be redirected away from viewing
            these (e.g. opened from the registration form's checkbox), and
            they need no session either. */}
        <Route path="/privacy" element={<PrivacyPolicy />} />
        <Route path="/terms" element={<TermsOfService />} />

        {/* Shell-less standalone flow — deliberately not wrapped in
            AppShell or a route guard (see DeletionReview.jsx). */}
        <Route path="/account/deletion-review" element={<DeletionReview />} />

        {/* Client Portal (Step 12) — its own auth entirely (a portal-
            session cookie, apps.clients.cookies), unrelated to
            useAuthStore/PrivateRoute, so none of these routes are
            wrapped in either.
            Client Portal Redesign, Phase 2: /portal is now a real
            layout route — PortalShell.jsx owns the header/nav/footer
            frame and fetches GET /api/invoices/portal/overview/ once,
            with PortalOverview (index) and ClientPortal (Invoices,
            relocated from being the top-level /portal page itself)
            rendering inside it via <Outlet/>. /portal/enter/:token
            stays a sibling, outside the shell — it has no session yet
            to fetch an Overview with.
            Phase 3 adds PortalPayments (Payments) as a third child —
            it fetches its own GET /api/invoices/portal/payments/
            endpoint directly (a genuinely different response than the
            shell's own Overview fetch), not sourced from the shell.
            Phase 3.5 wraps BOTH /portal and /portal/enter/:token in a
            shared PortalThemeRoot layout route — the portal's own
            dark/light theme scope (data-portal-theme + portalTheme.css's
            --portal-* custom properties), deliberately isolated from
            theme.css/[data-theme] so it can never couple to the
            freelancer's own app-wide theme toggle. Nested under one
            react-router layout route (not two independent providers) so
            both top-level portal routes share the exact same live theme
            state/context, the same nested-route/<Outlet/> composition
            PortalShell.jsx already established for the identical reason
            in Phase 2. Phase 4 adds PortalMyDetails (My Details) as a
            fourth child, fetching its own GET /api/clients/portal/details/
            endpoint directly, the same "own fetch, own loading/error
            state" shape PortalPayments already established. */}
        <Route element={<PortalThemeRoot />}>
          <Route path="/portal" element={<PortalShell />}>
            <Route index element={<PortalOverview />} />
            <Route path="invoices" element={<ClientPortal />} />
            <Route path="payments" element={<PortalPayments />} />
            {/* Phase 4 — My Details, the 4th real nav item */}
            <Route path="details" element={<PortalMyDetails />} />
          </Route>
          <Route path="/portal/enter/:token" element={<PortalEnter />} />
        </Route>

        {/* The individual invoice VIEW — REWORKED (real frontend-domain
            invoice view page, see DECISIONS.md): now a real React route
            after all, superseding the earlier "non-SPA-navigation
            exception" this comment used to describe. Public/shell-less
            like the routes above (Invoice.portal_view_url now points
            here instead of the raw backend host) — InvoiceView.jsx is a
            thin wrapper that fetches the SAME backend-rendered HTML and
            displays it, never a second reimplementation of the invoice
            layout; see that file's own comment. */}
        <Route path="/invoice/:token" element={<InvoiceView />} />

        {/* The public payment-details page — where an invoice's QR code
            and "Pay online" link land (Invoice.payment_page_url,
            21 September 2026). Sibling of the document view above, same
            public/shell-less convention; reads the freelancer's CURRENT
            payment methods and has no view-tracking side effects — see
            PaymentDetails.jsx's own header comment. */}
        <Route path="/invoice/:token/pay" element={<PaymentDetails />} />

        {/* The client's proposal page (Proposals frontend part B) — public,
            shell-less and outside every guard: the token in the URL is the
            credential. It uses the bare publicApi instance, never the shared
            one (see ProposalPublic.jsx and lib/api.js). */}
        <Route path="/proposal/:token" element={<ProposalPublic />} />

        {/* The client's contract page (Contracts frontend, Prompt 23) — public, shell-less and outside every guard, exactly
            like /proposal/:token: the token in the URL is the credential, and the page talks to the backend only through
            the bare publicApi instance (see ContractPublic.jsx and usePublicContract.js). */}
        <Route path="/contract/:token" element={<ContractPublic />} />

        {/* Private — require an active session */}
        {/* NewInvoiceWizard.jsx's "Preview PDF" action — real bug fix,
            see InvoicePreviewPdf.jsx's own header comment and
            DECISIONS.md: used to navigate a new tab directly to the raw
            backend host, the freelancer's own version of the exact
            backend-host-leak problem InvoiceView.jsx above already fixed
            for clients. Private (this is the freelancer's own
            authenticated /invoices/<id>/pdf/ live-render, not a public
            token-authenticated route), shell-less (a document preview,
            same convention InvoiceView.jsx uses). */}
        <Route
          path="/invoices/:id/preview-pdf"
          element={<PrivateRoute><InvoicePreviewPdf /></PrivateRoute>}
        />
        {/* Onboarding is deliberately NOT wrapped in AppShell — it's a
            continuation of the signup journey, not a page within the
            app itself (see PrivateRoute.jsx for the redirect that sends
            people here until onboarding_completed is true). */}
        <Route
          path="/onboarding"
          element={<PrivateRoute><Onboarding /></PrivateRoute>}
        />
        <Route
          path="/profile"
          element={<PrivateRoute><AppShell><Profile /></AppShell></PrivateRoute>}
        />
        <Route
          path="/settings"
          element={<PrivateRoute><AppShell><Settings /></AppShell></PrivateRoute>}
        />
        {/* Module 9 — the signed-in home. `/` and PublicRoute both send a signed-in person here. */}
        <Route
          path="/dashboard"
          element={<PrivateRoute><AppShell><Dashboard /></AppShell></PrivateRoute>}
        />
        <Route
          path="/clients"
          element={<PrivateRoute><AppShell><Clients /></AppShell></PrivateRoute>}
        />
        <Route
          path="/payments"
          element={<PrivateRoute><AppShell><Payments /></AppShell></PrivateRoute>}
        />
        <Route
          path="/expenses"
          element={<PrivateRoute><AppShell><Expenses /></AppShell></PrivateRoute>}
        />
        <Route
          path="/pnl"
          element={<PrivateRoute><AppShell><ProfitAndLoss /></AppShell></PrivateRoute>}
        />
        <Route
          path="/income-certificate"
          element={<PrivateRoute><AppShell><IncomeStatement /></AppShell></PrivateRoute>}
        />
        <Route
          path="/health"
          element={<PrivateRoute><AppShell><HealthScore /></AppShell></PrivateRoute>}
        />
        <Route
          path="/tax"
          element={<PrivateRoute><AppShell><Tax /></AppShell></PrivateRoute>}
        />
        {/* Module 10 — Help (Prompt 26). ONE route with an optional slug, so Help stays mounted when a guide opens and
            Back returns to the typed search or the answer on screen. It has no sidebar item: the profile menu opens it. */}
        <Route
          path="/help/:slug?"
          element={<PrivateRoute><AppShell><Help /></AppShell></PrivateRoute>}
        />
        <Route
          path="/invoices"
          element={<PrivateRoute><AppShell><Invoices /></AppShell></PrivateRoute>}
        />
        <Route
          path="/invoices/templates"
          element={<PrivateRoute><AppShell><TemplateGallery /></AppShell></PrivateRoute>}
        />
        {/* Template Gallery Foundation (13 September 2026) — /invoices/designs
            is the old route name (residue from the free-canvas era); a
            real redirect keeps existing bookmarks and any stray in-app
            link working rather than 404ing. */}
        <Route path="/invoices/designs" element={<Navigate to="/invoices/templates" replace />} />
        <Route
          path="/invoices/analytics"
          element={<PrivateRoute><AppShell><InvoiceAnalytics /></AppShell></PrivateRoute>}
        />

        {/* Proposals (03 November 2026, frontend part A) — routed pages, not a
            slide-in panel: a proposal is a long document (DECISIONS.md D1).
            /proposals/new must stay before /proposals/:id so "new" is never
            read as an id. */}
        <Route
          path="/proposals"
          element={<PrivateRoute><AppShell><Proposals /></AppShell></PrivateRoute>}
        />
        <Route
          path="/proposals/new"
          element={<PrivateRoute><AppShell><ProposalNew /></AppShell></PrivateRoute>}
        />
        <Route
          path="/proposals/:id"
          element={<PrivateRoute><AppShell><ProposalEditor /></AppShell></PrivateRoute>}
        />

        {/* Contracts (Prompt 23) — routed pages, like Proposals. /contracts/new must stay before /contracts/:id so "new" is
            never read as an id (and ContractEditor refuses anything that is not a UUID without a request). */}
        <Route
          path="/contracts"
          element={<PrivateRoute><AppShell><Contracts /></AppShell></PrivateRoute>}
        />
        <Route
          path="/contracts/new"
          element={<PrivateRoute><AppShell><ContractNew /></AppShell></PrivateRoute>}
        />
        <Route
          path="/contracts/:id"
          element={<PrivateRoute><AppShell><ContractEditor /></AppShell></PrivateRoute>}
        />

        {/* The root is the public landing page; a signed-in person is sent on to the Dashboard (RootRoute.jsx). */}
        <Route path="/" element={<RootRoute />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}