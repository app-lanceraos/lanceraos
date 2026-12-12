// frontend/src/pages/landing/hooks/useGlassCards.js
//
// The glass painter from the original landing.js, ported line for line. The only changes: it looks inside the page root, and
// it returns a cleanup that stops any painting in progress and puts the canvas back as the markup had it.
//
// How it works: the glass cards. The design uses Figma's "Glass" effect, which
// browsers don't have. This paints what each card shows through it: the glow and
// the word behind, frosted, bent towards the middle near the edges, with red bent
// a little further than blue. It waits until the section is nearly on screen,
// works in small steps so the page stays responsive, and runs again only if the
// layout changes. Without it the cards keep a plain CSS frost.
import { useEffect } from 'react'

function setUpGlassCards(root) {
  const section = root.querySelector('.lp-how')
  const canvas = section && section.querySelector('.lp-how__glass')
  const context = canvas && canvas.getContext('2d')
  if (!context || !window.ResizeObserver || !window.Path2D) return
  const word = section.querySelector('.lp-how__word')
  const cards = [...section.querySelectorAll('.lp-step')]

  // Fitted to the design's PNG. Lengths are design pixels, measured on a
  // 394px-wide card beside a 1076px-wide word.
  const GLASS = {
    wordWidth: 1075.9,
    reach: 83.4, // how far the very edge bends
    band: 78.5, // how deep the bent edge runs
    curve: 3.3, // how quickly the bend fades going inwards
    split: 0.095, // red bends this much more than green, blue this much less
    frost: 4.39, // blur
    sideways: 0.857, // left and right edges bend a little less
    corner: 1.058, // corner radius of the bend, next to the card's own
    round: 0.973, // roundness of its direction, as a share of half the width
    oval: 0.528, // how far that direction leans towards an oval's
    ovalPower: 6.54,
  }

  // Math.hypot is far slower, and these run hundreds of thousands of times.
  const lengthOf = (x, y) => Math.sqrt(x * x + y * y)

  // Signed distance to a rounded rectangle centred on 0,0. Negative inside.
  const roundedRect = (x, y, halfW, halfH, radius) => {
    const qx = Math.abs(x) - (halfW - radius)
    const qy = Math.abs(y) - (halfH - radius)
    return lengthOf(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - radius
  }

  // Which way the glass bends at a point: outwards from the card's middle.
  const direction = (x, y, halfW, halfH) => {
    const round = Math.min(halfW, halfH) * GLASS.round
    const qx = Math.abs(x) - (halfW - round)
    const qy = Math.abs(y) - (halfH - round)
    const outX = Math.max(qx, 0)
    const outY = Math.max(qy, 0)
    const out = lengthOf(outX, outY)
    const rectX = (out > 0 ? outX / out : qx > qy ? 1 : 0) * Math.sign(x)
    const rectY = (out > 0 ? outY / out : qx > qy ? 0 : 1) * Math.sign(y)
    const ovalX = (Math.sign(x) * Math.abs(x / halfW) ** (GLASS.ovalPower - 1)) / halfW
    const ovalY = (Math.sign(y) * Math.abs(y / halfH) ** (GLASS.ovalPower - 1)) / halfH
    const oval = lengthOf(ovalX, ovalY) || 1
    const nx = rectX * (1 - GLASS.oval) + (ovalX / oval) * GLASS.oval
    const ny = rectY * (1 - GLASS.oval) + (ovalY / oval) * GLASS.oval
    const length = lengthOf(nx, ny) || 1
    return [nx / length, ny / length]
  }

  // Three box blurs in a row look the same as a Gaussian blur and are much
  // faster. The canvas blur filter isn't used because Safari lacks it.
  const boxRadii = (sigma) => {
    let small = Math.floor(Math.sqrt(4 * sigma * sigma + 1))
    if (small % 2 === 0) small -= 1
    const count = Math.round((12 * sigma * sigma - 3 * small * small - 12 * small - 9) / (-4 * small - 4))
    return [0, 1, 2].map((pass) => ((pass < count ? small : small + 2) - 1) / 2)
  }

  const blurRows = (from, to, width, height, radius) => {
    const scale = 1 / (2 * radius + 1)
    for (let start = 0; start < width * height; start += width) {
      const end = start + width - 1
      let sum = from[start] * radius
      for (let i = start; i < start + radius; i += 1) sum += from[Math.min(i, end)]
      for (let i = start; i <= end; i += 1) {
        sum += from[Math.min(i + radius, end)]
        to[i] = sum * scale
        sum -= from[Math.max(i - radius, start)]
      }
    }
  }

  // Keeps one running total per column and walks the picture row by row, which
  // is much faster than reading down one column at a time.
  const blurColumns = (from, to, width, height, radius) => {
    const scale = 1 / (2 * radius + 1)
    const lastRow = height - 1
    const sums = new Float64Array(width)
    for (let x = 0; x < width; x += 1) sums[x] = from[x] * radius
    for (let y = 0; y < radius; y += 1) {
      const row = Math.min(y, lastRow) * width
      for (let x = 0; x < width; x += 1) sums[x] += from[row + x]
    }
    for (let y = 0; y < height; y += 1) {
      const entering = Math.min(y + radius, lastRow) * width
      const leaving = Math.max(y - radius, 0) * width
      const row = y * width
      for (let x = 0; x < width; x += 1) {
        const sum = sums[x] + from[entering + x]
        to[row + x] = sum * scale
        sums[x] = sum - from[leaving + x]
      }
    }
  }

  // Resolves to false if it was told to stop part way.
  const blur = async (plane, width, height, sigma, carryOn) => {
    if (sigma < 0.5) return true
    const spare = new Float32Array(plane.length)
    for (const radius of boxRadii(sigma)) {
      if (!(await carryOn())) return false
      blurRows(plane, spare, width, height, radius)
      if (!(await carryOn())) return false
      blurColumns(spare, plane, width, height, radius)
    }
    return true
  }

  // Draws what lies behind the cards: the glow, then the word.
  const drawBackdrop = (ctx, origin, lights) => {
    ctx.fillStyle = getComputedStyle(section).backgroundColor
    ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height)
    lights.forEach(({ element, image }) => {
      const area = element.getBoundingClientRect()
      ctx.drawImage(image, area.left - origin.left, area.top - origin.top, area.width, area.height)
    })

    // The word's shape and colours are read from the SVG on the page.
    const gradient = (id) => {
      const source = word.querySelector(`#${id}`)
      const paint = ctx.createLinearGradient(0, Number(source.getAttribute('y1')), 0, Number(source.getAttribute('y2')))
      source.querySelectorAll('stop').forEach((stop) => {
        paint.addColorStop(Number(stop.getAttribute('offset')), stop.getAttribute('stop-color'))
      })
      return paint
    }
    const box = word.getBoundingClientRect()
    const [viewX, viewY, viewWidth] = word.getAttribute('viewBox').split(' ').map(Number)
    const scale = box.width / viewWidth
    const letters = word.querySelector(':scope > path')
    const shape = new Path2D(letters.getAttribute('d'))
    ctx.save()
    ctx.translate(box.left - origin.left - viewX * scale, box.top - origin.top - viewY * scale)
    ctx.scale(scale, scale)
    ctx.miterLimit = 4
    ctx.lineWidth = Number(letters.getAttribute('stroke-width'))
    ctx.strokeStyle = gradient('lp-how-edge')
    ctx.stroke(shape)
    ctx.fillStyle = gradient('lp-how-fill')
    ctx.fill(shape)
    ctx.restore()
  }

  // Returns a check to call between small pieces of work. After about 12ms it
  // lets the browser handle scrolling and clicks before carrying on. It resolves
  // to false once the work is out of date.
  const pacer = (isStale) => {
    let since = performance.now()
    return async () => {
      if (performance.now() - since < 12) return true
      await new Promise((resolve) => window.setTimeout(resolve, 0))
      since = performance.now()
      return !isStale()
    }
  }

  // Resolves to false if the layout changed while it was still working.
  const paint = async (lights, isStale) => {
    const origin = canvas.getBoundingClientRect()
    const width = Math.round(origin.width)
    const height = Math.round(origin.height)
    const size = Math.min(1, Math.max(0.3, word.getBoundingClientRect().width / GLASS.wordWidth))

    // Each card's outline, taken along the middle of its border.
    const shapes = cards.map((card) => {
      const box = card.getBoundingClientRect()
      const style = getComputedStyle(card)
      const inset = parseFloat(style.borderTopWidth) / 2
      return {
        x: box.left - origin.left + inset,
        y: box.top - origin.top + inset,
        width: box.width - 2 * inset,
        height: box.height - 2 * inset,
        radius: parseFloat(style.borderTopLeftRadius) - inset,
      }
    })

    const source = document.createElement('canvas')
    source.width = width
    source.height = height
    const sourceContext = source.getContext('2d', { willReadFrequently: true })
    drawBackdrop(sourceContext, origin, lights)
    const carryOn = pacer(isStale)

    // Only the part under the cards is blurred, plus room for the blur itself.
    const sigma = GLASS.frost * size
    const room = Math.ceil(sigma * 3) + 2
    const left = Math.max(0, Math.floor(Math.min(...shapes.map((s) => s.x)) - room))
    const top = Math.max(0, Math.floor(Math.min(...shapes.map((s) => s.y)) - room))
    const right = Math.min(width, Math.ceil(Math.max(...shapes.map((s) => s.x + s.width)) + room))
    const bottom = Math.min(height, Math.ceil(Math.max(...shapes.map((s) => s.y + s.height)) + room))
    const across = right - left
    const down = bottom - top

    const pixels = sourceContext.getImageData(left, top, across, down).data
    const planes = []
    for (let channel = 0; channel < 3; channel += 1) {
      const plane = new Float32Array(across * down)
      for (let i = 0; i < plane.length; i += 1) plane[i] = pixels[i * 4 + channel]
      if (!(await blur(plane, across, down, sigma, carryOn))) return false
      planes.push(plane)
    }

    const read = (plane, x, y) => {
      const u = Math.min(Math.max(x - left - 0.5, 0), across - 1.001)
      const v = Math.min(Math.max(y - top - 0.5, 0), down - 1.001)
      const i = Math.floor(u)
      const j = Math.floor(v)
      const at = j * across + i
      const upper = plane[at] + (plane[at + 1] - plane[at]) * (u - i)
      const lower = plane[at + across] + (plane[at + across + 1] - plane[at + across]) * (u - i)
      return upper + (lower - upper) * (v - j)
    }

    canvas.width = width
    canvas.height = height
    const result = context.createImageData(across, down)
    const output = result.data
    const spread = [1 + GLASS.split, 1, 1 - GLASS.split]
    // One row of one card.
    const paintRow = (shape, row) => {
      const halfW = shape.width / 2
      const halfH = shape.height / 2
      const centreX = shape.x + halfW
      const centreY = shape.y + halfH
      const bendRadius = Math.min(shape.radius * GLASS.corner, halfW, halfH)
      const reach = GLASS.reach * size
      const band = GLASS.band * size
      // Further in than this from every edge, nothing bends.
      const margin = Math.max(band, bendRadius, shape.radius)
      const lastX = Math.min(right, Math.ceil(shape.x + shape.width))
      const pointY = row + 0.5
      const y = pointY - centreY
      const flatRow = Math.abs(y) <= halfH - margin
      for (let column = Math.max(left, Math.floor(shape.x)); column < lastX; column += 1) {
        const pointX = column + 0.5
        const x = pointX - centreX
        const flat = flatRow && Math.abs(x) <= halfW - margin
        const cover = flat ? 1 : Math.min(1, 0.5 - roundedRect(x, y, halfW, halfH, shape.radius))
        if (cover <= 0) continue
        const depth = flat ? band : Math.max(-roundedRect(x, y, halfW, halfH, bendRadius), 0)
        const bend = depth < band ? reach * (1 - depth / band) ** GLASS.curve : 0
        const index = (row - top) * across + (column - left)
        const at = index * 4
        if (bend < 0.2) {
          for (let channel = 0; channel < 3; channel += 1) output[at + channel] = planes[channel][index]
        } else {
          const [nx, ny] = direction(x, y, halfW, halfH)
          for (let channel = 0; channel < 3; channel += 1) {
            const shift = bend * spread[channel]
            output[at + channel] = read(planes[channel], pointX - nx * shift * GLASS.sideways, pointY - ny * shift)
          }
        }
        output[at + 3] = cover * 255
      }
    }

    for (const shape of shapes) {
      const lastY = Math.min(bottom, Math.ceil(shape.y + shape.height))
      for (let row = Math.max(top, Math.floor(shape.y)); row < lastY; row += 1) {
        if (!(await carryOn())) return false
        paintRow(shape, row)
      }
    }
    context.putImageData(result, left, top)
    return true
  }

  // The glow is whatever pictures the CSS shows: one behind the whole section
  // when the cards sit side by side, or one patch behind each card when stacked.
  const pools = [...section.querySelectorAll('.lp-how__pool')]
  const decoded = new Map()

  const loadLight = async (element) => {
    const style = getComputedStyle(element)
    const match = style.display !== 'none' && style.backgroundImage.match(/url\(["']?(data:[^"')]+)/)
    if (!match) return null
    if (!decoded.has(match[1])) {
      const image = new Image()
      image.src = match[1]
      await image.decode()
      decoded.set(match[1], image)
    }
    return { element, image: decoded.get(match[1]) }
  }

  const loadLights = async () => {
    const lights = (await Promise.all([section, ...pools].map(loadLight))).filter(Boolean)
    if (!lights.length) throw new Error('How it works: no glow behind the cards')
    return lights
  }

  let timer = 0
  let latest = 0
  let near = !window.IntersectionObserver
  let painted = false
  let nearness = null

  const render = async () => {
    latest += 1
    const run = latest
    const isStale = () => run !== latest
    try {
      const lights = await loadLights()
      if (isStale() || !(await paint(lights, isStale))) return
      painted = true
      section.classList.add('is-glass')
    } catch (error) {
      section.classList.remove('is-glass')
      console.warn(error)
    }
  }

  const queue = (delay) => {
    window.clearTimeout(timer)
    timer = window.setTimeout(render, delay)
  }

  // While the layout is changing the cards fall back to the CSS frost, so a
  // stale painting never shows in the wrong place.
  const schedule = () => {
    latest += 1
    painted = false
    section.classList.remove('is-glass')
    window.clearTimeout(timer)
    if (near) queue(120)
  }

  if (window.IntersectionObserver) {
    // Starts a screen's height early, so the glass is ready on arrival.
    nearness = new IntersectionObserver((entries) => {
      near = entries[entries.length - 1].isIntersecting
      if (near && !painted) queue(0)
    }, { rootMargin: '100% 0px' })
    nearness.observe(section)
  }

  const sizes = new ResizeObserver(schedule)
  ;[canvas, word, ...cards].forEach((element) => sizes.observe(element))

  return () => {
    // Anything still painting is now out of date and stops at its next step.
    latest += 1
    window.clearTimeout(timer)
    nearness?.disconnect()
    sizes.disconnect()
    section.classList.remove('is-glass')
    canvas.removeAttribute('width')
    canvas.removeAttribute('height')
  }
}

export default function useGlassCards(rootRef) {
  useEffect(() => setUpGlassCards(rootRef.current), [rootRef])
}
