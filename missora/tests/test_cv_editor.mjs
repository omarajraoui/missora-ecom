import assert from 'node:assert/strict'
import { boundPhotoOffset, dragPhotoOffset, photoCenterMm } from '../dashboard/src/cvPhoto.js'
import { placeTextToolbar } from '../dashboard/src/cvText.js'

const layout = { photo: 'left', density: 'normal', photo_size: 2.9 }
assert.deepEqual(boundPhotoOffset(layout), { x_mm: 0, y_mm: 0 })
for (const raw of [null, [], false, { x_mm: true, y_mm: '5' }, { x_mm: NaN, y_mm: Infinity }]) {
  assert.deepEqual(boundPhotoOffset(layout, raw), { x_mm: 0, y_mm: 0 })
}
// Same physical gesture at desktop, zoomed and phone widths.
for (const width of [794, 1191, 278, 210]) {
  assert.deepEqual(dragPhotoOffset(layout, { x_mm: 0, y_mm: 0 }, width / 21, width / 42, width), { x_mm: 10, y_mm: 5 })
}
assert.deepEqual(dragPhotoOffset(layout, { x_mm: 2, y_mm: 3 }, 10, 10, 0), { x_mm: 2, y_mm: 3 })
for (const photo of ['left', 'right', 'none']) for (const density of ['compact', 'normal', 'airy']) for (const photo_size of [2, 2.9, 4]) {
  const current = { photo, density, photo_size }
  const center = photoCenterMm(current)
  const radius = photo_size * 5
  for (const sign of [-1, 1]) {
    const offset = boundPhotoOffset(current, { x_mm: sign * 10000, y_mm: sign * 10000 })
    assert.ok(Math.abs(offset.x_mm) <= 30 && Math.abs(offset.y_mm) <= 20)
    assert.ok(center.x + offset.x_mm - radius >= 0 && center.x + offset.x_mm + radius <= 210)
    assert.ok(center.y + offset.y_mm - radius >= 0 && center.y + offset.y_mm + radius <= 297)
    assert.deepEqual(boundPhotoOffset(current, offset), offset)
  }
}
console.log('Photo : bornes A4 et conversions PC/mobile/zoom validées.')

const box = { left: 20, right: 320, top: 10, bottom: 500 }
assert.deepEqual(placeTextToolbar({ left: 100, top: 100, bottom: 120 }, box, { width: 176, height: 48 }), { left: 100, top: 44, maxWidth: 300 })
assert.deepEqual(placeTextToolbar({ left: 300, top: 20, bottom: 40 }, box, { width: 176, height: 48 }), { left: 144, top: 48, maxWidth: 300 })
assert.equal(placeTextToolbar({ left: 0, top: 12, bottom: 490 }, box, { width: 176, height: 48 }), null)
for (const width of [210, 278, 794, 1191]) for (const height of [48, 92]) {
  const bounds = { left: 0, right: width, top: 0, bottom: 600 }
  for (const text of [{ left: -30, top: 10, bottom: 30 }, { left: width - 10, top: 400, bottom: 450 }, { left: 20, top: 580, bottom: 599 }]) {
    const toolbar = { width: Math.min(270, width), height }
    const position = placeTextToolbar(text, bounds, toolbar)
    assert.ok(position)
    assert.ok(position.left >= bounds.left && position.left + toolbar.width <= bounds.right)
    assert.ok(position.top >= bounds.top && position.top + toolbar.height <= bounds.bottom)
    assert.ok(position.top + toolbar.height <= text.top - 8 || position.top >= text.bottom + 8)
  }
}
console.log('Barre de texte : placement au-dessus/en dessous, cadre et absence de chevauchement validés.')
