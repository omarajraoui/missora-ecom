import { useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { placeTextToolbar } from './cvText'

export default function CvInlineToolbar({ pageRef, rootRef, target, editing, children, onFinish, onCancel, onEnter, onLeave }) {
  const toolsRef = useRef(null)
  const [position, setPosition] = useState(null)
  const frame = pageRef.current?.parentElement
  useLayoutEffect(() => {
    if (!frame) return
    const anchor = editing ? pageRef.current.querySelector('.cv-text-editing') : target?.querySelector('.cv-text')
    if (!anchor) return
    const tools = toolsRef.current
    const canvas = frame.closest('.cv-canvas-scroll')
    let request
    const update = () => {
      const paper = frame.getBoundingClientRect()
      const scroll = canvas.getBoundingClientRect()
      const viewport = window.visualViewport
      const mainTools = rootRef.current.closest('.layout-panel')?.querySelector('.cv-toolbar')?.getBoundingClientRect()
      const bounds = {
        left: Math.max(paper.left, scroll.left, viewport?.offsetLeft || 0) + 4,
        right: Math.min(paper.right, scroll.right, (viewport?.offsetLeft || 0) + (viewport?.width || window.innerWidth)) - 4,
        top: Math.max(paper.top, scroll.top, viewport?.offsetTop || 0, mainTools?.bottom || 0) + 4,
        bottom: Math.min(paper.bottom, scroll.bottom, (viewport?.offsetTop || 0) + (viewport?.height || window.innerHeight)) - 4,
      }
      const placed = placeTextToolbar(anchor.getBoundingClientRect(), bounds, tools.getBoundingClientRect())
      const next = placed ? { left: placed.left - paper.left, top: placed.top - paper.top, maxWidth: placed.maxWidth } : null
      setPosition(current => JSON.stringify(current) === JSON.stringify(next) ? current : next)
    }
    const schedule = () => { cancelAnimationFrame(request); request = requestAnimationFrame(update) }
    const observer = new ResizeObserver(schedule)
    for (const element of [anchor, frame, canvas, tools]) observer.observe(element)
    window.addEventListener('scroll', schedule, true)
    window.addEventListener('resize', schedule)
    window.visualViewport?.addEventListener('resize', schedule)
    window.visualViewport?.addEventListener('scroll', schedule)
    pageRef.current.addEventListener('input', schedule)
    pageRef.current.addEventListener('paste', schedule)
    const page = pageRef.current
    update()
    return () => {
      observer.disconnect()
      cancelAnimationFrame(request)
      window.removeEventListener('scroll', schedule, true)
      window.removeEventListener('resize', schedule)
      window.visualViewport?.removeEventListener('resize', schedule)
      window.visualViewport?.removeEventListener('scroll', schedule)
      page.removeEventListener('input', schedule)
      page.removeEventListener('paste', schedule)
    }
  }, [frame, pageRef, rootRef, target, editing, children])
  if (!frame) return null
  return createPortal(<div ref={toolsRef} className="cv-floating-tools" role="toolbar" aria-label="Outils du texte" aria-hidden={!position}
    style={{ left: position?.left || 0, top: position?.top || 0, maxWidth: position?.maxWidth || '100%', visibility: position ? 'visible' : 'hidden' }}
    onPointerEnter={onEnter} onPointerLeave={onLeave} onPointerDown={event => event.preventDefault()} onClick={event => event.stopPropagation()}
    onBlur={event => { if (editing && !event.relatedTarget?.closest('.cv-floating-tools, .cv-text-editing')) onFinish() }}
    onKeyDown={event => { if (editing && event.key === 'Escape') { event.preventDefault(); onCancel() } }}>
    {editing && <><button type="button" aria-label="Valider le texte" title="Valider · Entrée" onClick={onFinish}>✓</button><button type="button" aria-label="Annuler la modification" title="Annuler · Échap" onClick={onCancel}>×</button></>}
    {children}
  </div>, frame)
}
