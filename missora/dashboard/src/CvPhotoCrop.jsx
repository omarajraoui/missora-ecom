import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import useCvDialog from './useCvDialog'

const clamp = (value, min, max) => Math.max(min, Math.min(max, value))

export default function CvPhotoCrop({ source, shape, onCancel, onSave }) {
  const dialogRef = useRef(null)
  const viewportRef = useRef(null)
  const pointers = useRef(new Map())
  const gesture = useRef(null)
  const [dimensions, setDimensions] = useState(null)
  const [crop, setCrop] = useState({ cx: 0.5, cy: 0.5, zoom: 1 })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [loadFailed, setLoadFailed] = useState(false)
  const cancel = useCallback(() => { if (!busy) onCancel() }, [busy, onCancel])
  useCvDialog(dialogRef, true, cancel)
  const bounded = useCallback((current, changes) => {
    const next = { ...current, ...changes }
    const side = Math.min(dimensions.width, dimensions.height) / next.zoom
    return { ...next, cx: clamp(next.cx, side / dimensions.width / 2, 1 - side / dimensions.width / 2), cy: clamp(next.cy, side / dimensions.height / 2, 1 - side / dimensions.height / 2) }
  }, [dimensions])
  const zoomBy = useCallback(factor => setCrop(current => bounded(current, { zoom: clamp(current.zoom * factor, 1, 4) })), [bounded])
  useEffect(() => {
    if (!dimensions) return
    const element = viewportRef.current
    const wheel = event => { event.preventDefault(); zoomBy(Math.exp(-event.deltaY * 0.002)) }
    element.addEventListener('wheel', wheel, { passive: false })
    return () => element.removeEventListener('wheel', wheel)
  }, [dimensions, zoomBy])
  const begin = event => {
    if (!dimensions || busy || event.button > 0) return
    event.preventDefault()
    event.currentTarget.setPointerCapture(event.pointerId)
    pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY })
    gesture.current = null
  }
  const move = event => {
    if (!pointers.current.has(event.pointerId)) return
    const old = pointers.current.get(event.pointerId)
    pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY })
    const points = [...pointers.current.values()]
    if (points.length === 2) {
      const distance = Math.hypot(points[0].x - points[1].x, points[0].y - points[1].y)
      if (gesture.current && distance) zoomBy(distance / gesture.current)
      gesture.current = distance
    } else {
      const width = viewportRef.current.getBoundingClientRect().width
      setCrop(current => {
        const side = Math.min(dimensions.width, dimensions.height) / current.zoom
        return bounded(current, { cx: current.cx - (event.clientX - old.x) * side / width / dimensions.width, cy: current.cy - (event.clientY - old.y) * side / width / dimensions.height })
      })
    }
  }
  const end = event => { pointers.current.delete(event.pointerId); gesture.current = null }
  const save = async () => {
    setBusy(true); setError('')
    const size = 1 / crop.zoom
    const side = size * Math.min(dimensions.width, dimensions.height)
    try {
      await onSave({ x: clamp(crop.cx - side / dimensions.width / 2, 0, 1 - side / dimensions.width), y: clamp(crop.cy - side / dimensions.height / 2, 0, 1 - side / dimensions.height), size })
    } catch (failure) { setError(failure.message); setBusy(false) }
  }
  const side = dimensions ? Math.min(dimensions.width, dimensions.height) / crop.zoom : 1
  const imageStyle = dimensions ? { width: `${dimensions.width / side * 100}%`, height: `${dimensions.height / side * 100}%`, left: `${50 - crop.cx * dimensions.width / side * 100}%`, top: `${50 - crop.cy * dimensions.height / side * 100}%` } : { visibility: 'hidden' }
  return createPortal(<div className="cv-modal-backdrop" onClick={event => { if (event.target === event.currentTarget) cancel() }}>
    <section className="cv-crop-dialog" role="dialog" aria-modal="true" aria-labelledby="cv-crop-title" aria-describedby="cv-crop-help" ref={dialogRef} tabIndex={-1}>
      <div className="cv-inspector-head"><h3 id="cv-crop-title">Recadrer la photo</h3><button type="button" className="btn cv-icon" aria-label="Fermer le recadrage" disabled={busy} onClick={cancel}>×</button></div>
      <p id="cv-crop-help" className="cv-help">Glisse l’image pour la placer. Zoome avec le curseur, la molette ou deux doigts.</p>
      <div className="cv-crop-area" ref={viewportRef} onPointerDown={begin} onPointerMove={move} onPointerUp={end} onPointerCancel={end} onLostPointerCapture={end}>
        <img src={source.url} alt="Photo à recadrer" draggable="false" style={imageStyle} onLoad={event => setDimensions({ width: event.currentTarget.naturalWidth, height: event.currentTarget.naturalHeight })} onError={() => { setLoadFailed(true); setError('Cette image ne peut pas être ouverte. Choisis un JPG, PNG ou WebP.') }} />
        <div className={`cv-crop-mask cv-photo-shape-${shape}`} />
      </div>
      <label className="layout-field"><span className="cv-control-label">Zoom <output>{crop.zoom.toFixed(1)}×</output></span><input type="range" min="1" max="4" step="0.01" value={crop.zoom} disabled={!dimensions || busy} onChange={event => setCrop(current => bounded(current, { zoom: Number(event.target.value) }))} /></label>
      <div className="cv-crop-footer"><div className={`cv-crop-result cv-photo-shape-${shape}`} aria-label="Aperçu du cadrage">{dimensions && <img src={source.url} alt="Rendu de la photo" style={imageStyle} />}</div>
        <div className="cv-move-actions" aria-label="Déplacer le cadrage au clavier">{[['←', -1, 0, 'gauche'], ['↑', 0, -1, 'haut'], ['↓', 0, 1, 'bas'], ['→', 1, 0, 'droite']].map(([icon, dx, dy, label]) => <button type="button" className="btn cv-icon" key={label} aria-label={`Déplacer l’image vers ${label}`} disabled={!dimensions || busy} onClick={() => setCrop(current => bounded(current, { cx: current.cx - dx * 0.02, cy: current.cy - dy * 0.02 }))}>{icon}</button>)}</div>
      </div>
      {error && <p role="alert" className="message-error">{error}</p>}
      <div className="cv-crop-actions"><button type="button" className="btn" onClick={cancel} disabled={busy}>Annuler</button><button type="button" className="btn btn-primary" onClick={save} disabled={!dimensions || busy || loadFailed}>{busy ? 'Envoi…' : 'Valider le cadrage'}</button></div>
    </section>
  </div>, document.body)
}
