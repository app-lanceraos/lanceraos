# Task: move the LanceraOS landing page (plain HTML) into the React app, exactly as it is

You are starting with no memory of this project. Everything you need is in this file and in the repository. Read this whole file before you touch anything.

Ali (the founder) is not a deployment specialist. Write your final report in plain, simple English, no jargon without a one-line explanation.

---

## 0. The three outcomes

1. **Exact copy.** The landing page that exists today as plain HTML, CSS and JavaScript is rebuilt inside the React app so that it looks the same and behaves the same, at every screen width, with the same keyboard behaviour, the same accessibility, the same text. "Close enough" is a failure. Section 7 says how you must prove it.
2. **`https://lanceraos.com/` shows this landing page** to visitors who are not signed in. Signed-in users keep today's behaviour (they go to the dashboard). Every link on the landing points to a real route in the app.
3. **The dashboard picture in the hero is easy to replace later.** Ali is redesigning the dashboard right now and will swap the picture himself once it is done. One file, one small module, written instructions, and a test that catches a wrong size.

---

## 1. Ground rules (non-negotiable)

- **Never run `git commit`, `git push`, `git stash`, `git reset`, `git checkout` (to discard changes), `git rebase`, or anything that changes git history or discards work.** Reading commands (`git status`, `git diff`, `git log`) are fine. Ali reviews and commits himself. Do not create or delete branches.
- **Read the real files before you change anything.** Do not rely on this file's description of the repo; this file was written without access to the repo. Where this file and the repo disagree, the repo is the truth about the app, and the original landing folder is the truth about the landing. Report every disagreement.
- **Root cause first, evidence always.** Do not report "done" or "looks the same". Report measurements: diffs, counts, test output, screenshots. If you could not verify something, say so plainly.
- **When you find a problem in one place, check every other place it could exist** (other routes, other links, other global styles, other tests) and fix or report them all.
- **Decisions stay decided.** Section 4 lists decisions already made. Do not re-argue them. If one turns out to be impossible, stop and report instead of choosing a different path silently.
- **If following this file would break a rule in `CLAUDE.md`, `DESIGN.md`, `STANDARDS.md` or `DECISIONS.md`, do not silently break the rule and do not silently skip this file.** Stop, explain the conflict, and propose the smallest documented exception (Section 6.12 already lists the exceptions Ali approved in principle).
- **Do not change the backend.** Do not touch DNS, Cloudflare, Vercel settings or Railway. If something outside the frontend needs changing, put it in the report.
- **Never change any text on the landing page.** Copy is final. In particular, never add any wording about a university, a demo, a final-year project, or "made by". Never add the sentence "LanceraOS is built and run by Ali Amir in Pakistan." anywhere. No pricing anywhere. The standalone word "LanceraOS" in headings and labels is the wordmark SVG and stays the wordmark SVG; it is never typed text there.
- **No emojis. No placeholders. No TODO comments.** If something needs building to be correct, build it.
- Do your verification work in a temporary folder outside the git repository (for example in the system temp directory). Do not add new dependencies to the project unless Section 6 says so.

---

## 2. Step 0: orient yourself and take a baseline (before any change)

1. **Find the repository root** (the folder with the backend and frontend folders and `.git`).
2. **Find the original landing folder.** Ali's folder is called `LanceraOS | Landing` and was dropped into the repository root. The `|` character may have been changed by the system, so do not rely on the exact name. Find the folder that contains `index.html`, `landing.css` and `landing.js`. **Always quote this path in shell commands (it contains spaces and may contain `|`).** This folder is the **reference**. **Never modify it, never move it, never delete it.** Ali removes it himself later.
3. **List its contents and check them against this inventory.** Report any difference.

   | File | Size (about) |
   |---|---|
   | `index.html` | 179 KB |
   | `landing.css` | 127 KB |
   | `landing.js` | 23 KB |
   | `dashboard.png` (hero picture, 2632 x 962) | 129 KB |
   | `hero-bg.png` | 235 KB |
   | `features-bg.png` | 468 KB |
   | `why-bg.png` | 93 KB |
   | `og-image.png` (1200 x 630, link preview) | 231 KB |
   | `favicon.ico`, `favicon.svg`, `apple-touch-icon.png` | small |
   | `fonts/` (`dm-sans.css`, two `.woff2` files, `OFL.txt`), if Ali added it | about 100 KB |

4. **Read these in the app, in full, before planning** (find them; names and locations may differ): `CLAUDE.md`, `DESIGN.md`, `STANDARDS.md`, `DECISIONS.md`, any architecture document; the router configuration; the app entry (`main.jsx`, `App.jsx` or similar); the auth store and anything that decides "signed in or not" and how that is first determined on page load (the app uses cookie-based auth with a silent refresh, so there is a moment when the answer is unknown); the authenticated shell (`AppShell` or similar) and what it mounts (WebSockets, data fetching, tooltips); `frontend/index.html`; `frontend/vercel.json` (including any `headers` such as a Content-Security-Policy); `frontend/public/` (existing icons, robots, sitemap); the global stylesheet(s) and theme provider; the `Brand` component; the legal pages and their tests (a drift test reads `frontend/index.html`, so your head changes must keep it passing or update it correctly); `package.json` scripts.
5. **Take a baseline.** Run the existing lint, test and build commands now, before any change. Record what passes and what already fails, so you can tell later what you broke and what was already broken. Record the production build's bundle sizes (the main chunk especially).
6. **Check the working tree is clean enough to review** (`git status`). If there are unrelated uncommitted changes, report them and keep your changes separable.

---

## 3. What the original landing is made of (so you know what must survive)

**Structure** (class prefix `lp-`, root element `<div class="lp-page">`):
`header.lp-header` (logo, main nav `aria-label="Main"`, hamburger menu at 1080px and below) → `main` with: `.lp-hero` (headline, the dashboard picture inside `.lp-device`), `.lp-services` (scrolling strip, pause button, faded edges), `#features .lp-tools` (three cards that act as tabs; panels `#lp-panel-win`, `#lp-panel-paid`, `#lp-panel-money`), `.lp-connects` ("How it connects": a hub with a moving light and its own pause button), `#about .lp-why`, `#how-it-works .lp-how` (glass cards painted by a canvas script), `#faq .lp-faq` (native `<details>`, 10 items), `.lp-final` (final call to action) → `footer.lp-footer` (footer nav, copyright line, five social icons).

**Facts about the markup:** 106 inline SVGs (logo mark, wordmark, icons, the hub and its lines, the social icons). There are no `style=""` attributes. One `<img>` (the dashboard picture, with `width="2632" height="962" fetchpriority="high"` and descriptive `alt` text). 46 `id` values, none duplicated. No `<noscript>`. One script, `landing.js`.

**The 38 links** (verify these against the real files yourself):

| Link target | Count | What it becomes in React |
|---|---|---|
| `#top` | 2 | stays an in-page link, same smooth-scroll behaviour |
| `#features` | 3 | same |
| `#about` | 2 | same |
| `#how-it-works` | 3 | same |
| `#faq` | 2 | same |
| `#lp-panel-win` (1), `#lp-panel-paid` (2), `#lp-panel-money` (2) | 5 | same (these select a Features tab) |
| `/login` | 3 | router `<Link>` to the real login route |
| `/register` | 6 | router `<Link>` to the real register route |
| `/privacy` | 2 | router `<Link>` to the real privacy route |
| `/terms` | 1 | router `<Link>` to the real terms route |
| `mailto:support@lanceraos.com` | 2 | unchanged |
| `mailto:privacy@lanceraos.com` | 2 | unchanged |
| Instagram `https://www.instagram.com/lanceraos/`, Facebook `https://www.facebook.com/app.lanceraos/`, Threads `https://www.threads.com/@lanceraos`, X `https://x.com/lanceraos`, TikTok `https://tiktok.com/@lanceraos` | 5 | unchanged, including `target="_blank"` and `rel="noopener noreferrer"` and the `aria-label` text |

**What `landing.js` does** (every item must behave identically after the move):

1. **Mobile menu** (1080px and below): button toggles `aria-expanded` and the `is-open` class; following any link in the menu closes it; **Escape** closes it and returns focus to the button; a click or focus outside the menu closes it. It listens on `document` (`keydown`, `click`, `focusin`) and on `matchMedia('(max-width: 1080px)')`.
2. **Smooth scrolling to sections** is a click handler on purpose. Do not turn it into CSS `scroll-behavior: smooth` (that breaks keyboard focus scrolling). It uses `window.scrollTo`, adds a history entry with `pushState` only when the hash differs, respects reduced motion (plain jump), and for `#top` moves focus to `.lp-page` using a temporary `tabindex="-1"`.
3. **Services strip**: pause and play button toggles an `is-paused` class.
4. **Features tabs**: without the script the three cards are plain links and every panel shows. With the script they become a proper tab list: roles and aria set at runtime, arrow keys and Space work, the tab's accessible name comes from the card's own text (there is deliberately no `aria-labelledby` on the tab; the panel is labelled by `<tab id>-title`), `aria-controls` is kept, and it adds `is-enhanced` to the tabs root. It also reacts to `hashchange` and to clicks on panel links (`#lp-panel-*`), so opening `/#lp-panel-paid` directly selects that tab.
5. **How it connects hub**: an IntersectionObserver starts the moving light when most of the picture is visible (`is-lit`), marks it `is-offscreen` when not visible, and the `.lp-hub__toggle` button pauses it. Reduced motion leaves it out.
6. **Glass cards painter** (about 340 lines): paints what shows through each glass card onto a canvas, using IntersectionObserver, ResizeObserver, `setTimeout` slices, `Path2D`, and reads a `data:` background image from computed style; adds `is-glass`. It must be idempotent and must clean up completely.

**CSS facts:** one file, `landing.css`, about 39 `@media` blocks. Everything is scoped to `.lp-` classes and the `.lp-page` root (design tokens are CSS custom properties on `.lp-page`; resets use `:where(.lp-page)` so they have almost no specificity). **The only global rule is a `body { margin: 0; background: #060314; }` block at the very top**, written for the standalone page; it must not reach the app. The font is DM Sans with `font-optical-sizing: auto` and letter-spacing `-0.04em`; the standalone page loaded it from Google Fonts as `DM+Sans:opsz,wght@9..40,300..800`. Four `data:` URLs are used in CSS. Backgrounds `hero-bg.png`, `features-bg.png`, `why-bg.png` are referenced from CSS.

**Accessibility results of the original (use as your yardstick, but measure the original yourself first):** axe-core finds 0 violations (tags wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa, best-practice) in default, menu-open, each tab, and phone states; roughly 46 keyboard stops on desktop and 40 at phone width, all with a visible focus ring; reduced motion works; contrast was fixed in four places on 2 December (Features header tint, hero feature labels, services strip text `#8466f2`, the How-it-works focus ring). **Do not "fix", "improve" or modernise any of this. Copy it.**

---

## 4. Decisions already made (do not re-argue)

1. **Approach: port the markup 1:1 into JSX and keep one scoped stylesheet.** Not a restyle into inline styles or Tailwind (too risky for exactness), and not serving the static HTML from `public/` (not part of the React app). The single stylesheet is a documented, disclosed exception to the app's "inline styles + CSS variables" rule. There is precedent in `DECISIONS.md` (the template editor stylesheet, 8 Sept 2026).
2. **Behaviour: port the logic from `landing.js` as it is, into React hooks that work on refs.** Do not rewrite tabs, menu, strip, hub or painter as React state. The landing root component must not re-render after mount (no state, no context at the root), so React never overwrites attributes and classes the scripts set. Use `useLayoutEffect` for anything that changes layout before the first paint (for example adding `is-enhanced`, setting tab roles) so there is no flash of the un-enhanced layout, and `useEffect` for observers and listeners.
3. **Every listener, observer, timer and class added on `document`, `window`, `body` or `html` must be removed on unmount.** The component must work under React StrictMode in development (effects run twice) with no duplicated listeners, no duplicated canvases, no leftover classes.
4. **SVGs stay verbatim** (the logo mark, wordmark, hub, icons, and the five social brand icons). Do not swap them for the app's `Brand` component or `lucide-react`. The brand icons (Instagram, Facebook, Threads, X, TikTok) are not in Lucide, so they are a documented exception to the "lucide-react only" rule.
5. **Fonts are self-hosted** (no Google Fonts request from the landing, so the privacy summary stays true). Use the variable DM Sans files with both the optical-size (`opsz` 9 to 40) and weight axes. Keep the family name `DM Sans`, unless the app already defines a different `DM Sans` face (see 6.4).
6. **Images stay PNG, same filenames.** (WebP would save about 75 percent of the hero weight but changes pixels; mention it in the report as a possible later step, do not do it.)
7. **`/` shows the landing page to visitors who are not signed in; signed-in users are sent to the dashboard exactly as today.**
8. **The landing lives outside the authenticated shell**, scrolls on the window (not inside an inner scroll container), and must not open WebSockets or fetch dashboard data for visitors. It is loaded lazily so app users never download its CSS, fonts or images.
9. **Head tags that social scrapers need go in the static `frontend/index.html`** (scrapers do not run JavaScript). Tags that are only correct for `/` are added by the landing component itself and removed on leave.

---

## 5. Where to put things (adapt names to the repo's conventions, and say what you chose)

```
frontend/src/pages/landing/
  LandingPage.jsx            the page (default export, lazy-loaded)
  sections/                  one component per section (Header, Hero, ServicesStrip, Features,
                             Connects, Why, How, Faq, FinalCta, Footer): static markup only
  hooks/                     useMobileMenu, useSmoothAnchors, useServicesStrip, useFeatureTabs,
                             useHubLight, useGlassCards  (ported from landing.js)
  landing.css                the stylesheet (see 6.3)
  heroDashboard.js           the one place that defines the hero picture (see 6.5)
  assets/                    dashboard.png, hero-bg.png, features-bg.png, why-bg.png
  fonts/                     DM Sans files and its @font-face stylesheet
```

Use the repo's own conventions if they differ (folder names, file naming, test locations). A small number of well-named files is better than one 4000-line component, but do not invent abstractions: sections are static markup, hooks are the old scripts.

---

## 6. The work, in order

### 6.1 Convert the markup

- Write a **conversion script** (kept outside the repo, in your temp folder) that turns `index.html`'s `<body>` content into JSX, so that no human copy-paste errors creep in. Then split the result into the section components.
- Conversion rules: `class` to `className`, `for` to `htmlFor`, `tabindex` to `tabIndex`, `stroke-width` to `strokeWidth`, and the same for every hyphenated SVG attribute (`clip-path`, `fill-rule`, `clip-rule`, `stroke-linecap`, `stroke-linejoin`, `stop-color`, `stop-opacity`, `gradientUnits`, `viewBox` stays, and so on); self-close void elements; remove HTML comments; escape `{`, `}` and `<` in text. Keep `id` values, `aria-*`, `role`, `hidden`, `focusable`, `fetchpriority` (React 19 accepts `fetchPriority`) exactly.
- **Whitespace trap.** HTML turns a newline plus indentation between two inline elements into one space. JSX deletes whitespace that contains a newline. Wherever the original relies on that space (inline links, spans, the separator dot between items), the JSX must produce the same text nodes. Your DOM comparison in Section 7 must include whitespace-only text nodes between inline elements, and you must fix every difference.
- Do not rename any class, id or aria attribute. Do not add wrapper elements. Do not remove any element. The rendered DOM of `.lp-page` must match the original after the original's script has run (after normalising only the differences listed in your deviations table).
- The original `index.html` has some attributes written by the build, not the script. Do not "clean up" markup you think is odd. If something looks like a bug, copy it and mention it in the report.

### 6.2 Port the behaviour

- One hook per feature, each taking the page root ref and querying inside it (never `document.querySelector` for landing elements; the root ref keeps the hooks safe if another page ever has the same class). Copy the logic line for line; change only what React forces (selectors scoped to the root, cleanup functions, `useLayoutEffect` placement).
- **Listeners on `document` or `window`** (menu keydown, click, focusin; smooth-anchor click; panel-link click; `hashchange`; the two `matchMedia` queries) must be added in an effect and removed in its cleanup, including the `matchMedia` change handlers.
- **The glass painter**: disconnect both observers, clear every pending timeout, and remove anything it added to the DOM on cleanup. Verify there is exactly one canvas per card after a StrictMode double-mount.
- **Deep links.** A browser jumps to `/#faq` on load, but in a React app the element does not exist yet when the browser tries. After mount, if `location.hash` points at an element in the landing, scroll to it the same way the original page would have landed (same final scroll position as the original loaded with that hash). `/#lp-panel-paid` must open the "Paid" tab. Test every hash in the links table.
- **Back and forward** must behave as in the original: click Features, URL becomes `/#features`; Back returns to `/`. Make sure React Router's idea of the location stays correct (if you keep using `history.pushState` directly, check that the router, scroll restoration and any `useLocation` consumers are not confused; if they are, use the router's own navigation with the same observable result).
- **Scroll position.** Arriving on `/` from another route must start at the top. Leaving `/` for `/login` and coming back with the Back button must not leave a stale scroll position that differs from the original page's behaviour. Check how the app's existing scroll handling (if any) interacts.

### 6.3 CSS

- Copy `landing.css` into the landing folder **unchanged except for the changes below**. Record every change in the deviations table.
- **Remove the top `body { ... }` block and its comment.** The app's own global styles already reset margins. Replace it with a rule that only applies while the landing is on screen, for example `body.lp-body { margin: 0; background: #060314; }`, and have `LandingPage` add `lp-body` to `document.body` (and to `document.documentElement` if the app paints its background there) in a layout effect and remove it on unmount. Goal: while the landing is open the page background and the overscroll area are `#060314`, and the moment the user leaves, the app's own theme (light or dark) is exactly as before. Check that a light-theme app user who then visits `/` sees no white edge, and that navigating away restores the app with no leftover dark background.
- **Global leakage, both directions.** (a) App global styles reaching into the landing: the landing resets are `:where(.lp-page)` (near-zero specificity), so a global rule such as `a { color: ... }`, `button { ... }`, `h1 { ... }`, `p { margin: ... }`, `img { ... }`, `* { box-sizing }`, `html { font-size }`, `body { line-height, color, font-family, overflow }` or `#root { height; overflow }` in the app's CSS may win. (b) Landing styles reaching into the app: none should, because everything is scoped, but verify by loading the landing, navigating to a few app pages, and checking nothing changed there. For (a), measure rather than guess: compare **computed styles** of the original and the React version for every element (Section 7). If the app leaks into the landing, prefer fixing it from the landing's side with the smallest change (for example raising the specificity of one reset, or one scoped override on `.lp-page`), verify it with the pixel diff, and list it in the deviations table. Do not edit the app's global styles unless the change is safe for every other page and you have proved it.
- **Inherited properties** to compare on `html`, `body` and `.lp-page` (original versus React): `font-family`, `font-size`, `line-height`, `color`, `-webkit-font-smoothing`, `text-rendering`, `color-scheme` (a dark `color-scheme` from the app would change scrollbar and form-control colours), `overflow`, `height`, `min-height`, `scroll-behavior`, `scrollbar-gutter`, `box-sizing`.
- **Cascade order.** Vite loads the landing's CSS with the lazy chunk, after the app's main CSS. Confirm that order holds in the production build (not only in dev), including when landing is the first page opened and when the user arrives from another route.
- Update the three image `url(...)` references to the new relative asset path. Vite will hash them; keep the filenames in source unchanged.

### 6.4 Fonts

- Use the landing folder's `fonts/` subfolder if it exists (`dm-sans.css` with two `@font-face` rules for latin and latin-ext, two `.woff2` files, and the licence `OFL.txt`). If it is missing, take the same two files from the npm package `@fontsource-variable/dm-sans` (version 5.3.0 or later, licence SIL OFL 1.1): `dm-sans-latin-opsz-normal.woff2` and `dm-sans-latin-ext-opsz-normal.woff2` (the `opsz` variants, not the `wght`-only ones). Install the package only in your temp folder to copy the files; do not add it to the project.
- The `@font-face` rules use `font-family: 'DM Sans'`, `font-weight: 100 1000`, `font-display: swap`, and `unicode-range`. Keep the licence file next to the fonts.
- **Check whether the app already defines or loads a font called `DM Sans`** (in CSS, in `index.html`, or through a package). If it does and it lacks the `opsz` axis, two faces with one name will fight. In that case give the landing's face a different name, change `--lp-font` in `landing.css` to match, record it as a deviation, and prove with the pixel diff that nothing changed.
- Remove the Google Fonts `preconnect` and stylesheet links (they do not belong in the app).
- Make sure the fonts load only on the landing route. Consider a `<link rel="preload" as="font" type="font/woff2" crossorigin>` for the latin file from the landing component (React 19's `preload` from `react-dom` is acceptable) if the pixel diff or the first-paint check shows a visible swap that the original did not have.

### 6.5 Images and the hero picture (easy replacement)

- Put the four PNGs in `assets/`. Import them from JS or reference them from CSS so Vite fingerprints them.
- **`heroDashboard.js` is the single place for the hero picture.** It imports `./assets/dashboard.png` and exports `{ src, width, height, alt }` (width 2632, height 962 today). The hero component reads everything from it, including the `alt` text, which must be rewritten whenever the picture changes. Keep `fetchPriority="high"` and the `width`/`height` attributes (they stop layout shift).
- **Document how to replace it** (in `DESIGN.md` under a "Landing page" section, and as a short comment at the top of `heroDashboard.js`): drop the new file over `assets/dashboard.png`, update `width`, `height` and `alt` in `heroDashboard.js`, run the tests. **Important facts to write down:** the image sits in `.lp-device__screen` with `object-fit: cover; object-position: left top`, inside a frame whose shape is fixed by CSS (`aspect-ratio: 1368 / 506` on desktop, `5 / 4` at 720px and below, where it is deliberately a taller top-left crop). The frame's inner screen is exactly 2632:962 (about 2.736:1). **A replacement picture with that same ratio shows in full on desktop; any other ratio is cropped from the top-left.** Recommend 2632 x 962 (or exactly half, 1316 x 481). If the new dashboard cannot fit that ratio, the CSS aspect ratio is the one thing to change, and the doc must say where.
- **Add a test** that reads the PNG's real width and height from its header bytes (the IHDR chunk) and fails with a clear message if they differ from `width`/`height` in `heroDashboard.js` or if the ratio is not about 2.736. This is the guard against a wrong swap.
- The standalone page preloaded `hero-bg.png`. In the app, do not preload it globally (app users would pay for it). Preload it only on the landing route (for example with `preload` from `react-dom` inside the lazy component) and say in the report whether that matches the original's first paint.

### 6.6 Routes, links and `/`

- **Read the real route table first** and confirm the real paths for login, register, privacy, terms and the dashboard. If any differs from `/login`, `/register`, `/privacy`, `/terms`, use the real path and list it in the report. Replace the 12 internal links with the router's `<Link>`. Keep their exact classes, text and attributes.
- **Route `/`:** lazy-load `LandingPage` with `React.lazy` and `Suspense`. The Suspense fallback is a plain full-height `#060314` block (no spinner, no theme dependence) so a light-theme user never sees a white flash.
- **Signed-in users at `/`** are redirected to the dashboard, as today, with `replace` so Back does not return to `/`. **There is a moment on page load when the app does not yet know whether the user is signed in.** Read how the app decides. The rule: visitors must not wait on a blank screen, and signed-in users must not see the landing flash by. Prefer, in this order: (1) if the app already has a synchronous hint that the user was signed in (a stored flag or similar), use it to hold back the landing and show the app's existing loading screen for those users only; (2) otherwise render the landing immediately while the auth check runs, and redirect the moment it says "signed in". Do not add a new network call just for this. Whatever you choose, **measure it**: record in the report what a signed-out visitor sees and when, and what a signed-in user sees and when (screen recording or timed screenshots).
- **Everything else in the app that points at `/`.** Search the whole frontend for every `to="/"`, `href="/"`, `navigate('/')`, `Navigate to="/"`, logout redirects, error-boundary links, 404 pages, legal pages (`LegalContent` links to `/`), emails or constants that build the app's base URL, and any route guard that redirects to `/`. For each one say what happens now that `/` is the landing page for signed-out users. A logout that used to land on `/` and then on `/login` now lands on the landing page: decide whether that is right for each place, apply the existing intent, and list every decision. Do not leave one behind. Also search the backend (read only) for places that build links to the frontend root (for example verification or reset emails) and report anything that points at `/`.
- **`lanceraos.com` leads to the landing.** The domain already serves the app's `index.html` for every path (SPA rewrite). Confirm `vercel.json` does not redirect `/` anywhere and that no other redirect or rewrite sends `/` to a dashboard or login URL before the app loads. Do not touch DNS or Vercel settings. In the report, say clearly what Ali should check on the live site after deploying (the apex domain, `www`, and one deep link such as `/#faq`).
- The tab title: the landing sets `document.title` to `LanceraOS | Run Your Freelance Business From One Place` while mounted. Check how other routes set their titles so leaving the landing never leaves its title behind and never blanks another page's title.

### 6.7 Head tags, icons and share preview

The standalone `<head>` carries: the title above; `description` ("Proposals, contracts, invoices, payments and tax estimates in one place, for freelancers in Pakistan with clients abroad."); `theme-color` `#060314`; `canonical` `https://lanceraos.com/`; the three icons; the Open Graph set (`og:type` website, `og:site_name` LanceraOS, `og:locale` en_US, `og:url`, `og:title`, `og:description`, `og:image` `https://lanceraos.com/og-image.png` with type, 1200 x 630 and `og:image:alt`) and `twitter:card` `summary_large_image` with `twitter:image:alt`.

- **Static, in `frontend/index.html`** (needed by link scrapers, correct for the whole site): title, description, the Open Graph tags except `og:url`, the Twitter tags, and the icon links. Keep the legal-pages drift test passing (update it only if your change legitimately alters what it checks, and say so).
- **Only on `/`, from the landing component** (they would be wrong for `/login`, `/privacy` and the rest): `<link rel="canonical" href="https://lanceraos.com/">`, `<meta property="og:url" content="https://lanceraos.com/">`, and `theme-color` `#060314` (restore the app's previous `theme-color` on leave, or remove it if the app had none). React 19 hoists `<title>`, `<meta>` and `<link>` rendered in components into `<head>`; use that if it removes them on unmount, otherwise use an effect with cleanup. Verify in the real DOM, going `/` to `/privacy` and back.
- **Files into `frontend/public/`:** `favicon.ico`, `favicon.svg`, `apple-touch-icon.png`, `og-image.png`. **Check what is already there first.** If the app already has icons or a preview image with these names, compare them, replace them with the landing's set (these are the final brand icons), and say in the report exactly what was replaced and what the old ones looked like. Make sure the icon paths in `index.html` are absolute (`/favicon.ico`), because the app has nested routes.
- Report (do not add) whether `robots.txt` and `sitemap.xml` exist, and recommend entries for `/`, `/privacy` and `/terms` if they do not.

### 6.8 Security headers

Read the `headers` in `vercel.json` (and any CSP `<meta>` in `index.html`). The landing uses: self-hosted fonts, same-origin images, four `data:` images in CSS, canvas drawing, no inline `style=""` attributes, no inline scripts. Confirm each of those is allowed by the current policy. `vite preview` does not apply Vercel headers, so check by reading them and, if there is a CSP, by temporarily serving the production build with the same headers in your temp folder and watching the console for violations. If a policy would block something, report the smallest change needed; do not loosen security headers silently.

### 6.9 Performance and isolation

- The landing code, CSS, fonts and images must be in their own lazy chunk(s). Report main-bundle size before and after (it should not grow by more than a few hundred bytes for the route) and the landing chunk sizes (JS, CSS, fonts, images; gzip too).
- Visitors on `/` must not trigger any WebSocket connection, dashboard API call, or app-shell code. Prove it from the network log (list the requests a signed-out visitor makes on `/`, and note that the only API call allowed is the existing silent auth check, if the app makes one).
- Report Lighthouse (or equivalent) performance, accessibility and best-practices scores for `/` in the production build, desktop and mobile, next to the original's.

### 6.10 Tests to add (inside the existing test setup, no new dependencies)

1. Every internal link on the landing (`/login`, `/register`, `/privacy`, `/terms`, and the dashboard redirect target) matches a real route in the router config.
2. The hero module test from 6.5 (real PNG size and ratio versus `heroDashboard.js`).
3. The landing renders without console errors, mounts and unmounts cleanly, and after unmount `document`, `window` and `body` have the same listeners and classes as before (count them with spies).
4. Under StrictMode, one mount produces one canvas per glass card and a single set of listeners.
5. The static head in `index.html` still satisfies the legal drift test and contains the tags listed in 6.7.
6. The `/` route shows the landing for a signed-out user and redirects a signed-in user to the dashboard.

### 6.11 Clean-up and safety checks

- Confirm the original landing folder in the repo root does not take part in the app's build, lint, tests or deploy (check lint config globs, test globs, `vercel.json` and the Vercel root directory). Do not delete it. If it would be linted or tested, report how to exclude it and why; make the smallest exclusion only if it is currently breaking something.
- No dead code, no commented-out code, no leftover `console.log`.
- Run the project's lint, test and build commands at the end. Everything that passed in the baseline must still pass.

### 6.12 Documentation (not optional; it is part of the task)

- **`DESIGN.md`**: add a "Landing page" section covering: location, the `lp-` prefix and `.lp-page` token scope, the dark-only palette that does not depend on the app theme, the single scoped stylesheet as a **documented exception** to the inline-style rule (with the reason: pixel-exact port, 39 media queries, precedent in `DECISIONS.md`), the brand-icon exception to the Lucide rule, self-hosted DM Sans, and the hero-picture replacement guide from 6.5. `DESIGN.md` currently says something like "Tailwind is for the landing page only"; the landing does **not** use Tailwind, so correct that sentence and tell Ali you did.
- **`DECISIONS.md`**: one entry dated with today's date from the machine: the nine decisions in Section 4, the alternatives rejected, and the deviations table.
- **`CLAUDE.md`**: the route table (`/` is the landing for signed-out visitors), the file map for the landing folder, and the rule "the landing's copy is final; never edit text, never add the university/demo/maker wording".
- Any architecture document that lists routes or folders.

---

## 7. Proving it is exact (all of this is required, and the evidence goes in the report)

Set up a **reference** and a **candidate** side by side and compare them with the same browser, the same window size and the same fonts.

- **Reference:** serve the original landing folder with any static server on one port (quote the path). Use real Google Fonts for one run (as Ali's visitors get today) and a run with fonts forced to the same local files.
- **Candidate:** the React app's **production build** (`vite build` then `vite preview`), opened at `/` as a signed-out visitor. Also run the dev server once for the StrictMode checks.
- Use Playwright with Chromium in your temp folder (not in the project). Freeze motion for deterministic pictures: emulate `prefers-reduced-motion: reduce` and also run a pass where animations are paused at the same moment on both sides.

**A. DOM comparison.** After each page's script has finished, serialise `.lp-page` on both sides (tag names, all attributes, text nodes **including whitespace-only text between inline elements**, element order) and diff them. Expected result: identical. Explain every difference.

**B. Computed-style comparison.** For every element in `.lp-page` (match by position in the tree), dump the full computed style at widths 390 and 1440 and diff. This is what catches app styles leaking in. Expected: identical. Fix or explain every difference.

**C. Pixel comparison.** Full-page screenshots, original versus React, at widths **320, 375, 390, 768, 1024, 1080, 1081, 1280, 1440, 1920**, and in the menu-open state at 390 and 1080, and with each of the three Features tabs selected at 1440 and 390. Wait for fonts and images, then diff pixel by pixel. **Expected: zero differing pixels** (identical fonts). Save the images and the diff images in your temp folder and list their paths in the report so Ali can open them. Every non-zero region needs an explanation and a decision (fix it, or list it as an accepted deviation with the reason). Then run the one comparison that cannot be identical by construction: reference with **live Google Fonts** versus candidate with **self-hosted fonts**. Both come from the same upstream font; report any difference honestly, and describe it in words (size in pixels, where).

**D. Behaviour tests** (run on both and compare results, not just on the candidate):
- Menu: opens, closes on link click, Escape returns focus to the button, outside click and outside focus close it; absent above 1080px, present at 1080px and below.
- Smooth-scroll links: each section link lands on the right section, the URL changes, Back works; `#top` moves focus to the page; with reduced motion the scroll is an instant jump.
- Deep links: load `/#features`, `/#about`, `/#how-it-works`, `/#faq`, `/#lp-panel-win`, `/#lp-panel-paid`, `/#lp-panel-money` directly; compare the final scroll position and the selected tab with the original.
- Features tabs: click, arrow keys, Space; roles and aria values after init; panel visibility; names read by the accessibility tree.
- FAQ: all 10 items open and close with mouse and keyboard.
- Services strip and hub: pause and play buttons change state and `aria` correctly; the hub light starts only when on screen.
- Glass cards: `is-glass` is set, exactly one canvas per card, and none duplicated after navigating `/` to `/privacy` to `/` and after a StrictMode double mount.
- Keyboard: tab through the whole page on both; the sequence of focused elements and the visibility of every focus ring must match (the original has about 46 stops on desktop and 40 at phone width; if you count differently, say how).
- Reduced motion: no moving strip, no hub light, jump scrolling.
- **axe-core** on the candidate in default, menu-open, each tab and phone states: **0 violations**, same tag set as above. Also confirm there are no duplicate `id` values anywhere in the page (the app shell is not mounted, but check).

**E. App-level checks.**
- Signed-out visitor at `/`: landing, no flash of the app, no blank screen. Signed-in user at `/`: dashboard, no visible landing flash (or the smallest one the app's auth model allows, measured and reported).
- Click through `/` to each of `/login`, `/register`, `/privacy`, `/terms` and back; check titles, canonical, `og:url`, `theme-color` in the live DOM at each step; check that a light-theme user and a dark-theme user both see the app unchanged after leaving the landing.
- Visit three authenticated pages and confirm the landing's CSS and `lp-body` class are gone and nothing looks different from before your change.
- Console: zero errors and zero warnings on `/` (dev and production).

**F. Build and size.** Lint, tests and build all green (compared with the baseline). Bundle sizes before and after.

---

## 8. Final report (plain English, one message)

1. **Summary in five lines or fewer:** what is done, and whether the landing is pixel-identical (give the number).
2. **Evidence table:** each check in Section 7 with the result and the path to the saved screenshots or logs.
3. **Deviations table:** every place the React version differs from the original or from this file (what, where, why, evidence it is invisible). The expected entries are: the removed `body` block and the `lp-body` class; self-hosted fonts instead of Google Fonts; asset paths; `<Link>` instead of `<a>` for the 12 internal links; computed copyright year; hoisted head tags; anything you had to do about leaking global styles. Empty is suspicious; if there is nothing, say you looked.
4. **Findings outside the task** that you noticed but did not change (other links to `/`, the contradiction in `DESIGN.md`, anything in the backend, missing `robots.txt` or sitemap, CSP notes).
5. **Files created, changed, and (if any) replaced**, with the old icon or preview files you replaced.
6. **What Ali must check himself after deploying:** `lanceraos.com` and `www.lanceraos.com`, `/#faq` from a fresh tab, the link preview (WhatsApp or the Facebook sharing debugger), the five social links once, and Safari, Firefox and a real iPhone.
7. **How to replace the dashboard picture** in four lines.
8. **Anything you could not verify**, stated plainly.
9. **A suggested commit message** (a clear subject line and a short body), for Ali to use. Do not commit.
