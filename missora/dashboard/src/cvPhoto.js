const clamp = (value, low, high) => Math.max(low, Math.min(high, value))

// Same A4 geometry as src/cv_layout.py. Positive y moves down the page.
export function photoCenterMm(layout) {
  const margin = { compact: 12, normal: 15, airy: 18 }[layout.density] ?? 15
  const x = margin + 22.5
  return { x: layout.photo === 'right' ? 210 - x : x, y: 32 }
}

export function boundPhotoOffset(layout, raw = layout.photo_offset) {
  const { x, y } = photoCenterMm(layout)
  const radius = layout.photo_size * 5
  const number = key => typeof raw?.[key] === 'number' && Number.isFinite(raw[key]) ? raw[key] : 0
  const rounded = value => Math.round(value * 100) / 100
  return {
    x_mm: rounded(clamp(number('x_mm'), Math.max(-30, radius - x), Math.min(30, 210 - radius - x))),
    y_mm: rounded(clamp(number('y_mm'), Math.max(-20, radius - y), Math.min(20, 297 - radius - y))),
  }
}

export function dragPhotoOffset(layout, origin, dx, dy, displayedPageWidth) {
  if (!(displayedPageWidth > 0)) return boundPhotoOffset(layout, origin)
  const mmPerPixel = 210 / displayedPageWidth
  return boundPhotoOffset(layout, { x_mm: origin.x_mm + dx * mmPerPixel, y_mm: origin.y_mm + dy * mmPerPixel })
}
