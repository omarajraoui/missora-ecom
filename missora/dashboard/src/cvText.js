// Paths here are UI commands, never arbitrary property traversal.
export function headerSource(truth, focus, field) {
  const prefs = truth.document_preferences || {}
  if (focus !== 'general' && prefs.fr_header_by_focus?.[focus]?.[field]) return ['document_preferences', 'fr_header_by_focus', focus, field]
  if (prefs.fr_header?.[field]) return ['document_preferences', 'fr_header', field]
  return field === 'summary' ? ['summaries', 'tech'] : ['profile', 'current_title']
}

export function headerText(truth, focus, field) {
  return headerSource(truth, focus, field).reduce((node, key) => node?.[key], truth) || ''
}

export function normalizedText(value) {
  return value.replace(/\s+/gu, ' ').trim()
}

// Screen coordinates: keep controls in the visible paper, clear of the text.
// With no room above or below, the inspector remains available.
export function placeTextToolbar(text, bounds, toolbar, gap = 8) {
  const width = Math.min(toolbar.width, bounds.right - bounds.left)
  if (width < 44 || toolbar.height <= 0 || bounds.bottom <= bounds.top) return null
  const left = Math.max(bounds.left, Math.min(bounds.right - width, text.left))
  const above = text.top - gap - toolbar.height
  if (above >= bounds.top && above + toolbar.height <= bounds.bottom) {
    return { left, top: above, maxWidth: bounds.right - bounds.left }
  }
  const below = text.bottom + gap
  if (below >= bounds.top && below + toolbar.height <= bounds.bottom) {
    return { left, top: below, maxWidth: bounds.right - bounds.left }
  }
  return null
}

export function textError(value, max) {
  const plain = normalizedText(value)
  if (!plain) return 'Le texte ne peut pas être vide.'
  if (Array.from(plain).length > max) return `${max} caractères maximum.`
  if (/<[^>]*>/u.test(plain) || /[\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}]/u.test(plain)) return 'Utilise uniquement du texte brut imprimable.'
  return ''
}

export function applyTextOperation(truth, operation) {
  const next = structuredClone(truth)
  const { op, path, value } = operation
  const [kind, id, field, index] = path
  if (kind === 'experiences' || kind === 'education') {
    const record = next[kind].find(item => item.id === id)
    if (field === 'bullets') {
      const bullets = record.bullets_pool.tech
      if (op === 'insert') bullets.splice(index, 0, value)
      else if (op === 'delete') bullets.splice(index, 1)
      else if (op === 'move') bullets.splice(value, 0, bullets.splice(index, 1)[0])
      else bullets[index] = value
    } else if (field === 'title') record.titles = { ...record.titles, tech: value }
    else record[field] = value
  } else if (kind === 'title' || kind === 'summary') {
    const source = headerSource(next, id, kind)
    let node = next
    for (const key of source.slice(0, -1)) node = node[key] ||= {}
    node[source.at(-1)] = value
  } else if (kind === 'skills') {
    if (field === 'category') next.skills.tech = Object.fromEntries(Object.entries(next.skills.tech).map(([key, text]) => [key === id ? value : key, text]))
    else next.skills.tech[id] = value
  } else if (kind === 'languages') next.profile.languages[id][field] = value
  else if (kind === 'profile') next.profile[id] = value
  else throw new Error('Chemin de brouillon inconnu.')
  return next
}
