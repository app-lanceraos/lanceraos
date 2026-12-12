// frontend/src/pages/landing/heroDashboard.js
//
// THE ONE PLACE that defines the dashboard picture in the landing page's hero. To replace it:
//   1. Save the new picture over assets/dashboard.png (best size 2632 x 962, or exactly half, 1316 x 481).
//   2. Below: set fileWidth and fileHeight to its real size, rewrite `alt` to describe it, and if it has that shape delete
//      `croppedFromTopLeft`.
//   3. In frontend/, run: npx vitest run src/pages/landing
// The frame's screen is 2632:962 on desktop and a taller top-left crop at 720px and below (DESIGN.md, "Landing page").
import src from './assets/dashboard.png'

const heroDashboard = {
  src,
  // The <img> width and height attributes: the shape of the screen in the frame.
  width: 2632,
  height: 962,
  // The real pixel size of assets/dashboard.png.
  fileWidth: 3014,
  fileHeight: 1652,
  // The current picture is taller than the screen, so desktop shows only its top part.
  croppedFromTopLeft: true,
  alt: 'The LanceraOS dashboard, showing outstanding, overdue and paid totals, an income chart and a financial health score',
}

export default heroDashboard
