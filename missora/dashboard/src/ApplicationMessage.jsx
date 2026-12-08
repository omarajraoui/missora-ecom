import { useEffect, useLayoutEffect, useRef, useState } from 'react'

const pad = value => String(value).padStart(2, '0')
export const languageLabel = language => language === 'en' ? 'Anglais' : 'Français'

export function DocumentLanguageField({ value, onChange, detected }) {
  return <label className="form-label document-language">
    Langue de la candidature
    <select className="field" value={value} onChange={event => onChange(event.target.value)}>
      <option value="">Automatique{detected && ` (${languageLabel(detected).toLowerCase()})`}</option>
      <option value="fr">Français</option>
      <option value="en">Anglais</option>
    </select>
  </label>
}

export function todayIso() {
  const now = new Date()
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

export function formatDay(iso) {
  if (!iso) return ''
  const [year, month, day] = iso.split('-').map(Number)
  return new Date(year, month - 1, day).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long' })
}

// Opening an offer link proves nothing: only this explicit confirmation records a send.
export function SentConfirmation({ application, onConfirm }) {
  const sentAt = application?.sent_at
  const [date, setDate] = useState(sentAt || todayIso())
  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => { setDate(sentAt || todayIso()) }, [sentAt])

  if (sentAt && !editing) return <div className="sent-box">
    <p className="sent-summary">
      Envoyée le {formatDay(sentAt)}
      {application.follow_up_date && <>. Relance prévue le {formatDay(application.follow_up_date)}</>}
      {application.followed_up_at && <>. Relancée le {formatDay(application.followed_up_at)}</>}
    </p>
    <button className="link-button" onClick={() => setEditing(true)}>Modifier la date</button>
  </div>

  const submit = async event => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await onConfirm(date)
      setEditing(false)
    } catch (failure) {
      setError(failure.message || "Impossible d'enregistrer l'envoi")
    } finally {
      setBusy(false)
    }
  }
  return <form className="sent-box" onSubmit={submit}>
    <label className="sent-date">
      <span>Date d'envoi</span>
      <input className="field" type="date" required max={todayIso()} value={date} disabled={busy} onChange={event => setDate(event.target.value)} />
    </label>
    <button className="btn" type="submit" disabled={busy}>{busy ? 'Enregistrement…' : sentAt ? 'Enregistrer la date' : "J'ai envoyé ma candidature"}</button>
    {editing && <button className="btn" type="button" disabled={busy} onClick={() => { setDate(sentAt); setEditing(false); setError('') }}>Annuler</button>}
    {!sentAt && <p className="message-hint">À confirmer une fois envoyée au recruteur. Ouvrir le lien ne compte pas comme un envoi.</p>}
    {error && <div role="alert" className="message-error">{error}. Réessaie.</div>}
  </form>
}

export function ApplicationMessage({ offer, apiFetch, initialMessage = '' }) {
  const [message, setMessage] = useState(initialMessage)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [revision, setRevision] = useState(0)
  const context = JSON.stringify(Object.fromEntries(['title', 'company', 'description', 'url', 'source', 'language', 'document_language', 'location'].map(key => [key, offer?.[key] || ''])))
  useEffect(() => {
    if (!revision) return
    const controller = new AbortController()
    setBusy(true)
    setError('')
    setNotice('')
    apiFetch('/api/application-message', { method: 'POST', body: JSON.stringify({ offer: JSON.parse(context) }), signal: controller.signal })
      .then(async response => { const data = await response.json(); if (!response.ok) throw new Error(data.error || 'Message indisponible'); return data })
      .then(data => { if (!controller.signal.aborted) setMessage(data.message) })
      .catch(error => { if (error.name !== 'AbortError') setError(error.message) })
      .finally(() => { if (!controller.signal.aborted) setBusy(false) })
    return () => controller.abort()
  }, [context, revision, apiFetch])

  const save = async () => {
    setBusy(true); setError(''); setNotice('')
    try {
      const response = await apiFetch('/api/application-message', { method: 'PUT', body: JSON.stringify({ offer: JSON.parse(context), message }) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || "Impossible d'enregistrer")
      setNotice('Message enregistré')
    } catch (error) { setError(error.message || 'Copie impossible : sélectionne et copie le texte ci-dessous.') }
    finally { setBusy(false) }
  }
  const copy = async () => {
    setError('')
    try { await navigator.clipboard.writeText(message); setNotice('Message copié. Pense à enregistrer tes modifications si nécessaire.') }
    catch { setError('Copie impossible : sélectionne et copie le texte ci-dessous.') }
  }
  return <section className="message-box" onClick={event => event.stopPropagation()}>
    <button className="btn" disabled={busy} onClick={() => setRevision(value => value + 1)}>{revision ? 'Préparer à nouveau le message' : 'Préparer le message'}</button>
    <label className="message-label">
      Message de candidature
      <textarea className="field" aria-label="Message de candidature" rows={5} maxLength={3000} value={message} disabled={busy}
        onChange={event => { setMessage(event.target.value); setNotice('Modifications non enregistrées') }}
        placeholder="Prépare un message ou écris le tien ici…" />
    </label>
    <div className="message-row">
      <button className="btn btn-small" disabled={busy || !message.trim()} onClick={copy}>Copier le message</button>
      <button className="btn btn-small" disabled={busy || !message.trim()} onClick={save}>Enregistrer</button>
      <span className="message-hint"><span className="figure">{message.length}</span> caractères · À relire avant envoi</span>
    </div>
    <div role="status" className="message-status">{busy ? 'Préparation ou enregistrement en cours…' : notice}</div>
    {error && <div role="alert" className="message-error">{error} <button className="link-button" onClick={() => setRevision(value => value + 1)}>Réessayer</button></div>}
  </section>
}

// Links come from scraped pages: anything but web and mail links is ignored.
const isOpenable = url => {
  try { return ['http:', 'https:', 'mailto:'].includes(new URL(url).protocol) }
  catch { return false }
}

export function applyHref(offer) {
  const resolved = offer.resolution_status === 'resolved' && isOpenable(offer.apply_url)
  const href = resolved ? offer.apply_url : (isOpenable(offer.source_url) ? offer.source_url : offer.url)
  return { href: isOpenable(href) ? href : '', resolved }
}

function ApplyLink({ offer }) {
  const { href, resolved } = applyHref(offer)
  if (!href) return null
  let label = 'Ouvrir l’offre source ↗'
  if (resolved) label = /^mailto:/i.test(href) ? 'Postuler par e-mail ↗' : 'Postuler ↗'
  else if (!offer.resolution_status) label = 'Ouvrir l’offre et postuler ↗'
  const domain = /^mailto:/i.test(href) ? 'E-mail' : new URL(href).hostname
  return <div className="apply-destination"><a className="btn btn-primary" href={href} target="_blank" rel="noopener noreferrer">{label}</a><p className="message-hint">{domain} · Nouvel onglet{resolved ? '' : ' · Page où postuler non vérifiée'}</p></div>
}

function ResolutionDetails({ offer }) {
  const chain = offer.resolution_chain || []
  if (!offer.resolution_reason && chain.length < 2) return null
  return <div className="resolution">
    {offer.resolution_reason && <p>{offer.resolution_reason}{offer.resolution_status !== 'resolved' && ". On n'a pas trouvé la page finale : ouvre l'offre source dans ton navigateur. Un compte peut être nécessaire."}</p>}
    {chain.length > 1 && <details>
      <summary>Parcours du lien (<span className="figure">{chain.length}</span> pages)</summary>
      <ol>{chain.map((url, index) => <li key={index}>{url}</li>)}</ol>
    </details>}
  </div>
}

export function OfferApplicationModal({ offer, apiFetch, onClose, onGenerate, onPreview, application, onConfirmSent }) {
  const overlayRef = useRef(null)
  const dialogRef = useRef(null)
  const [language, setLanguage] = useState(application?.offer?.document_language || '')
  const documentsReady = Boolean(application?.cv_url && application?.letter_url)
  const applicationOffer = { ...offer, document_language: language }
  useLayoutEffect(() => {
    const previous = document.activeElement
    const y = window.scrollY
    const body = document.body
    const original = { position: body.style.position, top: body.style.top, width: body.style.width, overflow: body.style.overflow }
    const siblings = [...overlayRef.current.parentElement.children].filter(el => el !== overlayRef.current)
    const inert = siblings.map(el => el.inert)
    siblings.forEach(el => { el.inert = true })
    Object.assign(body.style, { position: 'fixed', top: `-${y}px`, width: '100%', overflow: 'hidden' })
    dialogRef.current.querySelector('button').focus({ preventScroll: true })
    const contain = event => {
      if (!dialogRef.current.contains(event.target)) dialogRef.current.querySelector('button').focus({ preventScroll: true })
    }
    document.addEventListener('focusin', contain)
    return () => {
      document.removeEventListener('focusin', contain)
      siblings.forEach((el, i) => { el.inert = inert[i] })
      Object.assign(body.style, original)
      window.scrollTo(0, y)
      if (previous?.isConnected) previous.focus({ preventScroll: true })
    }
  }, [])
  const trapTab = event => {
    if (event.key !== 'Tab') return
    const items = [...dialogRef.current.querySelectorAll('button:not(:disabled),a[href],textarea:not(:disabled),input:not(:disabled),select:not(:disabled),summary,[tabindex="0"]')].filter(el => el.getClientRects().length)
    const first = items[0], last = items[items.length - 1]
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
  }
  useEffect(() => {
    const escape = event => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [onClose])
  const reasons = offer.fit_reasons || []
  return <div ref={overlayRef} role="presentation" className="dialog-overlay" onClick={onClose}>
    <div ref={dialogRef} onKeyDown={trapTab} role="dialog" aria-modal="true" aria-label="Préparer la candidature" className="dialog" onClick={event => event.stopPropagation()}>
      <div className="dialog-head">
        <h2 className="dialog-title">{offer.title}</h2>
        <button className="btn btn-small" onClick={onClose}>Fermer</button>
      </div>
      <p className="dialog-sub">{[offer.company, offer.location].filter(Boolean).join(' · ')}</p>
      {reasons.length > 0 && <p className="dialog-sub"><strong style={{ fontWeight: 600, color: 'var(--ink)' }}>Pourquoi cette offre :</strong> {reasons.join(' · ')}</p>}
      {offer.fit_gaps?.filter(gap => gap !== offer.location_warning && !offer.fit_to_confirm?.includes(gap)).length > 0 && <p className="dialog-gaps">{offer.fit_gaps.filter(gap => gap !== offer.location_warning && !offer.fit_to_confirm?.includes(gap)).join(' · ')}</p>}
      {offer.location_warning && <p className="dialog-gaps" role="note">{offer.location_warning}</p>}
      {offer.fit_to_confirm?.length > 0 && <section className="dialog-sub"><strong>À confirmer sur l'offre source :</strong><ul>{offer.fit_to_confirm.map(item => <li key={item}>{item}</li>)}</ul></section>}
      <div className="dialog-actions">
        <ApplyLink offer={offer} />
      </div>
      <DocumentLanguageField value={language} onChange={setLanguage} detected={offer.detected_language} />
      <div className="dialog-actions">
        {documentsReady && onPreview && <button className="btn" onClick={() => { onClose(); onPreview(offer, application) }}>Voir le CV et la lettre</button>}
        {onGenerate && <button className="btn" onClick={() => {
          onClose()
          onGenerate({ ...applicationOffer, _replace_application_id: application?.id })
        }}>{documentsReady ? 'Régénérer le CV et la lettre' : 'Générer le CV et la lettre'}</button>}
      </div>
      {onConfirmSent && <SentConfirmation application={application} onConfirm={date => onConfirmSent(offer, date)} />}
      <ApplicationMessage key={language} offer={applicationOffer} apiFetch={apiFetch} />
      <ResolutionDetails offer={offer} />
    </div>
  </div>
}
