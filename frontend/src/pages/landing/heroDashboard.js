// frontend/src/pages/landing/heroDashboard.js
//
// THE ONE PLACE that defines the dashboard picture in the landing page's hero. To replace it:
//   1. Save the new picture over assets/dashboard.png (best size 2632 x 962, or exactly half, 1316 x 481).
//   2. Below: set fileWidth and fileHeight to its real size, rewrite `alt` to describe it, and if it has that shape delete
//      `croppedFromTopLeft`.
//   3. In frontend/, run: npx vitest run src/pages/landing
// The frame's screen is 2632:962 (DESIGN.md, "Landing page"). Phones (720px and below) do not show this picture: they show heroPhone.js.
import src from './assets/dashboard.png'

const heroDashboard = {
  src,
  // The <img> width and height attributes: the shape of the screen in the frame.
  width: 2632,
  height: 962,
  // The real pixel size of assets/dashboard.png.
  fileWidth: 3022,
  fileHeight: 1420,
  // The current picture is taller than the screen, so desktop shows only its top part.
  croppedFromTopLeft: true,
  alt: 'The LanceraOS dashboard on a Saturday afternoon: a greeting with New invoice, Record payment and New proposal buttons, the sentence "PKR 263,600 is overdue on 3 invoices", four figures (outstanding, overdue, paid this month and active clients), a Needs your attention list of overdue invoices and proposals, and a Financial health score of 69 out of 100',
}

export default heroDashboard
