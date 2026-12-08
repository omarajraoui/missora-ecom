import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import useCvDialog from './useCvDialog'
import CvInlineToolbar from './CvInlineToolbar'
import { headerSource, headerText, normalizedText, textError } from './cvText'
import { boundPhotoOffset, dragPhotoOffset, photoCenterMm } from './cvPhoto'

const BLOCKS = { summary: 'Profil', experiences: 'Expérience professionnelle', education: 'Formation', skills: 'Compétences techniques', languages: 'Langues' }
const FONT_FAMILIES = { lato: 'Lato', roboto: 'Roboto', sourcesanspro: 'Source Sans 3', opensans: 'Open Sans', raleway: 'Raleway' }

function EditableText({ path, value, label, max = 120, editor }) {
  const ref = useRef(null)
  const done = useRef(false)
  const restoreFocus = useRef(false)
  const active = editor?.editing && JSON.stringify(editor.editing.path) === JSON.stringify(path) && !editor.mobile
  useEffect(() => {
    if (!active) {
      if (restoreFocus.current) { ref.current?.focus({ preventScroll: true }); restoreFocus.current = false }
      return
    }
    done.current = false
    ref.current.focus({ preventScroll: true })
    const range = document.createRange()
    range.selectNodeContents(ref.current)
    const selection = window.getSelection()
    selection.removeAllRanges()
    selection.addRange(range)
  }, [active])
  if (!editor) return value
  const finish = () => {
    if (done.current) return
    if (editor.commit(ref.current.textContent)) done.current = true
    else ref.current.focus({ preventScroll: true })
  }
  return active ? <span key="editing" ref={ref} className="cv-text cv-text-editing" role="textbox" aria-label={label} aria-multiline="false" aria-invalid={!!editor.editing.error} aria-describedby={editor.editing.error ? 'cv-text-error' : undefined}
    contentEditable="plaintext-only" suppressContentEditableWarning onClick={event => event.stopPropagation()} onPointerDown={event => event.stopPropagation()}
    onBlur={event => { if (!event.relatedTarget?.closest('.cv-floating-tools')) finish() }} onKeyDown={event => {
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); done.current = true; restoreFocus.current = true; editor.cancel() }
      else if (event.key === 'Enter' && !event.nativeEvent.isComposing) { event.preventDefault(); event.stopPropagation(); restoreFocus.current = true; finish() }
    }} onPaste={event => {
      event.preventDefault()
      const selection = window.getSelection()
      if (!selection.rangeCount) return
      const range = selection.getRangeAt(0)
      range.deleteContents()
      const node = document.createTextNode(normalizedText(event.clipboardData.getData('text/plain')))
      range.insertNode(node); range.setStartAfter(node); range.collapse(true)
      selection.removeAllRanges(); selection.addRange(range)
    }}>{value}</span> : <span key="reading" ref={ref} className="cv-text" data-cv-text={JSON.stringify(path)} role="button" tabIndex={0} aria-label={`Modifier ${label}`} onPointerDown={event => event.stopPropagation()}
    onClick={event => { event.stopPropagation(); editor.start({ path, value: String(value || ''), label, max }) }}
    onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); event.stopPropagation(); editor.start({ path, value: String(value || ''), label, max }) } }}>{value || <span className="cv-text-placeholder">{label}</span>}</span>
}

function BlockContent({ block, truth, focus = 'react', editor, selectedExperience, selectExperience, bulletActions, editing }) {
  if (!truth) return <p>Chargement du profil…</p>
  const text = (path, value, label, max) => <EditableText path={path} value={value} label={label} max={max} editor={editor} />
  if (block === 'summary') return <p>{text(['summary', focus], headerText(truth, focus, 'summary'), 'le résumé', 600)}</p>
  if (block === 'experiences') return <>{(truth.experiences || []).map(exp => <div className={`cv-entry${selectedExperience === exp.id ? ' cv-entry-selected' : ''}`} key={exp.id} onClick={() => selectExperience?.(exp.id)}>
    <strong>{text(['experiences', exp.id, 'company'], exp.company, 'l’entreprise')}</strong>
    <div className="cv-entry-meta">{text(['experiences', exp.id, 'date_start'], exp.date_start, 'la date de début', 60)} – {text(['experiences', exp.id, 'date_end'], exp.date_end, 'la date de fin', 60)} · {text(['experiences', exp.id, 'location'], exp.location, 'le lieu')}</div>
    <em>{text(['experiences', exp.id, 'title'], exp.titles?.tech, 'l’intitulé du poste')}</em>
    <ul data-cv-bullet-list={exp.id}>{(exp.bullets_pool?.tech || []).map((bullet, i, bullets) => <li key={i} data-cv-bullet={i}>
      {text(['experiences', exp.id, 'bullets', i], bullet, `la réalisation ${i + 1}`, 300)}
      {bulletActions?.(exp, i, bullets.length)}
    </li>)}
      {editing?.op === 'insert' && editing.path[1] === exp.id && !editor?.mobile && <li>{text(editing.path, '', 'la nouvelle réalisation', 300)}</li>}
    </ul>
    {editor && selectedExperience === exp.id && <button type="button" className="cv-add-bullet" onClick={event => { event.stopPropagation(); editor.start({ op: 'insert', path: ['experiences', exp.id, 'bullets', exp.bullets_pool?.tech?.length || 0], value: '', label: 'la nouvelle réalisation', max: 300 }) }}>+ Ajouter une réalisation</button>}
  </div>)}</>
  if (block === 'education') return <>{(truth.education || []).filter(edu => !truth.document_preferences?.omit_education_ids?.includes(edu.id)).map(edu => <div className="cv-entry" key={edu.id}>
    <strong>{text(['education', edu.id, edu.school_short ? 'school_short' : 'school'], edu.school_short || edu.school, 'l’école')}</strong>
    <div className="cv-entry-meta">{text(['education', edu.id, 'date_start'], edu.date_start, 'le début de formation', 60)} – {text(['education', edu.id, 'date_end'], edu.date_end, 'la fin de formation', 60)}</div>
    <em>{text(['education', edu.id, 'degree'], edu.degree, 'le diplôme')}</em>
  </div>)}</>
  if (block === 'skills') return <>{Object.entries(truth.skills?.tech || {}).map(([category, skills]) => <p key={category}><strong>{text(['skills', category, 'category'], category, 'la catégorie', 60)} : </strong>{text(['skills', category], Array.isArray(skills) ? skills.join(', ') : skills, 'les compétences', 600)}</p>)}</>
  return <p>{(truth.profile?.languages || []).map((lang, i) => <span key={i}>{i > 0 && ' · '}{text(['languages', i, 'lang'], lang.lang, 'la langue', 60)} ({text(['languages', i, 'level'], lang.level, 'le niveau', 60)})</span>)}</p>
}

function useLayoutDrag(onDrop, rootRef, inspectorRef) {
  const [drag, setDrag] = useState(null)
  const cleanup = useRef(null)
  const suppressClick = useRef(false)
  useEffect(() => () => cleanup.current?.(), [])
  const start = (event, block) => {
    suppressClick.current = false
    if (!event.target.closest('[data-cv-handle]') || event.target.closest('[data-cv-resize]')) return
    event.stopPropagation()
    if (event.button > 0 || (event.target.closest('button') && !event.target.closest('[data-cv-handle]'))) return
    cleanup.current?.()
    const origin = { x: event.clientX, y: event.clientY }
    const rect = event.currentTarget.getBoundingClientRect()
    const touch = event.pointerType === 'touch'
    let active = false
    let live = null
    let timer
    let frame
    const locate = (x, y) => {
      const hit = document.elementFromPoint(x, y)
      if (!rootRef.current?.contains(hit) && !inspectorRef.current?.contains(hit)) return null
      if (typeof block === 'object') {
        const list = hit?.closest('[data-cv-bullet-list]')
        if (list?.dataset.cvBulletList !== block.experience) return null
        const rows = [...list.querySelectorAll('[data-cv-bullet]')]
        let insertAt = rows.findIndex(row => y < row.getBoundingClientRect().top + row.getBoundingClientRect().height / 2)
        if (insertAt < 0) insertAt = rows.length
        return { index: Math.max(0, insertAt - (insertAt > block.index ? 1 : 0)) }
      }
      const column = hit?.closest('[data-cv-column]')
      if (!column) return null
      const children = [...column.querySelectorAll('[data-cv-block]')].filter(el => el.dataset.cvBlock !== block)
      const before = children.find(el => y < el.getBoundingClientRect().top + el.getBoundingClientRect().height / 2)?.dataset.cvBlock || null
      return { column: column.dataset.cvColumn, before }
    }
    const update = (x, y) => {
      live = { block, x, y, dx: origin.x - rect.left, dy: origin.y - rect.top, width: Math.min(rect.width, 340), target: locate(x, y) }
      setDrag(live)
    }
    const autoScroll = () => {
      if (!active || !live) return
      const sheet = inspectorRef.current?.contains(document.elementFromPoint(live.x, live.y)) ? inspectorRef.current : null
      const bounds = sheet?.getBoundingClientRect()
      const delta = live.y < (bounds ? bounds.top + 40 : 90) ? -10 : live.y > (bounds ? bounds.bottom - 40 : window.innerHeight - 90) ? 10 : 0
      if (delta) { (sheet || window).scrollBy(0, delta); update(live.x, live.y) }
      frame = requestAnimationFrame(autoScroll)
    }
    const begin = (x, y) => {
      active = true
      suppressClick.current = true
      update(x, y)
      navigator.vibrate?.(8)
      frame = requestAnimationFrame(autoScroll)
    }
    const move = e => {
      if (!active) {
        const distance = Math.hypot(e.clientX - origin.x, e.clientY - origin.y)
        if (touch) { if (distance > 10) finish(); return }
        if (distance < 6) return
        begin(e.clientX, e.clientY)
      }
      e.preventDefault()
      update(e.clientX, e.clientY)
    }
    const stopScroll = e => { if (active) e.preventDefault() }
    const finish = () => {
      clearTimeout(timer)
      cancelAnimationFrame(frame)
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', up)
      window.removeEventListener('pointercancel', finish)
      window.removeEventListener('touchmove', stopScroll)
      window.removeEventListener('keydown', keydown)
      window.removeEventListener('blur', finish)
      cleanup.current = null
      const result = active ? live : null
      active = false
      setDrag(null)
      setTimeout(() => { suppressClick.current = false }, 0)
      return result
    }
    const up = () => { const result = finish(); if (result?.target) onDrop(result.block, result.target) }
    const keydown = e => { if (e.key === 'Escape') { e.preventDefault(); finish() } }
    if (touch) timer = setTimeout(() => begin(origin.x, origin.y), 300)
    window.addEventListener('pointermove', move, { passive: false })
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', finish)
    window.addEventListener('touchmove', stopScroll, { passive: false })
    window.addEventListener('keydown', keydown)
    window.addEventListener('blur', finish)
    cleanup.current = finish
  }
  return { drag, start, suppressClick }
}

export default function CvVisualEditor({ layout, setLayout, truth, photoUrl, uploadPhoto, photoError, recropPhoto, photoBusy, pageSettings, zoom, view, pdf, beginGesture, endGesture, onPhotoMove, editText, textBusy, undo, redo, canUndo, canRedo, focus, setFocus }) {
  const [selected, setSelected] = useState('experiences')
  const [selectedExperience, setSelectedExperience] = useState(null)
  const [editing, setEditing] = useState(null)
  const [inspectorOpen, setInspectorOpen] = useState(false)
  const [announcement, setAnnouncement] = useState('')
  const [fitScale, setFitScale] = useState(1)
  const [mobile, setMobile] = useState(() => window.matchMedia('(max-width: 768px)').matches)
  const scale = mobile || zoom === 'fit' ? fitScale : Number(zoom)
  const inspectorRef = useRef(null)
  const resizeCleanup = useRef(null)
  const photoCleanup = useRef(null)
  const [photoDrag, setPhotoDrag] = useState(null)
  const [hoveredBullet, setHoveredBullet] = useState(null)
  const toolsClose = useRef(null)
  const keepTools = () => clearTimeout(toolsClose.current)
  const hideTools = () => { keepTools(); toolsClose.current = setTimeout(() => setHoveredBullet(null), 180) }
  useEffect(() => () => clearTimeout(toolsClose.current), [])
  const closeInspector = useCallback(() => { setInspectorOpen(false); setEditing(null) }, [])
  useCvDialog(inspectorRef, inspectorOpen && mobile, closeInspector)
  useEffect(() => {
    const query = window.matchMedia('(max-width: 768px)')
    const update = () => setMobile(query.matches)
    query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [])
  useEffect(() => () => { resizeCleanup.current?.(); photoCleanup.current?.() }, [])
  useEffect(() => { photoCleanup.current?.() }, [view, scale, layout])
  const [pageHeight, setPageHeight] = useState(1123)
  const stageRef = useRef(null)
  const rootRef = useRef(null)
  const pageRef = useRef(null)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setFitScale(Math.min(1, Math.max(0.1, (entry.contentRect.width - 24) / 794))))
    observer.observe(stageRef.current)
    const pageObserver = new ResizeObserver(([entry]) => setPageHeight((entry.borderBoxSize?.[0]?.blockSize || entry.contentRect.height)))
    pageObserver.observe(pageRef.current)
    return () => { observer.disconnect(); pageObserver.disconnect() }
  }, [])
  const title = block => layout.titles[block] || BLOCKS[block]
  const moveBlock = (block, target) => {
    if (typeof block === 'object') {
      if (block.index !== target.index) editText({ op: 'move', path: ['experiences', block.experience, 'bullets', block.index], value: target.index })
      setAnnouncement('Réalisation déplacée.')
    } else {
      setLayout(current => {
        const main = current.main.filter(b => b !== block)
        const side = current.side.filter(b => b !== block)
        const column = target.column === 'side' && current.columns === 2 ? side : main
        const index = target.before ? column.indexOf(target.before) : -1
        column.splice(index < 0 ? column.length : index, 0, block)
        return { ...current, main, side }
      })
      setAnnouncement(`${title(block)} déplacé dans la colonne ${target.column === 'side' ? 'latérale' : 'principale'}.`)
    }
  }
  const { drag, start, suppressClick } = useLayoutDrag(moveBlock, rootRef, inspectorRef)
  const savePhotoOffset = offset => {
    const next = { ...layout, photo_offset: boundPhotoOffset(layout, offset) }
    const current = boundPhotoOffset(layout)
    if (current.x_mm === next.photo_offset.x_mm && current.y_mm === next.photo_offset.y_mm) return
    setLayout(next)
    onPhotoMove?.(next)
  }
  const movePhoto = event => {
    if (event.button > 0 || event.target.closest('[data-cv-resize]')) return
    event.preventDefault()
    event.stopPropagation()
    photoCleanup.current?.()
    suppressClick.current = false
    const handle = event.currentTarget
    const pointer = event.pointerId
    const x = event.clientX, y = event.clientY
    const pageWidth = pageRef.current.getBoundingClientRect().width
    const origin = boundPhotoOffset(layout)
    let offset = origin, moved = false, finished = false
    const move = next => {
      if (next.pointerId !== pointer) return
      if (!moved && Math.hypot(next.clientX - x, next.clientY - y) < 3) return
      moved = true
      suppressClick.current = true
      offset = dragPhotoOffset(layout, origin, next.clientX - x, next.clientY - y, pageWidth)
      setPhotoDrag(offset)
    }
    const finish = commit => {
      if (finished) return
      finished = true
      handle.removeEventListener('pointermove', move)
      handle.removeEventListener('pointerup', up)
      handle.removeEventListener('pointercancel', cancel)
      handle.removeEventListener('lostpointercapture', cancel)
      window.removeEventListener('keydown', keydown)
      window.removeEventListener('blur', cancel)
      photoCleanup.current = null
      if (handle.hasPointerCapture(pointer)) handle.releasePointerCapture(pointer)
      setPhotoDrag(null)
      if (commit && moved && (offset.x_mm !== origin.x_mm || offset.y_mm !== origin.y_mm)) {
        savePhotoOffset(offset)
        setAnnouncement('Photo déplacée.')
      }
      setTimeout(() => { suppressClick.current = false }, 0)
    }
    const up = next => { if (next.pointerId === pointer) { move(next); finish(true) } }
    const cancel = () => finish(false)
    const keydown = next => { if (next.key === 'Escape') { next.preventDefault(); cancel() } }
    handle.setPointerCapture(pointer)
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', up)
    handle.addEventListener('pointercancel', cancel)
    handle.addEventListener('lostpointercapture', cancel)
    window.addEventListener('keydown', keydown)
    window.addEventListener('blur', cancel)
    photoCleanup.current = cancel
    setSelected('photo')
  }
  const columnOf = block => layout.side.includes(block) ? 'side' : 'main'
  const visible = column => layout[column].filter(b => !layout.hidden.includes(b))
  const nudge = (block, direction) => {
    const column = columnOf(block)
    const items = visible(column)
    const index = items.indexOf(block)
    if (direction === 'other') {
      moveBlock(block, { column: column === 'main' ? 'side' : 'main', before: null })
    } else {
      if (index + direction < 0 || index + direction >= items.length) return
      moveBlock(block, { column, before: direction === -1 ? items[index - 1] : items[index + 2] || null })
    }
  }
  const keyMove = (e, block) => {
    if (!e.altKey || !['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key)) return
    e.preventDefault()
    if (block === 'photo') {
      const offset = boundPhotoOffset(layout)
      savePhotoOffset({ x_mm: offset.x_mm + (e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0), y_mm: offset.y_mm + (e.key === 'ArrowUp' ? -1 : e.key === 'ArrowDown' ? 1 : 0) })
    }
    else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') nudge(block, e.key === 'ArrowUp' ? -1 : 1)
    else if (layout.columns === 2) moveBlock(block, { column: e.key === 'ArrowLeft' ? 'side' : 'main', before: null })
  }
  const select = block => {
    if (suppressClick.current) return
    if (mobile) {
      const target = block === 'photo' ? rootRef.current?.querySelector('.cv-photo-button') : rootRef.current?.querySelector(`[data-cv-block="${block}"] .cv-section-title`)
      target?.focus({ preventScroll: true })
    }
    setSelected(block)
    setInspectorOpen(true)
  }
  const resizePhoto = event => {
    if (event.button > 0) return
    event.preventDefault()
    event.stopPropagation()
    const handle = event.currentTarget
    const startX = event.clientX
    const startY = event.clientY
    const startSize = layout.photo_size
    const pageWidth = pageRef.current.getBoundingClientRect().width
    const direction = layout.photo === 'right' ? -1 : 1
    let finished = false
    beginGesture()
    handle.setPointerCapture(event.pointerId)
    const move = next => {
      if (next.pointerId !== event.pointerId) return
      const distance = (direction * (next.clientX - startX) + next.clientY - startY) / 2
      const size = Math.max(2, Math.min(4, startSize + distance * 21 / pageWidth))
      setLayout(current => ({ ...current, photo_size: Math.round(size * 10) / 10 }))
    }
    const finish = () => {
      if (finished) return
      finished = true
      handle.removeEventListener('pointermove', move)
      handle.removeEventListener('pointerup', finish)
      handle.removeEventListener('pointercancel', finish)
      handle.removeEventListener('lostpointercapture', finish)
      endGesture()
      resizeCleanup.current = null
    }
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', finish)
    handle.addEventListener('pointercancel', finish)
    handle.addEventListener('lostpointercapture', finish)
    resizeCleanup.current = finish
  }
  const toggleHidden = block => {
    if (block === 'experiences') return
    setLayout(current => ({ ...current, hidden: current.hidden.includes(block) ? current.hidden.filter(b => b !== block) : [...current.hidden, block] }))
  }
  const startEditing = descriptor => {
    if (suppressClick.current || textBusy) return
    const block = descriptor.path[0]
    if (block === 'experiences') setSelectedExperience(descriptor.path[1])
    setSelected(['title', 'profile'].includes(block) ? 'summary' : block === 'languages' ? 'languages' : block)
    setEditing({ ...descriptor, error: '' })
    setInspectorOpen(true)
  }
  const commitText = value => {
    if (!editing) return true
    const error = textError(value, editing.max)
    if (error) { setEditing(current => ({ ...current, error })); return false }
    const clean = normalizedText(value)
    if (editing.path[0] === 'skills' && editing.path[2] === 'category' && clean !== editing.path[1] && Object.hasOwn(truth.skills.tech, clean)) {
      setEditing(current => ({ ...current, error: 'Cette catégorie existe déjà.' })); return false
    }
    if (clean !== editing.value || editing.op === 'insert') editText({ op: editing.op || 'set', path: editing.path, value: clean })
    setEditing(null)
    if (mobile) setInspectorOpen(false)
    return true
  }
  const editor = { editing, mobile, start: startEditing, commit: commitText, cancel: () => setEditing(null) }
  const selectExperience = id => { setSelectedExperience(id); setSelected('experiences') }
  const bulletActions = (exp, index, length, sheet = false) => <div className={sheet ? 'cv-bullet-sheet-actions' : 'cv-bullet-tools'}>
    <button type="button" data-cv-handle aria-label={`Déplacer la réalisation ${index + 1}`} onPointerDown={event => start(event, { experience: exp.id, index })} onClick={event => event.stopPropagation()}>⠿</button>
    <button type="button" aria-label={`Monter la réalisation ${index + 1}`} disabled={index === 0} onClick={event => { event.stopPropagation(); editText({ op: 'move', path: ['experiences', exp.id, 'bullets', index], value: index - 1 }) }}>↑</button>
    <button type="button" aria-label={`Descendre la réalisation ${index + 1}`} disabled={index === length - 1} onClick={event => { event.stopPropagation(); editText({ op: 'move', path: ['experiences', exp.id, 'bullets', index], value: index + 1 }) }}>↓</button>
    <button type="button" aria-label={`Supprimer la réalisation ${index + 1}`} disabled={length <= 1} onClick={event => {
      event.stopPropagation(); editText({ op: 'delete', path: ['experiences', exp.id, 'bullets', index] }); setEditing(null)
      setAnnouncement('Réalisation supprimée. Le bouton Annuler permet de la restaurer.')
    }}><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7" /></svg></button>
  </div>
  const renderColumn = column => {
    const items = visible(column)
    const target = drag?.target?.column === column ? drag.target : null
    return <div className="cv-column" data-cv-column={column} key={column}>
      {items.map(block => <div key={block}>
        {target?.before === block && <div className="cv-insertion" />}
        <div className={`cv-block${selected === block ? ' is-selected' : ''}${drag?.block === block ? ' is-dragging' : ''}`} data-cv-block={block}
          onPointerDown={e => start(e, block)} onClick={e => { if (!e.target.closest('button, [data-cv-text], [contenteditable]')) select(block) }}>
          <span className="cv-selection-label" aria-hidden="true">{title(block)}</span>
          <div className="cv-block-tools">
            <button type="button" data-cv-handle aria-label={`Déplacer ${title(block)}`} aria-describedby="cv-keyboard-help" onClick={() => select(block)} onKeyDown={e => keyMove(e, block)}>⠿</button>
            <button type="button" className="cv-section-title" aria-pressed={selected === block} onClick={() => select(block)} onKeyDown={e => keyMove(e, block)}>{title(block)}</button>
          </div>
          <div className="cv-block-content"><BlockContent block={block} truth={truth} focus={focus} editor={editor} selectedExperience={selectedExperience} selectExperience={selectExperience} editing={editing} /></div>
        </div>
      </div>)}
      {target && !target.before && <div className="cv-insertion" />}
      {!items.length && <div className="cv-empty-column">Dépose un bloc ici</div>}
    </div>
  }
  const selectedColumn = selected !== 'photo' ? visible(columnOf(selected)) : []
  const selectedIndex = selectedColumn.indexOf(selected)
  const profile = truth?.profile || {}
  const photoCenter = photoCenterMm(layout)
  const photoOffset = photoDrag || boundPhotoOffset(layout)
  const set = changes => setLayout(current => ({ ...current, ...changes }))
  const experience = truth?.experiences?.find(exp => exp.id === selectedExperience)
  const toolsExperienceId = editing?.path[0] === 'experiences' && editing.path[2] === 'bullets' ? editing.path[1] : !editing ? hoveredBullet?.experience : null
  const toolsExperience = truth?.experiences?.find(exp => exp.id === toolsExperienceId)
  const toolsIndex = editing ? editing.path[3] : hoveredBullet?.index
  const sourceLabel = field => {
    const path = headerSource(truth, focus, field)
    return path.includes('fr_header_by_focus') ? `base ${focus === 'react' ? 'React' : 'Java'}` : path.includes('fr_header') ? 'base générale' : field === 'summary' ? 'résumé technique du profil' : 'titre du profil'
  }
  const inspector = <aside id="cv-inspector" ref={inspectorRef} tabIndex={-1} className={`cv-inspector${inspectorOpen ? ' is-open' : ''}`} role={mobile ? 'dialog' : undefined} aria-modal={mobile ? true : undefined} aria-label="Inspecteur du CV">
    <div className="cv-sheet-grip" aria-hidden="true" />
    <div className="cv-inspector-head"><h3>{selected === 'photo' ? 'Photo' : title(selected)}</h3><button type="button" className="btn cv-icon cv-inspector-close" aria-label="Fermer l’inspecteur" onClick={closeInspector}>×</button></div>
    {mobile && <div className="cv-move-actions"><button type="button" className="btn" disabled={!canUndo} onClick={() => { setEditing(null); undo() }}>↶ Annuler</button><button type="button" className="btn" disabled={!canRedo} onClick={() => { setEditing(null); redo() }}>↷ Rétablir</button></div>}
    {editing && <div className="cv-text-inspector">
      <p className="cv-help">Modifier {editing.label}</p>
      {mobile ? <form key={JSON.stringify(editing.path)} onSubmit={event => { event.preventDefault(); commitText(event.currentTarget.elements.text.value) }}>
        <label className="layout-field">Texte<textarea name="text" className="input" autoFocus rows={editing.max > 120 ? 5 : 2} defaultValue={editing.value} aria-invalid={!!editing.error} aria-describedby={editing.error ? 'cv-text-error' : undefined} onKeyDown={event => { if (event.key === 'Enter' && !event.nativeEvent.isComposing) { event.preventDefault(); event.currentTarget.form.requestSubmit() } }} /></label>
        <div className="cv-move-actions"><button type="submit" className="btn btn-primary">Valider</button><button type="button" className="btn" onClick={closeInspector}>Annuler</button></div>
      </form> : <p className="cv-help">Entrée : valider · Échap : annuler</p>}
      {editing.error && <p id="cv-text-error" role="alert" className="message-error">{editing.error}</p>}
    </div>}
    <div className="cv-tool-controls cv-version-control">
      <label className="layout-field">Version du titre et du résumé<select className="select" value={focus} onChange={event => { setEditing(null); setFocus(event.target.value) }}><option value="react">React</option><option value="java">Java</option><option value="general">Générale</option></select></label>
      <small>{focus === 'general' ? 'Version de base générale' : `Version de base pour les offres ${focus === 'react' ? 'React' : 'Java'}`}</small>
      {truth && <small>Titre : {sourceLabel('title')}<br />Résumé : {sourceLabel('summary')}</small>}
    </div>
    {experience && selected === 'experiences' && <details className="cv-tool-section" open><summary>Réalisations · {experience.company}</summary>
      <ol className="cv-bullet-sheet-list" data-cv-bullet-list={experience.id}>{(experience.bullets_pool?.tech || []).map((bullet, index, bullets) => <li key={index} data-cv-bullet={index}>
        <button type="button" className="cv-sheet-text" onClick={() => startEditing({ path: ['experiences', experience.id, 'bullets', index], value: bullet, label: `la réalisation ${index + 1}`, max: 300 })}>{bullet}</button>{bulletActions(experience, index, bullets.length, true)}
      </li>)}</ol>
      <button type="button" className="btn" onClick={() => startEditing({ op: 'insert', path: ['experiences', experience.id, 'bullets', experience.bullets_pool?.tech?.length || 0], value: '', label: 'la nouvelle réalisation', max: 300 })}>+ Ajouter une réalisation</button>
    </details>}
    <label className="layout-field"><span className="cv-sr-only">Élément sélectionné</span><select className="select" value={selected} onChange={event => setSelected(event.target.value)}>{['photo', ...Object.keys(BLOCKS)].map(block => <option key={block} value={block}>{block === 'photo' ? `Photo${layout.photo === 'none' ? ' · masquée' : ''}` : `${title(block)}${layout.hidden.includes(block) ? ' · masqué' : ''}`}</option>)}</select></label>
    <details className="cv-tool-section" open key={selected === 'photo' ? 'no-block' : selected}>
      <summary>Bloc</summary>
      {selected === 'photo' ? <p className="cv-help">Les réglages de l’image sont dans Photo.</p> : <div className="cv-tool-controls">
        <label className="layout-field">Titre de section<input className="input" maxLength={40} value={layout.titles[selected] ?? BLOCKS[selected]} onChange={event => set({ titles: { ...layout.titles, [selected]: event.target.value } })} /></label>
        <label className="cv-switch-row">Visible<input type="checkbox" role="switch" checked={!layout.hidden.includes(selected)} disabled={selected === 'experiences'} onChange={() => toggleHidden(selected)} /></label>
        {selected === 'experiences' && <small>Les expériences restent visibles.</small>}
        <div className="cv-move-actions">
          <button type="button" className="btn cv-icon" title="Monter · Alt + ↑" aria-label="Monter le bloc" disabled={selectedIndex <= 0} onClick={() => nudge(selected, -1)}>↑</button>
          <button type="button" className="btn cv-icon" title="Descendre · Alt + ↓" aria-label="Descendre le bloc" disabled={selectedIndex < 0 || selectedIndex === selectedColumn.length - 1} onClick={() => nudge(selected, 1)}>↓</button>
          {layout.columns === 2 && <button type="button" className="btn cv-icon" title="Changer de colonne" aria-label="Changer de colonne" onClick={() => nudge(selected, 'other')}>⇄</button>}
        </div>
      </div>}
    </details>
    <details className="cv-tool-section" open={selected === 'photo'} key={`photo-${selected}`}>
      <summary>Photo</summary><div className="cv-tool-controls">
        <label className="layout-field">Position<select className="select" value={layout.photo} onChange={event => set({ photo: event.target.value })}><option value="left">À gauche</option><option value="right">À droite</option><option value="none">Masquée</option></select></label>
        <p className="cv-help">Glisse la photo sur la page pour la déplacer. Alt + flèches : ajuster de 1 mm.</p>
        <button type="button" className="btn" disabled={layout.photo === 'none'} onClick={() => savePhotoOffset({ x_mm: 0, y_mm: 0 })}>Recentrer la photo</button>
        <label className="layout-field"><span className="cv-control-label">Taille <output>{Number(layout.photo_size).toFixed(1)} cm</output></span><input type="range" min="2" max="4" step="0.1" value={layout.photo_size} onChange={event => set({ photo_size: Number(event.target.value) })} /></label>
        <div className="segmented" role="group" aria-label="Forme de la photo">{[['round', 'Ronde'], ['square', 'Carrée']].map(([key, label]) => <button type="button" key={key} aria-pressed={layout.photo_shape === key} className={layout.photo_shape === key ? 'is-on' : ''} onClick={() => set({ photo_shape: key })}>{label}</button>)}</div>
        <div className="cv-move-actions"><button type="button" className="btn" disabled={!photoUrl || photoBusy} onClick={recropPhoto}>Recadrer</button><label className="btn cv-upload" tabIndex={0} role="button" onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); event.currentTarget.querySelector('input').click() } }}>Changer<input type="file" accept="image/png,image/jpeg,image/webp" hidden disabled={photoBusy} onChange={uploadPhoto} /></label></div>
        {photoError && <p role="alert" className="message-error">{photoError}</p>}
      </div>
    </details>
    <details className="cv-tool-section"><summary>Page</summary><div className="cv-tool-controls">{pageSettings}</div></details>
  </aside>
  return <div className="cv-editor" ref={rootRef} inert={textBusy} onPointerOver={event => {
    if (mobile || event.pointerType === 'touch' || event.target.closest('.cv-floating-tools')) return
    const row = event.target.closest('[data-cv-bullet]')
    if (!row || !pageRef.current?.contains(row)) return
    keepTools()
    setHoveredBullet(current => current?.node === row ? current : { node: row, index: Number(row.dataset.cvBullet), experience: row.closest('[data-cv-bullet-list]').dataset.cvBulletList })
  }} onPointerOut={event => {
    if (event.relatedTarget?.closest?.('.cv-floating-tools') || event.target.closest('[data-cv-bullet]')?.contains(event.relatedTarget)) return
    hideTools()
  }}>
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Lato:wght@400;700&family=Open+Sans:wght@400;700&family=Raleway:wght@400;700&family=Roboto:wght@400;700&family=Source+Sans+3:wght@400;700&display=swap" />
    <span id="cv-keyboard-help" className="cv-sr-only">Alt + flèches : déplacer. Échap : annuler.</span>
    <button type="button" className="btn cv-mobile-inspect" aria-expanded={inspectorOpen} aria-controls="cv-inspector" onClick={() => setInspectorOpen(true)}>Réglages</button>
    <div className="cv-workspace">
      <div className={`cv-stage cv-view-${view}`} ref={stageRef}>
        <div id="cv-editor-panel" role="tabpanel" aria-labelledby="cv-editor-tab" className="cv-canvas-scroll" hidden={view !== 'editor'}>
        <div className="cv-page-frame" style={{ '--cv-scale': scale, '--cv-height': `${pageHeight}px`, '--cv-width': `${794 * scale}px`, '--cv-hit': `${44 / scale}px`, '--cv-inverse-scale': 1 / scale }}>
          <div ref={pageRef} className={`cv-page cv-density-${layout.density} cv-heading-${layout.heading_style}`} style={{ '--cv-accent': layout.accent, '--cv-side': `${layout.side_ratio}fr`, '--cv-main': `${100 - layout.side_ratio}fr`, '--cv-font': `"${FONT_FAMILIES[layout.font]}", sans-serif` }}>
            <div className={`cv-header cv-photo-${layout.photo} cv-align-${layout.header_align}`} data-cv-header>
              {layout.photo !== 'none' && <div className="cv-photo-zone"><div style={{ '--cv-photo-size': `${layout.photo_size * 794 / 21}px`, '--cv-photo-x': `${(photoCenter.x + photoOffset.x_mm) * 794 / 210}px`, '--cv-photo-y': `${(photoCenter.y + photoOffset.y_mm) * 794 / 210}px` }} className={`cv-photo-wrap${selected === 'photo' ? ' is-selected' : ''}${photoDrag ? ' is-moving' : ''}`} onPointerDown={movePhoto}>
                <button type="button" data-cv-handle className={`cv-photo-button cv-photo-shape-${layout.photo_shape}`} aria-label="Sélectionner ou déplacer la photo" aria-pressed={selected === 'photo'} onClick={() => select('photo')} onKeyDown={e => keyMove(e, 'photo')}>
                  {photoUrl ? <img src={photoUrl} alt="Photo du CV" draggable="false" /> : <span>Ta photo</span>}
                </button>
                <button type="button" data-cv-handle className="cv-photo-grip" aria-label="Déplacer la photo" aria-describedby="cv-keyboard-help" onClick={() => select('photo')} onKeyDown={event => keyMove(event, 'photo')}>⠿</button>
                <span className="cv-selection-label" aria-hidden="true">Photo</span>
                {selected === 'photo' && <button type="button" className="cv-photo-resize" data-cv-resize aria-label="Redimensionner la photo, flèches pour ajuster" title="Tirer pour redimensionner" onPointerDown={resizePhoto} onKeyDown={event => {
                  if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(event.key)) return
                  event.preventDefault()
                  set({ photo_size: Math.round(Math.max(2, Math.min(4, layout.photo_size + (['ArrowRight', 'ArrowUp'].includes(event.key) ? 0.1 : -0.1))) * 10) / 10 })
                }}>↔</button>}
              </div></div>}
              <div className="cv-identity"><h3><EditableText path={['profile', 'name']} value={profile.name} label="le nom" editor={truth ? editor : null} /></h3><p className="cv-job"><EditableText path={['title', focus]} value={truth ? headerText(truth, focus, 'title') : ''} label="le titre du CV" editor={truth ? editor : null} /></p>
                <p className="cv-contact">{[['phone', 'le téléphone'], ['email', 'l’e-mail'], ['location', 'la ville']].map(([field, label], index) => <span key={field}>{index > 0 && ' · '}<EditableText path={['profile', field]} value={profile[field]} label={label} editor={truth ? editor : null} /></span>)}<br /><EditableText path={['profile', 'linkedin']} value={profile.linkedin} label="LinkedIn" editor={truth ? editor : null} /></p>
              </div>
            </div>
            <p className="cv-adaptive-note">Le titre et le résumé s’adaptent à chaque offre · Clique sur un texte pour le modifier.</p>
            <div className={`cv-columns${layout.columns === 2 ? ' cv-two-columns' : ''}`}>
              {layout.columns === 2 && renderColumn('side')}{renderColumn('main')}
            </div>
          </div>
        </div>
        </div>
        <div id="cv-pdf-panel" role="tabpanel" aria-labelledby="cv-pdf-tab" className="cv-pdf-pane" hidden={view !== 'pdf'}>{pdf}</div>
        <p className="cv-help">A4 · Le PDF donne le rendu final.</p>
      </div>
      {!mobile && inspector}
    </div>
    {!mobile && view === 'editor' && !drag && !photoDrag && (editing || hoveredBullet) && <CvInlineToolbar pageRef={pageRef} rootRef={rootRef} target={hoveredBullet?.node} editing={editing}
      onEnter={keepTools} onLeave={hideTools} onFinish={() => commitText(pageRef.current.querySelector('.cv-text-editing')?.textContent || '')} onCancel={() => setEditing(null)}>
      {toolsExperience && toolsIndex < (toolsExperience.bullets_pool?.tech?.length || 0) && bulletActions(toolsExperience, toolsIndex, toolsExperience.bullets_pool.tech.length)}
    </CvInlineToolbar>}
    {mobile && inspectorOpen && createPortal(<div className="cv-sheet-backdrop" onClick={event => { if (event.target === event.currentTarget) closeInspector() }}>{inspector}</div>, document.body)}
    <div className="cv-sr-only" role="status" aria-live="polite">{announcement}</div>
    {drag && createPortal(<div className="cv-drag-copy" aria-hidden="true" style={{ left: drag.x - Math.min(drag.dx, 80), top: drag.y - Math.min(drag.dy, 30), width: drag.width, '--cv-accent': layout.accent }}>
      {typeof drag.block === 'object' ? truth.experiences.find(exp => exp.id === drag.block.experience)?.bullets_pool?.tech?.[drag.block.index] : drag.block === 'photo' ? (photoUrl ? <img src={photoUrl} alt="" /> : 'Photo') : <><strong>{title(drag.block)}</strong><BlockContent block={drag.block} truth={truth} focus={focus} /></>}
    </div>, document.body)}
  </div>
}
