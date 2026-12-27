// frontend/src/pages/landing/heroPhone.js
//
// THE ONE PLACE that defines the phone picture in the landing page's hero. At 720px and below the hero shows a tilted phone
// (DESIGN.md Section 15, "Phone hero") instead of the desktop picture in heroDashboard.js. To replace it:
//   1. Take a new picture of the real Dashboard in the browser's device mode: 390 px wide, density 3 (a 1170 px wide capture
//      is sharper than the current 780 px one), light theme, demo data, with the status bar and the scroll bar left out.
//      Any picture whose width divided by height is between 0.40 and 0.50 works: a taller picture is cropped from the bottom,
//      and a wider one would be cropped at the sides, which is why the test in __tests__/heroPhone.test.js refuses it.
//   2. Save it over assets/dashboard-mobile.png.
//   3. Below: set width and height to its real size, and rewrite alt to describe what it shows.
//   4. In frontend/, run: npx vitest run src/pages/landing
// The status bar (the clock "9:41" and the icons) is drawn by the markup in sections/Hero.jsx, not part of the picture.
import src from './assets/dashboard-mobile.png'

const heroPhone = {
  src,
  // The real pixel size of assets/dashboard-mobile.png, also written on the <img> as its width and height.
  width: 780,
  height: 1688,
  // The label of the whole phone (it is one image for a screen reader).
  alt: 'The LanceraOS dashboard on a phone: a greeting with New invoice, Record payment and New proposal buttons, the sentence “PKR 263,600 is overdue on 3 invoices”, four figures (outstanding, overdue, paid this month and active clients) and a Needs your attention list of overdue invoices',
}

export default heroPhone
