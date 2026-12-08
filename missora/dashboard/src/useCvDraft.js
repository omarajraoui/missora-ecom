import { useEffect, useMemo, useRef, useState } from 'react'
import { apiFetch } from './api'
import { applyTextOperation } from './cvText'
import { boundPhotoOffset } from './cvPhoto'

const BLOCKS = ['summary', 'experiences', 'education', 'skills', 'languages']
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)

function readDraft(key, initial) {
  try {
    const saved = JSON.parse(localStorage.getItem(key))
    const layout = saved?.layout
    if (![1, 2].includes(saved?.version) || !same(saved.base, initial) || !layout ||
        !['main', 'side', 'hidden'].every(key => Array.isArray(layout[key]) && layout[key].every(block => BLOCKS.includes(block))) ||
        layout.main.includes('experiences') + layout.side.includes('experiences') !== 1 ||
        new Set([...layout.main, ...layout.side]).size !== BLOCKS.length ||
        !layout.titles || typeof layout.titles !== 'object' || Array.isArray(layout.titles) ||
        !Object.values(layout.titles).every(value => typeof value === 'string')) return null
    return saved
  } catch { return null }
}

export default function useCvDraft(initial, draftKey) {
  const [saved] = useState(() => readDraft(draftKey, initial))
  const [history, setHistory] = useState(() => {
    const layout = {
      photo: 'left', columns: 1, accent: '#0F766E', font: 'lato', main: BLOCKS, side: [], density: 'normal',
      hidden: [], titles: {}, photo_size: 2.9, photo_shape: 'round', side_ratio: 32, heading_style: 'underline', header_align: 'left', ...initial, ...saved?.layout,
    }
    layout.photo_size = ({ S: 2.2, M: 2.9, L: 3.4 })[layout.photo_size] || (typeof layout.photo_size === 'number' && Number.isFinite(layout.photo_size) ? Math.round(Math.max(2, Math.min(4, layout.photo_size)) * 10) / 10 : 2.9)
    layout.photo_offset = boundPhotoOffset(layout)
    return { past: [], present: { layout, operations: [] }, future: [] }
  })
  const [source, setSource] = useState(null)
  const [latest, setLatest] = useState(null)
  const [textBusy, setTextBusy] = useState(false)
  const [textError, setTextError] = useState('')
  const [textNotice, setTextNotice] = useState('')
  const active = useRef(true)
  useEffect(() => {
    active.current = true
    const clear = () => {
      active.current = false
      setSource(null); setLatest(null)
      setHistory(current => ({ past: [], present: { ...current.present, operations: [] }, future: [] }))
    }
    window.addEventListener('missora-drafts-cleared', clear)
    const changed = event => { if (event.key === 'missora:cv-draft-owner' || event.key === 'missora_workspace') clear() }
    window.addEventListener('storage', changed)
    return () => { active.current = false; window.removeEventListener('missora-drafts-cleared', clear); window.removeEventListener('storage', changed) }
  }, [])
  const gesture = useRef(null)
  const saving = useRef(false)
  useEffect(() => {
    let ignore = false
    apiFetch('/api/profile/truth').then(async response => {
      if (!response.ok) throw new Error('Chargement du profil impossible. Réessaie en rechargeant la page.')
      const loaded = { truth: await response.json(), etag: response.headers.get('ETag') }
      if (ignore || !active.current) return
      setLatest(loaded)
      const operations = saved?.version === 2 && Array.isArray(saved.operations) ? saved.operations : []
      if (operations.length && saved.truthBase) {
        // Keep a stale draft readable, but If-Match prevents overwriting newer facts.
        try { operations.reduce(applyTextOperation, saved.truthBase) }
        catch {
          setSource(loaded)
          setTextError('Le brouillon de texte est illisible. Le profil enregistré a été chargé.')
          return
        }
        setSource({ truth: saved.truthBase, etag: saved.etag })
        setHistory(current => ({ ...current, present: { ...current.present, operations } }))
        if (!same(saved.truthBase, loaded.truth)) setTextError('Le profil a changé ailleurs. Ton brouillon est conservé ; copie tes textes ou abandonne-le pour charger le profil actuel.')
      } else setSource(loaded)
    }).catch(error => { if (!ignore) setTextError(error.message) })
    return () => { ignore = true }
  }, [saved])
  const { layout, operations } = history.present
  const truth = useMemo(() => source ? operations.reduce(applyTextOperation, source.truth) : null, [source, operations])
  useEffect(() => {
    if (!source || !active.current) return
    try { localStorage.setItem(draftKey, JSON.stringify({ version: 2, base: initial, layout, truthBase: source.truth, etag: source.etag, operations })) }
    catch { /* The draft remains editable when storage is full or unavailable. */ }
  }, [draftKey, initial, layout, source, operations])
  const change = update => {
    if (saving.current) return
    const start = gesture.current
    setHistory(current => {
      const next = update(current.present)
      if (same(next, current.present)) return current
      const recorded = start && current.past.at(-1) === start
      return { past: recorded ? current.past : [...current.past.slice(-99), start || current.present], present: next, future: [] }
    })
  }
  const editText = operation => {
    change(current => {
      const next = [...current.operations]
      const last = next.at(-1)
      if (operation.op === 'set' && last?.op === 'set' && same(last.path, operation.path)) next[next.length - 1] = operation
      else next.push(operation)
      return { ...current, operations: same(next.reduce(applyTextOperation, source.truth), source.truth) ? [] : next }
    })
    setTextNotice('')
  }
  const undo = () => { if (!saving.current) setHistory(current => !current.past.length ? current : ({ past: current.past.slice(0, -1), present: current.past.at(-1), future: [current.present, ...current.future] })) }
  const redo = () => { if (!saving.current) setHistory(current => !current.future.length ? current : ({ past: [...current.past, current.present], present: current.future[0], future: current.future.slice(1) })) }
  const saveText = async () => {
    if (saving.current || !source || !operations.length) return
    saving.current = true
    setTextBusy(true); setTextError(''); setTextNotice('')
    try {
      const response = await apiFetch('/api/profile/truth/text', { method: 'PATCH', headers: source.etag ? { 'If-Match': source.etag } : {}, body: JSON.stringify({ operations }) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || 'Enregistrement impossible. Ton brouillon est conservé.')
      if (!active.current) return
      const updated = { truth: data, etag: response.headers.get('ETag') }
      setSource(updated); setLatest(updated)
      // Keep layout undo/redo without replaying already saved text operations.
      setHistory(current => {
        const clean = snapshot => ({ ...snapshot, operations: [] })
        return { past: current.past.map(clean), present: clean(current.present), future: current.future.map(clean) }
      })
      setTextNotice('Ton profil est à jour : tes prochains CV utiliseront ces textes.')
    } catch (error) { setTextError(error.message) }
    finally { saving.current = false; setTextBusy(false) }
  }
  const discardText = () => {
    if (saving.current) return
    setSource(latest || source)
    setHistory(current => {
      const clean = snapshot => ({ ...snapshot, operations: [] })
      return { past: current.past.map(clean), present: clean(current.present), future: current.future.map(clean) }
    })
    setTextError(''); setTextNotice('Brouillon de texte abandonné.')
  }
  return { layout, truth, history, textBusy, textError, textNotice, dirtyCount: operations.length, editText, saveText, discardText, undo, redo,
    setLayout: update => change(current => {
      const layout = typeof update === 'function' ? update(current.layout) : update
      return { ...current, layout: { ...layout, photo_offset: boundPhotoOffset(layout) } }
    }),
    beginGesture: () => { gesture.current = history.present }, endGesture: () => { gesture.current = null },
  }
}
