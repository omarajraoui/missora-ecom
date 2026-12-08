import SourceHealth from './SourceHealth'
import { runOfferScan } from './scanClient'
import { requestJson } from './apiRequest'
import { clearCvDrafts } from './cvDraftStorage'
import { useState, useEffect, useMemo, useRef, useCallback } from 'react'
import { useAuth } from './Auth.jsx'
import { localMode } from './supabase'
import { apiFetch, currentWorkspace, authEnabled } from './api'
import Onboarding, { SearchSettings, PersonalData } from './Onboarding.jsx'
import { ApplicationMessage, DocumentLanguageField, OfferApplicationModal, SentConfirmation, applyHref, formatDay, languageLabel, todayIso } from './ApplicationMessage.jsx'
import { Logo } from './Logo.jsx'
import CvVisualEditor from './CvVisualEditor.jsx'
import CvPhotoCrop from './CvPhotoCrop.jsx'
import useCvDraft from './useCvDraft'

const MOBILE_MAX_WIDTH = 768

function useIsMobile() {
  const [isMobile, setIsMobile] = useState(typeof window !== 'undefined' && window.innerWidth <= MOBILE_MAX_WIDTH)
  useEffect(() => {
    const handler = () => setIsMobile(window.innerWidth <= MOBILE_MAX_WIDTH)
    window.addEventListener('resize', handler)
    return () => window.removeEventListener('resize', handler)
  }, [])
  return isMobile
}

const HASH_TABS = { '#offres': 'offers', '#candidatures': 'kanban', '#profil': 'profile', '#templates': 'templates' }

// A plain answer to "should I send this?", computed by verdict() in src/opportunity_fit.py.
const VERDICTS = {
  go: { label: 'Postule', short: 'Postule', tone: 'A' },
  prep: { label: 'Postule, prépare un point', short: 'Prépare', tone: 'B' },
  try: { label: 'Tente ta chance', short: 'Tente', tone: 'B' },
  maybe: { label: 'Hors React/Java', short: 'Hors cible ?', tone: 'B' },
  skip: { label: 'Ne postule pas', short: 'Non', tone: 'C' },
}

function verdictOf(offer) {
  if (VERDICTS[offer.verdict]) return offer.verdict
  // Offers qualified before verdicts existed.
  if (offer.fit_status === 'priority' || offer.fit_tier === 'strong') return (offer.focus_rank ?? 3) < 3 ? 'go' : 'maybe'
  return 'skip'
}
const VERDICT_BAND = { go: 0, prep: 0, try: 1, maybe: 1, skip: 2 }

// The stacks the user favours come first (React, then Java), freelance before
// salaried jobs, then offers within their experience ceiling, then the fit score and freshness.
const byFocus = (a, b) => (Number(!!a._applied) - Number(!!b._applied)) || (VERDICT_BAND[verdictOf(a)] - VERDICT_BAND[verdictOf(b)]) || ((a.focus_rank ?? 3) - (b.focus_rank ?? 3)) || ((a.contract_band ?? 1) - (b.contract_band ?? 1)) || ((a.experience_band ?? 1) - (b.experience_band ?? 1))
  || ((b.opportunity_priority || 0) - (a.opportunity_priority || 0)) || ((b.rate_bonus || 0) - (a.rate_bonus || 0)) || ((a.days_ago ?? 99) - (b.days_ago ?? 99))

function PriorityBadge({ offer, short }) {
  if (!offer.fit_status) return <span />
  const verdict = VERDICTS[verdictOf(offer)]
  return <span className={`prio prio-${verdict.tone}`} title={offer.verdict_reason || undefined}>{short ? verdict.short : verdict.label}</span>
}

function VerdictReason({ offer }) {
  return offer.verdict_reason ? <div className={`verdict-reason verdict-${verdictOf(offer)}`}>{offer.verdict_reason}</div> : null
}

function linkStatus(offer) {
  if (!offer.resolution_status) return null
  if (offer.resolution_status !== 'resolved') return { direct: false, text: 'Page où postuler non vérifiée' }
  return { direct: !offer.resolution_reason, text: offer.resolution_reason || 'Lien direct vers la candidature' }
}

// ─── API helper ─────────────────────────────────────────────────────────────

const WORKSPACE_KEY = 'missora_workspace'

function openNewWorkspace() {
  const id = [...crypto.getRandomValues(new Uint8Array(16))].map(byte => byte.toString(16).padStart(2, '0')).join('')
  clearCvDrafts()
  try { localStorage.setItem(WORKSPACE_KEY, id) } catch { return }
  window.location.href = '/'
}

function leaveWorkspace() {
  clearCvDrafts()
  try { localStorage.removeItem(WORKSPACE_KEY) } catch { return }
  window.location.href = '/'
}

// ─── Constants ───────────────────────────────────────────────────────────────

const SOURCE_LABELS = { company: 'Site entreprise', freework: 'Free-Work', himalayas: 'Himalayas', freelancerepublik: 'FreelanceRepublik', n8n_community: 'Communauté n8n', remotive: 'Remotive',
  wttj:         'WTTJ',
  francetravail:'France Travail',
  linkedin:     'LinkedIn',
  csp:          'Service Public',
  adzuna:       'Adzuna',
  indeed:       'Indeed',
  apec:         'APEC',
  pmejob:       'PMEjob',
  hellowork:    'HelloWork',
}

const STATUS_CONFIG = {
  to_apply:  { label: 'À postuler', color: 'var(--ink-muted)' },
  applied:   { label: 'Postulé',    color: 'var(--ink)' },
  followup:  { label: 'Relancé',    color: 'var(--brand)' },
  interview: { label: 'Entretien',  color: 'var(--mint)' },
  offer:     { label: 'Obtenu',     color: 'var(--mint)' },
  rejected:  { label: 'Refusé',     color: 'var(--danger)' },
}

const KANBAN_COLS = ['to_apply', 'applied', 'followup', 'interview', 'offer', 'rejected']

// ─── Helpers ─────────────────────────────────────────────────────────────────

function daysLabel(days) {
  if (days === 0) return "Aujourd'hui"
  if (days === 1) return 'Hier'
  if (days <= 3) return `${days} jours`
  return `${days}j`
}

// Free-Work's own level labels; otherwise the minimum the listing states.
const LEVEL_LABELS = { junior: '0 à 2 ans', intermediate: '2 à 5 ans', senior: '5 à 10 ans', expert: '10 ans et plus' }

function expLabel(offer) {
  if (LEVEL_LABELS[offer.experience_level]) return LEVEL_LABELS[offer.experience_level]
  const exp = offer.experience_min
  if (!exp) return null // legacy feeds use zero when experience is unknown
  return exp < 2 ? `${exp} an minimum` : `${exp} ans minimum`
}

const REMOTE_LABELS = { full: 'Télétravail complet', partial: 'Hybride', punctual: 'Sur site +', none: 'Sur site' }

function rateLabel(offer) {
  if (offer.daily_rate_max) return `${offer.daily_rate_min === offer.daily_rate_max ? offer.daily_rate_max : `${offer.daily_rate_min} à ${offer.daily_rate_max}`} € / jour`
  return offer.salary || null
}

function publishedLabel(days) {
  if (days == null) return null
  return days === 0 ? "Publiée aujourd'hui" : days === 1 ? 'Publiée hier' : `Publiée il y a ${days} jours`
}

// The conditions a freelancer decides on, in one line: rate, contract, length, remote, level, age.
function offerConditions(offer) {
  return [rateLabel(offer) || 'TJM non indiqué', offer.contract, offer.duration === '1 ans' ? '1 an' : offer.duration,
    REMOTE_LABELS[offer.remote] || 'Télétravail à confirmer', expLabel(offer) || 'Niveau non indiqué', publishedLabel(offer.days_ago)].filter(Boolean)
}

// ─── Métier detection ────────────────────────────────────────────────────────

const METIER_RULES = [
  { label: 'DevOps / Cloud', keys: ['devops', 'kubernetes', 'docker', 'terraform', 'ansible', 'ci/cd', 'openshift', 'cloud', 'azure', 'gcp'] },
  { label: 'IA / GenAI',     keys: ['ia', 'llm', 'rag', 'genai', 'machine learning', 'mlops', 'nlp', 'ai'] },
  { label: 'Fullstack',      keys: ['react', 'angular', 'typescript', 'fullstack', 'vue', 'frontend', 'graphql'] },
  { label: 'Java / Backend', keys: ['java', 'spring boot', 'spring', 'jpa', 'microservices'] },
  { label: 'Python',         keys: ['python', 'django', 'fastapi', 'flask'] },
  { label: 'Consulting / SI',keys: ['si', 'architecture', 'erp', 'sap', 'conseil', 'consulting'] },
]

function detectMetier(offer) {
  const text = [offer.title, ...(offer.matched_skills || []), offer.description?.slice(0, 200) || ''].join(' ').toLowerCase()
  for (const m of METIER_RULES) {
    if (m.keys.some(k => text.includes(k))) return m
  }
  return { label: 'Autre' }
}

// ─── Download Button ─────────────────────────────────────────────────────────

function DownloadBtn({ url, label }) {
  const [loading, setLoading] = useState(false)

  const handleDownload = async () => {
    setLoading(true)
    try {
      const res = await apiFetch(url)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const blob = await res.blob()
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      const disposition = res.headers.get('Content-Disposition') || ''
      a.download = disposition.match(/filename="?([^";]+)"?/i)?.[1] || url.split('/').pop()
      a.click()
      URL.revokeObjectURL(a.href)
    } catch (e) { alert(`Erreur: ${e.message}`) }
    finally { setLoading(false) }
  }

  const handlePreview = async () => {
    setLoading(true)
    try {
      const res = await apiFetch(url)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const blob = await res.blob()
      const blobUrl = URL.createObjectURL(blob)
      window.open(blobUrl, '_blank')
    } catch (e) { alert(`Erreur: ${e.message}`) }
    finally { setLoading(false) }
  }

  return (
    <div style={{ display: 'flex', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)', overflow: 'hidden' }}>
      <button onClick={handlePreview} disabled={loading} title={`Voir ${label}`} style={{
        background: 'var(--surface-200)', color: 'var(--ink-muted)',
        fontSize: 11, fontWeight: 500, padding: '5px 8px', border: 'none',
        cursor: loading ? 'wait' : 'pointer', display: 'flex', alignItems: 'center', gap: 4,
        borderRight: '1px solid var(--line)',
      }}>
        {loading
          ? <span style={{ width: 10, height: 10, border: '2px solid var(--ink-muted)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin 0.7s linear infinite', display: 'inline-block' }} />
          : <svg width="11" height="11" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /><path strokeLinecap="round" strokeLinejoin="round" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" /></svg>
        }
        {label}
      </button>
      <button onClick={handleDownload} disabled={loading} title={`Telecharger ${label}`} style={{
        background: 'var(--surface-200)', color: 'var(--ink-muted)',
        fontSize: 11, padding: '5px 6px', border: 'none',
        cursor: loading ? 'wait' : 'pointer', display: 'flex', alignItems: 'center',
      }}>
        <svg width="10" height="10" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" /></svg>
      </button>
    </div>
  )
}

// ─── Preview Modal ───────────────────────────────────────────────────────────

function PreviewModal({ preview, onConfirm, onRecompile, onClose, onRegenerate }) {
  const { offer, result } = preview
  const [cvUrl, setCvUrl] = useState(null)
  const [letterUrl, setLetterUrl] = useState(null)
  const [loadingPdfs, setLoadingPdfs] = useState(true)
  const [prompt, setPrompt] = useState('')
  const [sending, setSending] = useState(false)
  const [messages, setMessages] = useState([])
  const [pdfKey, setPdfKey] = useState(0)
  const currentLanguage = result.analysis?.language || result.inspo?.analysis?.language || 'fr'
  const alternateLanguage = currentLanguage === 'en' ? 'fr' : 'en'
  const messageOffer = result.inspo?.offer || offer

  // Escape key + browser back to close
  useEffect(() => {
    const handleKey = (e) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', handleKey)
    window.history.pushState({ preview: true }, '')
    const handlePop = () => onClose()
    window.addEventListener('popstate', handlePop)
    return () => { window.removeEventListener('keydown', handleKey); window.removeEventListener('popstate', handlePop) }
  }, [])

  // Load PDF blobs for preview
  const loadPdfs = async () => {
    setLoadingPdfs(true)
    try {
      const bust = `?t=${Date.now()}`
      const [cvRes, ltRes] = await Promise.all([
        apiFetch(result.cv_url + bust), apiFetch(result.letter_url + bust),
      ])
      if (!cvRes.ok || !ltRes.ok) throw new Error('PDF indisponible')
      if (cvUrl) URL.revokeObjectURL(cvUrl)
      if (letterUrl) URL.revokeObjectURL(letterUrl)
      const cvBlob = await cvRes.blob()
      const ltBlob = await ltRes.blob()
      setCvUrl(URL.createObjectURL(cvBlob))
      setLetterUrl(URL.createObjectURL(ltBlob))
      setPdfKey(k => k + 1)
    } catch {}
    setLoadingPdfs(false)
  }
  useEffect(() => { loadPdfs() }, [result.cv_url, result.letter_url])

  const regenerate = async (changes, message) => {
    if (sending) return
    setMessages(m => [...m, { role: 'user', text: message }])
    setSending(true)
    setMessages(m => [...m, { role: 'assistant', text: 'Le modèle prépare les modifications...' }])

    try {
      await onRegenerate({ ...offer, document_language: messageOffer.document_language || '', ...changes, _replace_application_id: result.application_id })
      setMessages(m => m.slice(0, -1).concat({ role: 'assistant', text: 'PDFs mis à jour. Relis-les avant de postuler.' }))
    } catch (e) {
      setMessages(m => m.slice(0, -1).concat({ role: 'assistant', text: `Erreur: ${e.message}` }))
    }
    setSending(false)
  }

  const handleSend = () => {
    const message = prompt.trim()
    if (!message || sending) return
    setPrompt('')
    return regenerate({ _prompt: message }, message)
  }

  return (
    <div style={{ position: 'fixed', inset: 0, zIndex: 200, background: 'var(--surface-100)', display: 'flex', flexDirection: 'column' }}>
      {/* Header */}
      <div className="preview-header">
        <div className="preview-heading">
          <div style={{ fontSize: 16, fontWeight: 700, color: 'var(--ink)' }}>{offer.company}</div>
          <div style={{ fontSize: 12, color: 'var(--ink-muted)', marginTop: 2 }}>{offer.title}</div>
        </div>
        <div className="preview-actions">
          <DownloadBtn url={result.cv_url} label="CV" />
          <DownloadBtn url={result.letter_url} label="Lettre" />
          <button onClick={onClose} style={{ background: 'var(--surface-300)', border: 'none', color: 'var(--ink-muted)', borderRadius: 'var(--radius-sm)', padding: '8px 16px', fontSize: 12, fontWeight: 600, cursor: 'pointer' }}>Fermer</button>
        </div>
      </div>

      {result.warnings?.length > 0 && <div role="status" style={{ padding: '12px 24px', background: 'var(--surface-200)', borderBottom: '1px solid var(--line)', color: 'var(--ink)' }}>
        {result.warnings.map((warning, index) => <div key={index}>{warning}</div>)}
        Relis les documents avant utilisation.
      </div>}
      {result.timings && <div role="status" style={{ padding: '8px 24px', fontSize: 12, color: 'var(--ink-muted)' }}>
        Génération : {result.timings.total_seconds}s · CV : {result.pdf_quality?.cv?.pages ?? '?'} page(s) · Lettre : {result.pdf_quality?.letter?.pages ?? '?'} page(s). Documents à relire avant envoi.
      </div>}
      <div className="preview-language">
        <span>Langue des documents · {languageLabel(currentLanguage)}</span>
        <button className="btn btn-small" disabled={sending} onClick={() => {
          const message = `Passer en ${languageLabel(alternateLanguage).toLowerCase()}`
          regenerate({ _prompt: undefined, document_language: alternateLanguage }, message)
        }}>{sending ? 'Mise à jour…' : `Passer en ${languageLabel(alternateLanguage).toLowerCase()}`}</button>
      </div>
      <details style={{ padding: '8px 24px', maxHeight: '45vh', overflow: 'auto' }}>
        <summary style={{ cursor: 'pointer', padding: '6px 0' }}>Message de candidature prêt à copier</summary>
        <ApplicationMessage key={result.cv_url} offer={messageOffer} apiFetch={apiFetch} initialMessage={result.inspo?.application_message || ''} />
      </details>
      {/* Main content: PDFs + Chat */}
      <div style={{ flex: 1, display: 'flex', overflow: 'hidden' }}>
        {/* PDF Previews */}
        <div style={{ flex: 1, display: 'flex', gap: 1, background: 'var(--line)', overflow: 'hidden' }}>
          <div style={{ flex: 1, background: 'var(--surface-100)', display: 'flex', flexDirection: 'column' }}>
            <div style={{ padding: '8px 14px', fontSize: 11, fontWeight: 600, color: 'var(--ink-muted)', borderBottom: '1px solid var(--line)' }}>CV</div>
            {loadingPdfs ? (
              <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <div style={{ width: 20, height: 20, border: '2px solid var(--line)', borderTopColor: 'var(--ink-muted)', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
              </div>
            ) : cvUrl ? (
              <iframe key={`cv-${pdfKey}`} src={`${cvUrl}#toolbar=0&navpanes=0&zoom=67`} style={{ flex: 1, border: 'none', background: '#fff' }} title="CV Preview" />
            ) : <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--ink-muted)', fontSize: 12 }}>PDF non disponible</div>}
          </div>
          <div style={{ flex: 1, background: 'var(--surface-100)', display: 'flex', flexDirection: 'column' }}>
            <div style={{ padding: '8px 14px', fontSize: 11, fontWeight: 600, color: 'var(--ink-muted)', borderBottom: '1px solid var(--line)' }}>Lettre de motivation</div>
            {loadingPdfs ? (
              <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <div style={{ width: 20, height: 20, border: '2px solid var(--line)', borderTopColor: 'var(--ink-muted)', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
              </div>
            ) : letterUrl ? (
              <iframe key={`lt-${pdfKey}`} src={`${letterUrl}#toolbar=0&navpanes=0&zoom=67`} style={{ flex: 1, border: 'none', background: '#fff' }} title="Letter Preview" />
            ) : <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--ink-muted)', fontSize: 12 }}>PDF non disponible</div>}
          </div>
        </div>
      </div>

      {/* Chat panel */}
      <div style={{ borderTop: '1px solid var(--line)', flexShrink: 0, background: 'var(--surface-200)' }}>
        {/* Welcome message if no messages yet */}
        {messages.length === 0 && (
          <div style={{ padding: '14px 24px', display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{ width: 28, height: 28, borderRadius: '50%', background: 'var(--brand-soft)', border: '1px solid var(--brand-text)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
              <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="var(--brand-text)" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" /></svg>
            </div>
            <div style={{ fontSize: 12, color: 'var(--ink-muted)', lineHeight: 1.5 }}>
              Demandez une modification : changer le titre, raccourcir la lettre, mettre en avant une experience...
            </div>
          </div>
        )}
        {/* Messages */}
        {messages.length > 0 && (
          <div style={{ maxHeight: 180, overflowY: 'auto', padding: '14px 24px', display: 'flex', flexDirection: 'column', gap: 8 }}>
            {messages.map((m, i) => (
              <div key={i} style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
                {m.role === 'assistant' && (
                  <div style={{ width: 24, height: 24, borderRadius: '50%', background: 'var(--brand-soft)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, marginTop: 2 }}>
                    <svg width="10" height="10" fill="none" viewBox="0 0 24 24" stroke="var(--brand-text)" strokeWidth={2.5}><path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" /></svg>
                  </div>
                )}
                <div style={{
                  maxWidth: '80%', padding: '8px 14px', fontSize: 12, lineHeight: 1.5,
                  borderRadius: m.role === 'user' ? '12px 12px 4px 12px' : '12px 12px 12px 4px',
                  background: m.role === 'user' ? 'var(--surface-300)' : 'var(--surface-100)',
                  color: m.role === 'user' ? 'var(--ink)' : 'var(--ink-muted)',
                  marginLeft: m.role === 'user' ? 'auto' : 0,
                }}>{m.text}</div>
              </div>
            ))}
          </div>
        )}
        {/* Input */}
        <div style={{ padding: '12px 24px 16px', display: 'flex', gap: 8, alignItems: 'center' }}>
          <div style={{ flex: 1, display: 'flex', alignItems: 'center', background: 'var(--surface-100)', border: '2px solid var(--line)', borderRadius: 24, padding: '4px 6px 4px 16px', transition: 'border-color 0.2s' }}
            onFocus={e => e.currentTarget.style.borderColor = 'var(--brand-text)'}
            onBlur={e => e.currentTarget.style.borderColor = 'var(--line)'}>
            <input value={prompt} onChange={e => setPrompt(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') handleSend() }}
              placeholder="Ex: raccourcis la lettre, mets en avant les JO, change le titre..."
              disabled={sending}
              style={{ flex: 1, padding: '8px 0', background: 'transparent', border: 'none', color: 'var(--ink)', fontSize: 13, outline: 'none' }} />
            <button onClick={handleSend} disabled={sending || !prompt.trim()} style={{
              padding: '8px 16px', background: sending ? 'var(--surface-300)' : 'var(--brand-text)',
              color: sending ? 'var(--ink-muted)' : 'var(--on-brand)', border: 'none',
              borderRadius: 'var(--radius-pill)', fontSize: 12, fontWeight: 600, cursor: sending ? 'wait' : 'pointer', flexShrink: 0,
            }}>
              {sending ? '...' : '→'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

// ─── Kanban ──────────────────────────────────────────────────────────────────

const isFollowUpDue = app => app.status === 'applied' && Boolean(app.sent_at) && Boolean(app.follow_up_date) && app.follow_up_date <= todayIso()

function followUpLabel(app) {
  const days = Math.round((Date.parse(todayIso()) - Date.parse(app.follow_up_date)) / 86400000)
  if (days <= 0) return "À relancer aujourd'hui"
  return days === 1 ? 'Relance en retard de 1 jour' : `Relance en retard de ${days} jours`
}

// Where the offer is, so a refusal for location is visible before the next send.
function ApplicationPlace({ app }) {
  const place = [...new Set((app.location || '').split(',').map(part => part.trim()).filter(Boolean))].join(', ')
  return <div className="application-place">
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0114 0C19 14.8 12 21 12 21z" /><circle cx="12" cy="9.5" r="2.5" /></svg>
    {place || 'Lieu non renseigné'}
  </div>
}

// The reminder is built on demand from the profile, then edited and copied here.
function FollowUpDraft({ app }) {
  const [state, setState] = useState({ open: false, busy: false, text: '', notice: '', error: '' })
  const load = async () => {
    if (state.open) return setState(s => ({ ...s, open: false }))
    setState(s => ({ ...s, open: true, busy: true, error: '' }))
    try {
      const res = await apiFetch(`/api/applications/${app.id}/follow-up`)
      const data = await res.json()
      if (!res.ok) throw new Error(data.error || 'Relance indisponible')
      setState(s => ({ ...s, busy: false, text: s.text || data.message }))
    } catch (error) { setState(s => ({ ...s, busy: false, error: error.message })) }
  }
  const copy = () => navigator.clipboard?.writeText(state.text)
    .then(() => setState(s => ({ ...s, notice: 'Relance copiée. Colle-la, puis clique « J’ai relancé ».' })))
    .catch(() => setState(s => ({ ...s, error: 'Copie impossible : sélectionne le texte et copie-le.' })))
  return <>
    <button className="btn" aria-expanded={state.open} onClick={load}>{state.open ? 'Fermer la relance' : 'Rédiger la relance'}</button>
    {state.open && <div className="followup-draft">
      {state.busy ? <p className="message-hint">Préparation…</p> : <>
        <textarea className="followup-textarea" value={state.text} rows={9} aria-label={`Relance pour ${app.company || 'cette candidature'}`}
          onChange={e => setState(s => ({ ...s, text: e.target.value, notice: '' }))} />
        <div className="followup-draft-actions">
          <button className="btn btn-primary" disabled={!state.text.trim()} onClick={copy}>Copier la relance</button>
          {state.notice && <span className="message-hint" role="status">{state.notice}</span>}
        </div>
      </>}
      {state.error && <p className="message-error" role="alert">{state.error}</p>}
    </div>}
  </>
}

const FOLLOWUPS_OPEN_KEY = 'missora_followups_open'
const FOLLOWUPS_PAGE = 3

function FollowUpList({ applications, onFollowedUp }) {
  const [pending, setPending] = useState(null)
  // Remembered per browser: the list can be folded away once it is read.
  const [open, setOpen] = useState(() => { try { return localStorage.getItem(FOLLOWUPS_OPEN_KEY) !== '0' } catch { return true } })
  const toggle = () => setOpen(value => { try { localStorage.setItem(FOLLOWUPS_OPEN_KEY, value ? '0' : '1') } catch { /* stays for this visit */ } return !value })
  const due = applications.filter(isFollowUpDue).sort((a, b) => a.follow_up_date.localeCompare(b.follow_up_date))
  // The oldest follow-ups first, three at a time: the rest is one tap away.
  const [shownCount, setShownCount] = useState(FOLLOWUPS_PAGE)
  if (!due.length) return null
  const markFollowedUp = async app => {
    setPending(app.id)
    try { await onFollowedUp(app.id, 'followup') }
    finally { setPending(null) }
  }
  return (
    <section className="followups" aria-labelledby="followups-title">
      <div className="followups-head">
        <h2 id="followups-title" className="home-section-title">À relancer <span className="figure">({due.length})</span></h2>
        <button className="btn followups-toggle" aria-expanded={open} aria-controls="followups-list" onClick={toggle}>
          {open ? 'Masquer' : 'Afficher'}
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={{ transform: open ? 'rotate(180deg)' : 'none', transition: 'transform 150ms' }}><path d="M6 9l6 6 6-6" /></svg>
        </button>
      </div>
      {open && <div id="followups-list" className="followups-list">{due.slice(0, shownCount).map(app => (
        <div key={app.id} className="followup-row">
          <div className="followup-text">
            <div className="kanban-company">{app.company || 'Client non communiqué'}</div>
            <div className="offer-note">{app.role}</div>
            <ApplicationPlace app={app} />
            <div className="followup-due">{followUpLabel(app)} · Envoyée le {formatDay(app.sent_at)}</div>
          </div>
          <div className="followup-actions">
            {/^https?:\/\//i.test(app.apply_link || '') && <a className="btn" href={app.apply_link} target="_blank" rel="noopener noreferrer">Voir l'offre ↗</a>}
            <button className="btn" disabled={pending === app.id} onClick={() => markFollowedUp(app)}>{pending === app.id ? 'Enregistrement…' : "J'ai relancé"}</button>
          </div>
          <FollowUpDraft app={app} />
        </div>
      ))}
        {due.length > shownCount && <button className="kanban-page" onClick={() => setShownCount(count => count + FOLLOWUPS_PAGE * 2)}>
          Voir {Math.min(due.length - shownCount, FOLLOWUPS_PAGE * 2)} relances de plus <span className="figure">· {due.length - shownCount} restantes</span>
        </button>}
        {shownCount > FOLLOWUPS_PAGE && due.length <= shownCount && due.length > FOLLOWUPS_PAGE && <button className="kanban-page" onClick={() => setShownCount(FOLLOWUPS_PAGE)}>Réduire la liste</button>}
      </div>}
    </section>
  )
}

// ─── Quick apply queue ───────────────────────────────────────────────────────

const SKIPPED_KEY = 'missora_skipped_offers'
const readSkipped = () => { try { return new Set(JSON.parse(localStorage.getItem(SKIPPED_KEY) || '[]')) } catch { return new Set() } }
const writeSkipped = set => { try { localStorage.setItem(SKIPPED_KEY, JSON.stringify([...set])) } catch { /* the skip lasts until reload */ } }
const QUICK_PLATFORM = { freework: 'Free-Work', francetravail: 'France Travail', himalayas: 'Himalayas', company: "le site de l'entreprise" }

// One offer at a time: copy the message, open the page, then confirm the send.
// Opening the page proves nothing, so only "C'est envoyé" (or a confirmation
// email at the next Gmail sync) closes the card.
function QuickApplyQueue({ offers, onConfirmSent }) {
  const [skipped, setSkipped] = useState(readSkipped)
  const isPhone = useIsMobile()
  const [message, setMessage] = useState('')
  const [edited, setEdited] = useState(false)
  const [state, setState] = useState({ busy: false, notice: '', error: '' })
  const queue = offers
    .filter(offer => verdictOf(offer) !== 'skip' && !offer._applied && !skipped.has(offer.url) && applyHref(offer).href)
    .sort(byFocus)
  const offer = queue[0]
  const context = offer ? JSON.stringify(Object.fromEntries(['title', 'company', 'description', 'url', 'source', 'language', 'location'].map(key => [key, offer[key] || '']))) : ''

  useEffect(() => {
    if (!context) return
    const controller = new AbortController()
    setMessage(''); setEdited(false); setState({ busy: true, notice: '', error: '' })
    apiFetch('/api/application-message', { method: 'POST', body: JSON.stringify({ offer: JSON.parse(context) }), signal: controller.signal })
      .then(async response => { const data = await response.json(); if (!response.ok) throw new Error(data.error || 'Message indisponible'); return data })
      .then(data => { if (!controller.signal.aborted) { setMessage(data.message); setState({ busy: false, notice: '', error: '' }) } })
      .catch(error => { if (error.name !== 'AbortError') setState({ busy: false, notice: '', error: error.message }) })
    return () => controller.abort()
  }, [context])

  const restore = () => { writeSkipped(new Set()); setSkipped(new Set()) }
  if (!offer) return skipped.size > 0
    ? <section className="quick-apply"><p className="message-hint">Plus d'offre à postuler pour l'instant. <button className="link-button" onClick={restore}>Revoir les <span className="figure">{skipped.size}</span> passées</button></p></section>
    : null
  const { href } = applyHref(offer)
  let platform = QUICK_PLATFORM[offer.source]
  if (!platform) { try { platform = new URL(href).hostname.replace(/^www\./, '') } catch { platform = "l'offre" } }

  const copyAndOpen = () => {
    // The link opens itself; the copy runs inside the same tap so the browser allows it.
    navigator.clipboard?.writeText(message)
      .then(() => setState(s => ({ ...s, notice: `Message copié. Colle-le sur ${platform}, puis reviens ici.` })))
      .catch(() => setState(s => ({ ...s, error: 'Copie impossible : sélectionne le texte et copie-le.' })))
    if (edited) apiFetch('/api/application-message', { method: 'PUT', body: JSON.stringify({ offer: JSON.parse(context), message }) }).catch(() => {})
  }
  const skip = () => { const next = new Set(skipped); next.add(offer.url); writeSkipped(next); setSkipped(next) }
  const confirm = async () => {
    if (state.busy) return  // a double tap must not record two sends
    setState(s => ({ ...s, busy: true, error: '' }))
    try {
      await onConfirmSent(offer, todayIso())
      setState({ busy: false, notice: '', error: '' })
    } catch (error) { setState({ busy: false, notice: '', error: error.message || "Impossible d'enregistrer l'envoi" }) }
  }

  return (
    <section className="quick-apply" aria-labelledby="quick-apply-title">
      <div className="quick-apply-head">
        <h2 id="quick-apply-title" className="home-section-title">À postuler <span className="figure">({queue.length})</span></h2>
        {skipped.size > 0 && <button className="link-button" onClick={restore}>Revoir les <span className="figure">{skipped.size}</span> passées</button>}
      </div>
      <div className="quick-apply-offer">
        <div className="badges">
          <PriorityBadge offer={offer} />
          {offer.focus_reason && <span className="chip chip-brand">{offer.focus_reason}</span>}
        </div>
        <h3 className="offer-title">{offer.title}</h3>
        <div className="offer-sub">{[offer.company, offer.location, platform].filter(Boolean).join(' · ')}</div>
        <div className="quick-apply-conditions">{offerConditions(offer).map(item => <span key={item}>{item}</span>)}</div>
        <VerdictReason offer={offer} />
        {offer.location_warning && <div className="offer-gaps">{offer.location_warning}</div>}
        {offer.description && <details className="quick-apply-description" open={!isPhone}>
          <summary>Lire l'offre</summary>
          <p>{offer.description}</p>
        </details>}
      </div>
      <div className="quick-apply-compose">
      <textarea className="field" aria-label="Message de candidature" rows={isPhone ? 6 : 12} maxLength={3000} value={message} disabled={state.busy}
        placeholder={state.busy ? 'Préparation du message…' : ''}
        onChange={event => { setMessage(event.target.value); setEdited(true) }} />
      <div className="quick-apply-actions">
        <a className={`btn btn-primary${!message.trim() ? ' is-disabled' : ''}`} href={href} target="_blank" rel="noopener noreferrer"
          aria-disabled={!message.trim()} onClick={event => { if (!message.trim()) { event.preventDefault(); return } copyAndOpen() }}>
          1. Copier et ouvrir {platform} ↗
        </a>
        <button className="btn" disabled={state.busy} onClick={confirm}>2. C'est envoyé</button>
        <button className="btn" disabled={state.busy} onClick={skip}>Passer</button>
      </div>
      {state.notice && <div role="status" className="message-status">{state.notice}</div>}
      {state.error && <div role="alert" className="message-error">{state.error}</div>}
      <p className="message-hint">Relis le message avant de l'envoyer.{offer.source === 'freework' && " Si tu oublies « C'est envoyé », l'e-mail de confirmation de Free-Work met la carte à jour au prochain suivi Gmail."}</p>
      </div>
    </section>
  )
}

function KanbanCard({ app, onStatusChange, onNotesChange, onSentDate, onDragStart, dragging }) {
  const [open, setOpen] = useState(false)
  const [messageOpen, setMessageOpen] = useState(false)
  const [editingNotes, setEditingNotes] = useState(false)
  const [notes, setNotes] = useState(app.notes || '')
  const due = isFollowUpDue(app)

  return (
    <div className={`kanban-card${dragging ? ' is-dragging' : ''}${due ? ' is-due' : ''}`} onPointerDown={event => onDragStart?.(event, app)}>
      <div className="kanban-card-face">
        <div className="kanban-card-top">
          <div className="kanban-company">{app.company || 'Client non communiqué'}</div>
          <button className="kanban-more" aria-expanded={open} aria-label={open ? 'Masquer les détails' : 'Afficher les détails'} onClick={() => setOpen(value => !value)}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={{ transform: open ? 'rotate(180deg)' : 'none', transition: 'transform 150ms' }}><path d="M6 9l6 6 6-6" /></svg>
          </button>
        </div>
        <div className="kanban-role">{app.role}</div>
        <ApplicationPlace app={app} />
        <div className="kanban-meta">
          <span className="figure">#{app.id}</span>
          {app.sent_at ? <span>Envoyée le {formatDay(app.sent_at)}</span> : app.apply_date ? <span>Préparée le {formatDay(app.apply_date)}</span> : null}
        </div>
        {due && <div className="kanban-due">{followUpLabel(app)}</div>}
      </div>
      {open && <div className="kanban-card-details">
      {app.status === 'applied' && !app.sent_at && <div className="kanban-due">Date d'envoi inconnue : indique-la pour programmer la relance.</div>}
      {['to_apply', 'applied', 'followup'].includes(app.status || 'to_apply') && <SentConfirmation application={app} onConfirm={date => onSentDate(app.id, date)} />}
      {(app.cv_url || app.letter_url) && (
        <div style={{ display: 'flex', gap: 6 }}>
          {app.cv_url && <DownloadBtn url={app.cv_url} label="CV" />}
          {app.letter_url && <DownloadBtn url={app.letter_url} label="Lettre" />}
        </div>
      )}
      <details onToggle={event => setMessageOpen(event.currentTarget.open)}>
        <summary>Message de candidature</summary>
        {messageOpen && <ApplicationMessage offer={app.offer || { title: app.role, company: app.company, url: app.apply_link }} apiFetch={apiFetch} initialMessage={app.application_message || ''} />}
      </details>
      {app.quality_issues?.length > 0 && <div role="alert" style={{ color: 'var(--danger)' }}>À corriger avant envoi : {app.quality_issues.join(' · ')}</div>}
      {app.apply_link && !app.apply_link.startsWith('manual:') && (
        <a href={app.apply_link} target="_blank" rel="noopener noreferrer" style={{ color: 'var(--brand-text)', textDecoration: 'none', fontWeight: 500 }}>Voir l'offre ↗</a>
      )}
      <select className="select" aria-label="Changer le statut" value={app.status || 'to_apply'} onChange={event => onStatusChange(app.id, event.target.value)}>
        {KANBAN_COLS.map(status => <option key={status} value={status}>{STATUS_CONFIG[status].label}</option>)}
      </select>
      {editingNotes ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <textarea className="field" aria-label="Notes" value={notes} onChange={e => setNotes(e.target.value)} placeholder="Notes…" rows={2} />
          <div style={{ display: 'flex', gap: 4 }}>
            <button className="btn btn-small" onClick={() => { onNotesChange(app.id, notes); setEditingNotes(false) }}>Enregistrer</button>
            <button className="btn btn-small" onClick={() => { setNotes(app.notes || ''); setEditingNotes(false) }}>Annuler</button>
          </div>
        </div>
      ) : (
        <button className="kanban-notes" onClick={() => setEditingNotes(true)}>{notes || '+ Ajouter une note'}</button>
      )}
      </div>}
    </div>
  )
}

function TemplateCard({ label, icon, activeVariant, defaultContent, customContent, hasCustom, onActivate, onUpload, onCustomChange, onSave, saving }) {
  const isDefault = activeVariant === 'default'
  const isCustom = activeVariant === 'custom'
  const [expanded, setExpanded] = useState(null) // null | 'default' | 'custom'

  return (
    <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 12 }}>
      {/* Card header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 4 }}>
        <div style={{ width: 36, height: 36, borderRadius: 'var(--radius-sm)', background: 'var(--brand-soft)', border: '1px solid var(--brand-text)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 16 }}>{icon}</div>
        <div>
          <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--ink)' }}>{label}</div>
          <div style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 1 }}>
            Actif : <span style={{ color: isCustom ? 'var(--brand-text)' : 'var(--ink-muted)', fontWeight: 600 }}>{isCustom ? 'Personnalisé' : 'Par défaut'}</span>
          </div>
        </div>
      </div>

      {/* Default option */}
      <div onClick={() => { onActivate('default'); setExpanded(null) }}
        style={{
          background: isDefault ? 'var(--surface-200)' : 'var(--surface-200)',
          border: isDefault ? '2px solid var(--score-a)' : '1px solid var(--line)',
          borderRadius: 'var(--radius-md)', padding: '14px 16px', cursor: 'pointer',
          transition: 'all 0.2s', position: 'relative',
        }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{ width: 18, height: 18, borderRadius: '50%', border: isDefault ? '2px solid var(--score-a)' : '2px solid var(--line)', display: 'flex', alignItems: 'center', justifyContent: 'center', transition: 'all 0.2s' }}>
              {isDefault && <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--score-a)' }} />}
            </div>
            <div>
              <div style={{ fontSize: 13, fontWeight: 600, color: isDefault ? 'var(--ink)' : 'var(--ink-muted)' }}>Par défaut</div>
              <div style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 2 }}>{defaultContent.split('\n').length} lignes · Template intégré</div>
            </div>
          </div>
          <button onClick={(e) => { e.stopPropagation(); setExpanded(expanded === 'default' ? null : 'default') }} style={{ background: 'var(--surface-300)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', padding: '4px 10px', fontSize: 11, color: 'var(--ink-muted)', cursor: 'pointer', fontWeight: 500 }}>
            {expanded === 'default' ? 'Fermer' : 'Voir'}
          </button>
        </div>
        {expanded === 'default' && (
          <div style={{ marginTop: 12, borderTop: '1px solid var(--line)', paddingTop: 12 }}>
            <pre style={{ margin: 0, padding: 12, background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)', fontSize: 11, lineHeight: 1.6, color: 'var(--ink-muted)', fontFamily: 'ui-monospace, "SF Mono", Menlo, monospace', overflow: 'auto', maxHeight: 300, whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>
              {defaultContent}
            </pre>
          </div>
        )}
      </div>

      {/* Custom option */}
      <div style={{
        background: hasCustom && isCustom ? 'var(--surface-200)' : 'var(--surface-200)',
        border: hasCustom && isCustom ? '2px solid var(--brand-text)' : hasCustom ? '1px solid var(--line)' : '1px dashed var(--line)',
        borderRadius: 'var(--radius-md)', padding: '14px 16px',
        transition: 'all 0.2s', position: 'relative',
      }}>
        {hasCustom ? (
          <>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div onClick={() => { onActivate('custom'); setExpanded(null) }} style={{ display: 'flex', alignItems: 'center', gap: 10, cursor: 'pointer', flex: 1 }}>
                <div style={{ width: 18, height: 18, borderRadius: '50%', border: isCustom ? '2px solid var(--brand-text)' : '2px solid var(--line)', display: 'flex', alignItems: 'center', justifyContent: 'center', transition: 'all 0.2s' }}>
                  {isCustom && <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--brand)' }} />}
                </div>
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600, color: isCustom ? 'var(--ink)' : 'var(--ink-muted)' }}>Personnalisé</div>
                  <div style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 2 }}>{customContent.split('\n').length} lignes · Importé par l'utilisateur</div>
                </div>
              </div>
              <div style={{ display: 'flex', gap: 6 }}>
                <button onClick={() => setExpanded(expanded === 'custom' ? null : 'custom')} style={{ background: 'var(--surface-300)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', padding: '4px 10px', fontSize: 11, color: 'var(--ink-muted)', cursor: 'pointer', fontWeight: 500 }}>
                  {expanded === 'custom' ? 'Fermer' : 'Éditer'}
                </button>
                <label style={{ background: 'var(--surface-300)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', padding: '4px 10px', fontSize: 11, color: 'var(--ink-muted)', cursor: 'pointer', fontWeight: 500 }}>
                  Remplacer
                  <input type="file" accept=".tex,.txt" onChange={onUpload} style={{ display: 'none' }} />
                </label>
              </div>
            </div>
            {expanded === 'custom' && (
              <div style={{ marginTop: 12, borderTop: '1px solid var(--line)', paddingTop: 12 }}>
                <textarea
                  value={customContent}
                  onChange={e => onCustomChange(e.target.value)}
                  spellCheck={false}
                  style={{
                    width: '100%', minHeight: 280, padding: 12,
                    background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)',
                    border: '1px solid var(--brand-text)', color: 'var(--ink)',
                    fontFamily: 'ui-monospace, "SF Mono", Menlo, monospace',
                    fontSize: 11.5, lineHeight: 1.6, resize: 'vertical', tabSize: 2,
                    outline: 'none',
                  }}
                />
                <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 8 }}>
                  <button onClick={onSave} disabled={saving} style={{ background: 'var(--brand)', color: 'var(--on-brand)', border: 'none', borderRadius: 'var(--radius-sm)', padding: '6px 18px', fontSize: 12, fontWeight: 600, cursor: saving ? 'wait' : 'pointer', opacity: saving ? 0.6 : 1 }}>
                    {saving ? 'Sauvegarde…' : 'Sauvegarder'}
                  </button>
                </div>
              </div>
            )}
          </>
        ) : (
          <label style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10, padding: '20px 0', cursor: 'pointer' }}>
            <div style={{ width: 44, height: 44, borderRadius: 'var(--radius-md)', background: 'var(--brand-soft)', border: '1px dashed var(--brand-text)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <svg width="20" height="20" fill="none" viewBox="0 0 24 24" stroke="var(--brand-text)" strokeWidth={1.5}><path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" /></svg>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--ink-muted)' }}>Ajouter un template personnalisé</div>
              <div style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 3 }}>Importez un fichier .tex pour remplacer le template par défaut</div>
            </div>
            <input type="file" accept=".tex,.txt" onChange={onUpload} style={{ display: 'none' }} />
          </label>
        )}
      </div>
    </div>
  )
}

// ─── CV layout: photo, columns, color, font, spacing ─────────────────────────
// The choices are data; the server turns them into a LaTeX template (src/cv_layout.py).
const LAYOUT_BLOCKS = { summary: 'Profil', experiences: 'Expériences', education: 'Formation', skills: 'Compétences', languages: 'Langues' }
const LAYOUT_FONTS = [['lato', 'Lato'], ['roboto', 'Roboto'], ['sourcesanspro', 'Source Sans'], ['opensans', 'Open Sans'], ['raleway', 'Raleway']]
const LAYOUT_COLORS = ['#0F766E', '#1D4ED8', '#7C3AED', '#BE123C', '#C2410C', '#1F2937']

function Segmented({ label, value, options, onChange }) {
  return (
    <div className="layout-field">
      <div className="layout-label">{label}</div>
      <div className="segmented" role="radiogroup" aria-label={label}>
        {options.map(([key, text]) => <button key={key} role="radio" tabIndex={value === key ? 0 : -1} aria-checked={value === key} className={value === key ? 'is-on' : ''} onClick={() => onChange(key)} onKeyDown={event => {
          const index = options.findIndex(([option]) => option === key)
          const next = event.key === 'Home' ? 0 : event.key === 'End' ? options.length - 1 : ['ArrowRight', 'ArrowDown'].includes(event.key) ? (index + 1) % options.length : ['ArrowLeft', 'ArrowUp'].includes(event.key) ? (index - 1 + options.length) % options.length : null
          if (next === null) return
          event.preventDefault()
          onChange(options[next][0])
          event.currentTarget.parentElement.children[next].focus()
        }}>{text}</button>)}
      </div>
    </div>
  )
}

function CvLayoutPanel({ initial, active, onApply }) {
  const { user } = useAuth() || {}
  const draftKey = `missora:cv-layout:v1:${user?.id || 'local'}:${currentWorkspace()}`
  return <CvDraftPanel key={draftKey} initial={initial} active={active} onApply={onApply} draftKey={draftKey} />
}

function CvDraftPanel({ initial, active, onApply, draftKey }) {
  const { layout, setLayout, history, undo, redo, truth, editText, saveText, discardText,
    dirtyCount, textBusy, textError, textNotice, beginGesture, endGesture } = useCvDraft(initial, draftKey)
  const historyKey = event => {
    if (event.target.closest('input, textarea, select, [contenteditable], .cv-crop-dialog')) return
    if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== 'z') return
    event.preventDefault()
    if (event.shiftKey) redo(); else undo()
  }
  const [busy, setBusy] = useState(false)
  const [photoUrl, setPhotoUrl] = useState(null)
  const [photoError, setPhotoError] = useState('')
  const [applyError, setApplyError] = useState('')
  const set = changes => setLayout(current => ({ ...current, ...changes }))
  const loadPhoto = () => apiFetch(`/api/templates/photo?t=${Date.now()}`).then(r => r.ok ? r.blob() : null).then(blob => setPhotoUrl(old => { if (old) URL.revokeObjectURL(old); return blob ? URL.createObjectURL(blob) : null })).catch(() => {})
  useEffect(() => { loadPhoto() }, [])
  const [cropSource, setCropSource] = useState(null)
  const [photoBusy, setPhotoBusy] = useState(false)
  useEffect(() => () => { if (photoUrl) URL.revokeObjectURL(photoUrl) }, [photoUrl])
  useEffect(() => () => { if (cropSource) URL.revokeObjectURL(cropSource.url) }, [cropSource])
  const uploadPhoto = event => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setPhotoError('')
    if (file.size > 6 * 1024 * 1024) { setPhotoError('Image trop lourde : 6 Mo maximum.'); return }
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) { setPhotoError('Choisis un JPG, PNG ou WebP.'); return }
    setCropSource({ url: URL.createObjectURL(file), file })
  }
  const recropPhoto = async () => {
    setPhotoError(''); setPhotoBusy(true)
    try {
      const response = await apiFetch(`/api/templates/photo/original?t=${Date.now()}`)
      if (!response.ok) throw new Error('Photo originale indisponible.')
      setCropSource({ url: URL.createObjectURL(await response.blob()), file: null })
    } catch (error) { setPhotoError(error.message) }
    finally { setPhotoBusy(false) }
  }
  const saveCrop = async crop => {
    let response
    if (cropSource.file) {
      const form = new FormData()
      form.append('photo', cropSource.file)
      form.append('crop', JSON.stringify(crop))
      response = await apiFetch('/api/templates/photo', { method: 'POST', body: form })
    } else response = await apiFetch('/api/templates/photo/crop', { method: 'POST', body: JSON.stringify(crop) })
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error || 'Envoi impossible. Réessaie.')
    await loadPhoto()
    setCropSource(null)
  }
  const setColumns = columns => setLayout(current => {
    if (columns === 1) return { ...current, columns, main: [...current.main, ...current.side], side: [] }
    if (current.columns === 2) return current
    const side = current.main.filter(block => ['skills', 'languages', 'education'].includes(block))
    return { ...current, columns, side, main: current.main.filter(block => !side.includes(block)) }
  })
  const apply = async () => {
    setBusy(true); setApplyError('')
    try { await onApply(layout) } catch { setApplyError('Enregistrement impossible. Réessaie.') } finally { setBusy(false) }
  }
  const [preview, setPreview] = useState({ url: null, loading: false, error: '', pages: null, layout: null, truth: null, focus: null })
  const [focus, setFocus] = useState('react')
  const [view, setView] = useState('editor')
  const [zoom, setZoom] = useState('fit')
  const previewRequest = useRef(0)
  const photoPreviewTimer = useRef(null)
  useEffect(() => () => { clearTimeout(photoPreviewTimer.current); previewRequest.current++ }, [])
  useEffect(() => () => { if (preview.url) URL.revokeObjectURL(preview.url) }, [preview.url])
  // Tries the layout on the profile without changing the CVs that get sent.
  const showPreview = async (candidate = layout, openPdf = true) => {
    clearTimeout(photoPreviewTimer.current)
    const requestId = ++previewRequest.current
    setPreview(current => ({ ...current, loading: true, error: '' }))
    try {
      const response = await apiFetch('/api/templates/layout/preview', { method: 'POST', body: JSON.stringify({ cv_layout: candidate, focus }) })
      if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error || 'Aperçu impossible')
      const blob = await response.blob()
      if (requestId !== previewRequest.current) return
      const url = URL.createObjectURL(blob)
      setPreview(current => { if (current.url) URL.revokeObjectURL(current.url); return { url, loading: false, error: '', pages: Number(response.headers.get('X-Pages')) || null, layout: JSON.stringify(candidate), truth: JSON.stringify(truth), focus } })
      if (openPdf) setView('pdf')
    } catch (error) { if (requestId === previewRequest.current) setPreview(current => ({ ...current, loading: false, error: error.message })) }
  }
  const refreshPhotoPreview = next => {
    clearTimeout(photoPreviewTimer.current)
    if (!dirtyCount && truth) photoPreviewTimer.current = setTimeout(() => showPreview(next, false), 200)
  }

  return (
    <section className="layout-panel" aria-labelledby="layout-title" onKeyDown={historyKey}>
      <div className="layout-head">
        <div>
          <h2 id="layout-title" className="layout-title">Mise en page du CV</h2>
          <p className="layout-sub">{active ? 'Ta mise en page est utilisée pour tes CV.' : 'Compose ta mise en page, puis applique-la à tes CV.'}</p>
        </div>
      </div>
      <div className="cv-toolbar" role="group" aria-label="Outils de mise en page">
        <div className="cv-toolbar-group">
          <button type="button" className="btn cv-icon" disabled={!history.past.length} onClick={undo} aria-label="Annuler" title="Annuler · Ctrl/⌘ + Z" aria-keyshortcuts="Control+Z Meta+Z">↶</button>
          <button type="button" className="btn cv-icon" disabled={!history.future.length} onClick={redo} aria-label="Rétablir" title="Rétablir · Ctrl/⌘ + Maj + Z" aria-keyshortcuts="Control+Shift+Z Meta+Shift+Z">↷</button>
          <label className="cv-zoom"><span className="cv-sr-only">Zoom de la page</span><select className="select" value={zoom} onChange={event => setZoom(event.target.value)}><option value="fit">Ajuster</option><option value="0.75">75 %</option><option value="1">100 %</option></select></label>
          <details className="cv-shortcuts"><summary aria-label="Afficher les raccourcis" title="Raccourcis clavier">?</summary><p id="cv-shortcuts-help">Ctrl/⌘ + Z : annuler<br />Ctrl/⌘ + Maj + Z : rétablir<br />Alt + ↑ / ↓ : ordre des blocs<br />Alt + ← / → : colonne<br />Échap : fermer ou annuler le glisser<br />Au doigt : maintien sur ⠿ pour déplacer.</p></details>
        </div>
        <div className="cv-toolbar-actions">
          <button type="button" className="btn" disabled={preview.loading || dirtyCount > 0 || !truth} title={dirtyCount ? 'Enregistre tes textes avant de compiler le PDF.' : undefined} onClick={() => showPreview()}>{preview.loading ? 'Compilation…' : 'Aperçu PDF'}</button>
          <button type="button" className="btn btn-primary" disabled={busy} onClick={apply}>{busy ? 'Enregistrement…' : 'Utiliser pour mes CV'}</button>
        </div>
        <div className="cv-toolbar-status" role="status" aria-live="polite">{preview.pages ? <span className={`cv-page-count${preview.pages > 1 ? ' is-overflow' : ''}`}>{preview.pages === 1 ? '✓ Tient sur 1 page' : `Déborde sur ${preview.pages} pages`}{(preview.layout !== JSON.stringify(layout) || preview.truth !== JSON.stringify(truth) || preview.focus !== focus) && ' · à actualiser'}</span> : <span>Brouillon automatique sur cet appareil</span>}</div>
      </div>
      {applyError && <p role="alert" className="message-error">{applyError}</p>}
      {preview.error && <p role="alert" className="message-error">{preview.error}</p>}
      <div className="cv-view-tabs" role="tablist" aria-label="Vue du CV"><button type="button" role="tab" id="cv-editor-tab" aria-controls="cv-editor-panel" aria-selected={view === 'editor'} tabIndex={view === 'editor' ? 0 : -1} onClick={() => setView('editor')} onKeyDown={event => { if (event.key === 'ArrowRight') { setView('pdf'); event.currentTarget.nextElementSibling.focus() } }}>Éditeur</button><button type="button" role="tab" id="cv-pdf-tab" aria-controls="cv-pdf-panel" aria-selected={view === 'pdf'} tabIndex={view === 'pdf' ? 0 : -1} onClick={() => setView('pdf')} onKeyDown={event => { if (event.key === 'ArrowLeft') { setView('editor'); event.currentTarget.previousElementSibling.focus() } }}>PDF</button></div>
      <CvVisualEditor layout={layout} setLayout={setLayout} truth={truth} focus={focus} setFocus={setFocus} editText={editText} textBusy={textBusy} undo={undo} redo={redo} canUndo={!!history.past.length} canRedo={!!history.future.length} photoUrl={photoUrl} uploadPhoto={uploadPhoto} photoError={photoError} recropPhoto={recropPhoto} photoBusy={photoBusy} zoom={zoom} view={view} beginGesture={beginGesture} endGesture={endGesture} onPhotoMove={refreshPhotoPreview}
        pdf={preview.url ? <><a className="cv-pdf-link" href={preview.url} target="_blank" rel="noreferrer">Ouvrir le PDF ↗</a><iframe className="layout-preview" src={`${preview.url}#toolbar=0&navpanes=0&view=FitH`} title="Aperçu de la mise en page" /></> : <p className="cv-help">Clique sur « Aperçu PDF » pour vérifier le rendu et le nombre de pages.</p>}
        pageSettings={<>
        <Segmented label="Colonnes" value={layout.columns} options={[[1, 'Une colonne'], [2, 'Deux colonnes']]} onChange={setColumns} />
        <label className="layout-field"><span className="cv-control-label">Colonne latérale <output>{layout.side_ratio} %</output></span>
          <input type="range" min="28" max="40" step="1" value={layout.side_ratio} disabled={layout.columns !== 2} onChange={event => set({ side_ratio: Number(event.target.value) })} />
        </label>
        <Segmented label="Titres de section" value={layout.heading_style} options={[['underline', 'Soulignés'], ['band', 'Bandeau'], ['simple', 'Simples']]} onChange={heading_style => set({ heading_style })} />
        <Segmented label="Alignement de l’en-tête" value={layout.header_align} options={[['left', 'À gauche'], ['center', 'Centré']]} onChange={header_align => set({ header_align })} />
        <div className="layout-field">
          <div className="layout-label">Couleur</div>
          <div className="layout-colors">
            {LAYOUT_COLORS.map(color => <button key={color} className={`swatch${layout.accent === color ? ' is-on' : ''}`} style={{ background: color }} aria-label={`Couleur ${color}`} aria-pressed={layout.accent === color} onClick={() => set({ accent: color })} />)}
            <input type="color" aria-label="Autre couleur" value={layout.accent} onChange={event => set({ accent: event.target.value.toUpperCase() })} />
          </div>
        </div>
        <div className="layout-field">
          <div className="layout-label">Police</div>
          <select className="select" aria-label="Police" value={layout.font} onChange={event => set({ font: event.target.value })}>{LAYOUT_FONTS.map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select>
        </div>
        <Segmented label="Espacement" value={layout.density} options={[['compact', 'Serré'], ['normal', 'Normal'], ['airy', 'Aéré']]} onChange={density => set({ density })} />
        </>} />
      {dirtyCount > 0 && <div className="cv-save-bar" role="region" aria-label="Brouillon du profil">
        <span role="status">{dirtyCount} modification{dirtyCount > 1 ? 's' : ''} non enregistrée{dirtyCount > 1 ? 's' : ''}</span>
        <div className="cv-move-actions"><button type="button" className="btn btn-primary" disabled={textBusy} onClick={saveText}>{textBusy ? 'Enregistrement…' : 'Enregistrer dans mon profil'}</button><button type="button" className="btn" disabled={textBusy} onClick={discardText}>Abandonner</button></div>
        <small>Ces textes serviront à tes prochains CV. Enregistre-les pour actualiser le PDF.</small>
      </div>}
      {textError && <p role="alert" className="message-error">{textError}</p>}
      {textNotice && <p className="cv-save-notice" role="status">{textNotice}</p>}
      {cropSource && <CvPhotoCrop source={cropSource} shape={layout.photo_shape} onCancel={() => setCropSource(null)} onSave={saveCrop} />}
    </section>
  )
}

function TemplatePreview({ kind, refreshKey = 0 }) {
  const [url, setUrl] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [key, setKey] = useState(0)

  const loadPreview = async () => {
    setLoading(true); setError(null)
    try {
      const r = await apiFetch(`/api/templates/preview/${kind}?t=${Date.now()}`)
      if (!r.ok) { const d = await r.json().catch(() => ({})); throw new Error(d.error || 'Erreur de compilation') }
      const blob = await r.blob()
      if (url) URL.revokeObjectURL(url)
      setUrl(URL.createObjectURL(blob))
      setKey(k => k + 1)
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }

  useEffect(() => { loadPreview() }, [kind, refreshKey])

  return (
    <div style={{ background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-md)', overflow: 'hidden', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
      <div style={{ padding: '10px 14px', width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--line)' }}>
        <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--ink-muted)' }}>Apercu {kind === 'cv' ? 'CV' : 'Lettre'}</span>
        <button onClick={loadPreview} disabled={loading} style={{ background: 'none', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', padding: '3px 10px', fontSize: 11, color: 'var(--ink-muted)', cursor: loading ? 'wait' : 'pointer' }}>
          {loading ? 'Compilation...' : 'Rafraichir'}
        </button>
      </div>
      {loading ? (
        <div style={{ padding: '60px 0', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10 }}>
          <div style={{ width: 20, height: 20, border: '2px solid var(--line)', borderTopColor: 'var(--ink-muted)', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
          <span style={{ fontSize: 11, color: 'var(--ink-muted)' }}>Compilation du PDF...</span>
        </div>
      ) : error ? (
        <div style={{ padding: '40px 20px', textAlign: 'center', color: 'var(--ink-muted)', fontSize: 12 }}>{error}</div>
      ) : url ? (
        <iframe key={key} src={`${url}#toolbar=0&navpanes=0&zoom=67`} style={{ width: '100%', height: 600, border: 'none', background: '#fff' }} title={`Preview ${kind}`} />
      ) : null}
    </div>
  )
}

// ─── Profile Page ────────────────────────────────────────────────────────────

function ProfilePage({ onRescan, onCreateProfile, onProfileChange }) {
  const [prefs, setPrefs] = useState(null)
  const [truth, setTruth] = useState(null)
  const [profiles, setProfiles] = useState([])
  const [activeProfile, setActiveProfile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState(null)
  const [editPrefs, setEditPrefs] = useState(null)
  const [inputVals, setInputVals] = useState({ skills_core: '', skills_exclude: '', titles_target: '' })
  const [editSection, setEditSection] = useState(null)
  const [editTruth, setEditTruth] = useState(null)
  const [expandedExp, setExpandedExp] = useState({})
  const [prefsOpen, setPrefsOpen] = useState(false)
  const [openSections, setOpenSections] = useState(() => new Set(['personal']))
  const toggleSection = name => setOpenSections(current => {
    const next = new Set(current)
    if (next.has(name)) next.delete(name)
    else next.add(name)
    return next
  })
  const [showNewProfile, setShowNewProfile] = useState(false)
  const [newProfileName, setNewProfileName] = useState('')
  const [creatingProfile, setCreatingProfile] = useState(false)
  const [newProfileCv, setNewProfileCv] = useState(null)
  const [newProfileParsing, setNewProfileParsing] = useState(false)
  const [newProfileParsed, setNewProfileParsed] = useState(null)
  const [profileDropOpen, setProfileDropOpen] = useState(false)

  // Close dropdown on outside click
  useEffect(() => {
    if (!profileDropOpen) return
    const close = () => setProfileDropOpen(false)
    const t = setTimeout(() => document.addEventListener('click', close), 0)
    return () => { clearTimeout(t); document.removeEventListener('click', close) }
  }, [profileDropOpen])

  const loadAll = async () => {
    try {
      const [p, t, prof] = await Promise.all([
        apiFetch('/api/profile/preferences').then(r => r.json()).catch(() => ({})),
        apiFetch('/api/profile/truth').then(r => r.ok ? r.json() : null).catch(() => null),
        apiFetch('/api/profiles').then(r => r.json()).catch(() => ({ profiles: [], active: null })),
      ])
      setPrefs(p); setEditPrefs(p); setTruth(t)
      setProfiles(prof.profiles || []); setActiveProfile(prof.active)
    } catch (e) { console.error('[loadAll] unexpected error:', e) }
    setLoading(false)
  }
  useEffect(() => { loadAll() }, [])

  const savePrefs = async () => {
    setSaving(true); setMsg(null)
    try {
      await apiFetch('/api/profile/preferences', { method: 'PUT', body: JSON.stringify(editPrefs) })
      setPrefs(editPrefs)
      setMsg({ type: 'ok', text: 'Preferences sauvegardees' })
    } catch (e) { setMsg({ type: 'err', text: e.message }) }
    setSaving(false)
  }

  const saveTruth = async () => {
    setSaving(true); setMsg(null)
    try {
      await apiFetch('/api/profile/truth', { method: 'PUT', body: JSON.stringify(editTruth) })
      setTruth(editTruth); setEditSection(null)
      setMsg({ type: 'ok', text: 'Profil mis a jour' })
    } catch (e) { setMsg({ type: 'err', text: e.message }) }
    setSaving(false)
  }

  const createNewProfile = async () => {
    if (!newProfileName.trim()) return
    setCreatingProfile(true); setMsg(null)
    try {
      const truth = newProfileParsed
        ? JSON.parse(JSON.stringify(newProfileParsed))
        : { profile: { name: newProfileName.trim() }, experiences: [], education: [], skills: {}, certifications: [], summaries: {} }
      if (!truth.profile) truth.profile = {}
      if (!truth.profile.name) truth.profile.name = newProfileName.trim()
      const r = await apiFetch('/api/profiles', { method: 'POST', body: JSON.stringify({ profile_name: newProfileName.trim(), truth }) })
      if (!r.ok) {
        const d = await r.json().catch(() => ({}))
        setMsg({ type: 'err', text: d.error || `Erreur serveur (${r.status})` })
        setCreatingProfile(false)
        return
      }
      const d = await r.json()
      if (!d.ok) {
        setMsg({ type: 'err', text: d.error || 'Le serveur n\'a pas pu créer le profil' })
        setCreatingProfile(false)
        return
      }
      // Success — clear form and refresh everything
      const name = newProfileName.trim()
      setNewProfileName(''); setShowNewProfile(false); setNewProfileCv(null); setNewProfileParsed(null)
      setMsg({ type: 'ok', text: `Profil "${name}" créé` })
      await loadAll()
      if (onProfileChange) onProfileChange()
      if (onRescan) onRescan()
    } catch (e) {
      console.error('[createProfile] error:', e)
      setMsg({ type: 'err', text: `Erreur création: ${e.message || 'connexion serveur'}` })
    }
    setCreatingProfile(false)
  }

  const handleNewProfileCv = async (e) => {
    const file = e.target?.files?.[0]
    if (!file) return
    setNewProfileCv(file); setMsg(null)
    setNewProfileParsing(true)
    try {
      const fd = new FormData(); fd.append('file', file)
      const r = await apiFetch('/api/parse-cv', { method: 'POST', body: fd, headers: {} })
      const d = await r.json()
      if (d.ok && d.truth) {
        setNewProfileParsed(d.truth)
        if (!newProfileName.trim() && d.truth.profile?.name) setNewProfileName(d.truth.profile.name)
        const exp = d.truth.experiences?.length || 0
        const edu = d.truth.education?.length || 0
        setMsg({ type: 'ok', text: `CV analysé: ${exp} expériences, ${edu} formations extraites` })
      } else {
        setNewProfileCv(null)
        setMsg({ type: 'err', text: d.error || 'Impossible d\'analyser le CV' })
      }
    } catch (e) {
      setNewProfileCv(null)
      console.error('handleNewProfileCv error:', e)
      setMsg({ type: 'err', text: `Erreur analyse CV: ${e.message || 'connexion serveur'}` })
    }
    setNewProfileParsing(false)
    if (e.target) e.target.value = ''
  }

  const switchProfile = async (profileId) => {
    if (profileId === activeProfile) return
    setSaving(true); setMsg(null)
    try {
      await apiFetch(`/api/profiles/${profileId}/activate`, { method: 'POST' })
      await loadAll()
      if (onProfileChange) onProfileChange()
      if (onRescan) onRescan()
      setMsg({ type: 'ok', text: 'Profil activé' })
    } catch { setMsg({ type: 'err', text: 'Erreur changement de profil' }) }
    setSaving(false)
  }

  const toggleArr = (key, val) => setEditPrefs(p => ({ ...p, [key]: (p[key] || []).includes(val) ? p[key].filter(v => v !== val) : [...(p[key] || []), val] }))
  const addToArr = (key) => { const v = inputVals[key]?.trim(); if (v && !(editPrefs[key] || []).includes(v)) setEditPrefs(p => ({ ...p, [key]: [...(p[key] || []), v] })); setInputVals(iv => ({ ...iv, [key]: '' })) }
  const rmFromArr = (key, val) => setEditPrefs(p => ({ ...p, [key]: (p[key] || []).filter(v => v !== val) }))

  const chip = (label, active, onClick) => (
    <button key={label} onClick={onClick} style={{ padding: '5px 12px', borderRadius: 'var(--radius-pill)', fontSize: 11, fontWeight: 600, cursor: 'pointer', background: active ? 'var(--surface-300)' : 'transparent', color: active ? 'var(--ink)' : 'var(--ink-muted)', border: active ? '1px solid var(--ink-muted)' : '1px solid var(--line)', transition: 'all 0.15s' }}>{label}</button>
  )

  const tagInput = (key, placeholder) => (
    <div>
      <div style={{ display: 'flex', gap: 6, marginBottom: 6 }}>
        <input aria-label={placeholder} value={inputVals[key] || ''} onChange={e => setInputVals(v => ({ ...v, [key]: e.target.value }))} onKeyDown={e => e.key === 'Enter' && (e.preventDefault(), addToArr(key))} placeholder={placeholder} style={{ flex: 1, padding: '7px 10px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 12, outline: 'none' }} />
        <button aria-label={`Ajouter : ${placeholder}`} onClick={() => addToArr(key)} style={{ padding: '7px 10px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink-muted)', fontSize: 12, fontWeight: 700, cursor: 'pointer' }}>+</button>
      </div>
      {(editPrefs?.[key] || []).length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
          {(editPrefs[key] || []).map(k => (
            <span key={k} style={{ display: 'inline-flex', alignItems: 'center', gap: 4, padding: '3px 8px', background: 'var(--surface-300)', color: 'var(--ink)', borderRadius: 'var(--radius-md)', fontSize: 11, border: '1px solid var(--line)' }}>
              {k}<button aria-label={`Retirer ${k}`} onClick={() => rmFromArr(key, k)} style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 12, padding: 0 }}>x</button>
            </span>
          ))}
        </div>
      )}
    </div>
  )

  // ── Edit helpers ──────────────────────────────────────────────────────────
  const INP = { padding: '7px 10px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 12, outline: 'none', width: '100%' }
  const LBL = { fontSize: 10, color: 'var(--ink-muted)', marginBottom: 3, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em', display: 'block' }
  const startEdit = (section) => { setEditSection(section); setEditTruth(JSON.parse(JSON.stringify(truth))) }
  const cancelEdit = () => setEditSection(null)

  const setExp = (i, patch) => setEditTruth(t => { const a = [...t.experiences]; a[i] = { ...a[i], ...patch }; return { ...t, experiences: a } })
  const setExpTitle = (i, track, v) => setEditTruth(t => { const a = [...t.experiences]; a[i] = { ...a[i], titles: { ...a[i].titles, [track]: v } }; return { ...t, experiences: a } })
  const setExpStack = (i, stack) => setExp(i, { stack })
  const setExpBullets = (i, bullets) => setEditTruth(t => { const a = [...t.experiences]; a[i] = { ...a[i], bullets_pool: { ...(a[i].bullets_pool || {}), tech: bullets } }; return { ...t, experiences: a } })

  const setEdu = (i, patch) => setEditTruth(t => { const a = [...t.education]; a[i] = { ...a[i], ...patch }; return { ...t, education: a } })

  const setSkill = (track, cat, val) => setEditTruth(t => ({ ...t, skills: { ...t.skills, [track]: { ...(t.skills?.[track] || {}), [cat]: val } } }))
  const renameSkill = (track, old, newKey) => setEditTruth(t => {
    const cats = t.skills?.[track] || {}
    const rebuilt = {}
    Object.entries(cats).forEach(([k, v]) => { rebuilt[k === old ? newKey : k] = v })
    return { ...t, skills: { ...t.skills, [track]: rebuilt } }
  })
  const removeSkillCat = (track, cat) => setEditTruth(t => { const c = { ...(t.skills?.[track] || {}) }; delete c[cat]; return { ...t, skills: { ...t.skills, [track]: c } } })

  const [newStackVal, setNewStackVal] = useState({})
  const [skillTrack, setSkillTrack] = useState('tech')

  if (loading) return <div style={{ padding: 40, textAlign: 'center', color: 'var(--ink-muted)' }}>Chargement...</div>

  const activeP = profiles.find(p => p.id === activeProfile)
  const CARD = { background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-md)', padding: '14px 16px' }
  const SECTION_HDR = { flexWrap: 'wrap', gap: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }
  const SECTION_TITLE = { fontSize: 10, fontWeight: 700, color: 'var(--ink-muted)', textTransform: 'uppercase', letterSpacing: '0.06em' }
  const EDIT_BTN = { fontSize: 10, padding: '3px 8px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink-muted)', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 3 }
  const SAVE_BTN = { fontSize: 10, padding: '3px 10px', background: 'var(--brand)', border: 'none', borderRadius: 'var(--radius-sm)', color: 'var(--on-brand)', cursor: 'pointer', fontWeight: 700 }
  const CANCEL_BTN = { fontSize: 10, padding: '3px 8px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink-muted)', cursor: 'pointer' }
  const EditPencil = () => <svg width="10" height="10" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" /></svg>
  const SectionActions = ({ section }) => editSection !== section ? (
    <button onClick={() => startEdit(section)} style={EDIT_BTN}><EditPencil /> Modifier</button>
  ) : (
    <div className="profile-section-actions">
      <button onClick={saveTruth} disabled={saving} style={SAVE_BTN}>{saving ? '...' : 'Sauvegarder'}</button>
      <button onClick={cancelEdit} style={CANCEL_BTN}>Annuler</button>
    </div>
  )

  return (
    <div className="m-profile" style={{ padding: '16px 20px' }}>

      {/* Profile dropdown + new profile button */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
        <div style={{ position: 'relative', flex: 1, maxWidth: 360 }}>
          <button onClick={() => setProfileDropOpen(v => !v)}
            style={{ width: '100%', display: 'flex', alignItems: 'center', gap: 8, padding: '8px 12px', background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', cursor: 'pointer', transition: 'border-color 0.15s', borderColor: profileDropOpen ? 'var(--brand-text)' : 'var(--line)' }}>
            <div style={{ width: 22, height: 22, borderRadius: '50%', background: 'var(--brand)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 9, fontWeight: 700, color: 'var(--on-brand)', flexShrink: 0 }}>
              {activeP ? `${activeP.completeness || 0}%` : (truth?.profile?.name?.[0] || '?').toUpperCase()}
            </div>
            <div style={{ flex: 1, textAlign: 'left', minWidth: 0 }}>
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--ink)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{activeP?.name || truth?.profile?.name || 'Aucun profil'}</div>
              <div style={{ fontSize: 10, color: 'var(--ink-muted)' }}>{activeP ? `${activeP.type || 'EMPLOYEE'} · ${activeP.experiences_count || 0} exp` : `${truth?.experiences?.length || 0} expériences`}</div>
            </div>
            <svg width="12" height="12" fill="none" viewBox="0 0 24 24" stroke="var(--ink-muted)" strokeWidth={2.5} style={{ flexShrink: 0, transform: profileDropOpen ? 'rotate(180deg)' : 'none', transition: 'transform 0.15s' }}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
          </button>
          {profileDropOpen && (
            <div style={{ position: 'absolute', top: '100%', left: 0, right: 0, marginTop: 4, background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', zIndex: 100, boxShadow: '0 8px 24px rgba(0,0,0,0.35)', overflow: 'hidden' }}>
              {[...profiles].sort((a, b) => (a.created || '').localeCompare(b.created || '')).map((p, i) => (
                <button key={p.id} onClick={async () => { setProfileDropOpen(false); if (p.id !== activeProfile) await switchProfile(p.id) }}
                  style={{ width: '100%', display: 'flex', alignItems: 'center', gap: 8, padding: '9px 12px', background: p.id === activeProfile ? 'var(--surface-300)' : 'transparent', border: 'none', cursor: 'pointer', textAlign: 'left', borderBottom: i < profiles.length - 1 ? '1px solid var(--line)' : 'none' }}
                  onMouseEnter={e => { if (p.id !== activeProfile) e.currentTarget.style.background = 'var(--surface-200)' }}
                  onMouseLeave={e => { if (p.id !== activeProfile) e.currentTarget.style.background = 'transparent' }}>
                  <div style={{ width: 18, height: 18, borderRadius: '50%', background: p.id === activeProfile ? 'var(--brand)' : 'var(--surface-100)', border: p.id === activeProfile ? 'none' : '1px solid var(--line)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 8, fontWeight: 700, color: p.id === activeProfile ? 'var(--on-brand)' : 'var(--ink-muted)', flexShrink: 0 }}>
                    {p.completeness}%
                  </div>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: 12, fontWeight: 600, color: p.id === activeProfile ? 'var(--ink)' : 'var(--ink-muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {p.name}{i === 0 && <span style={{ fontSize: 9, color: 'var(--ink-muted)', fontWeight: 400, marginLeft: 6 }}>défaut</span>}
                    </div>
                    <div style={{ fontSize: 10, color: 'var(--ink-muted)' }}>{p.type} · {p.experiences_count || 0} exp · {p.education_count || 0} form</div>
                  </div>
                  {p.id === activeProfile && <svg width="12" height="12" fill="none" viewBox="0 0 24 24" stroke="var(--score-a)" strokeWidth={2.5}><path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" /></svg>}
                </button>
              ))}
            </div>
          )}
        </div>
        <button onClick={() => { setShowNewProfile(v => !v); setProfileDropOpen(false) }}
          style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '8px 14px', borderRadius: 'var(--radius-sm)', background: showNewProfile ? 'var(--surface-300)' : 'var(--surface-200)', border: '1px solid var(--line)', cursor: 'pointer', color: 'var(--ink-muted)', fontSize: 11, fontWeight: 600, transition: 'all 0.15s', flexShrink: 0 }}
          onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-300)'}
          onMouseLeave={e => { if (!showNewProfile) e.currentTarget.style.background = 'var(--surface-200)' }}>
          <svg width="10" height="10" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}><path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" /></svg>
          Nouveau profil
        </button>
      </div>

      {/* New profile form */}
      {showNewProfile && (
        <div style={{ background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-md)', padding: '16px', marginBottom: 12 }}>
          <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--ink)', marginBottom: 10 }}>Créer un nouveau profil</div>
          <div style={{ display: 'flex', gap: 8, marginBottom: 10 }}>
            <input autoFocus value={newProfileName} onChange={e => setNewProfileName(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && !newProfileParsing && createNewProfile()}
              placeholder="Nom du profil (ex: Dev Fullstack, Data Engineer...)"
              style={{ flex: 1, padding: '8px 12px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 12, outline: 'none' }} />
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 12 }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '7px 12px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', cursor: 'pointer', fontSize: 11, color: 'var(--ink-muted)', transition: 'background 0.15s' }}
              onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-300)'}
              onMouseLeave={e => e.currentTarget.style.background = 'var(--surface-100)'}>
              <svg width="12" height="12" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" /></svg>
              {newProfileParsing && <div style={{ width: 10, height: 10, border: '2px solid var(--brand-text)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />}
              {newProfileParsing ? 'Analyse du CV...' : 'Importer un CV (PDF)'}
              <input type="file" accept=".pdf,.doc,.docx,.txt" onChange={handleNewProfileCv} disabled={newProfileParsing} style={{ display: 'none' }} />
            </label>
            {newProfileCv && <span style={{ fontSize: 11, color: 'var(--ink-muted)' }}>{newProfileCv.name}</span>}
            {newProfileParsed && (
              <span style={{ fontSize: 10, padding: '2px 8px', borderRadius: 'var(--radius-sm)', background: 'var(--score-a-soft)', color: 'var(--score-a)', border: '1px solid var(--score-a)', fontWeight: 600 }}>
                CV analysé · {newProfileParsed.experiences?.length || 0} exp · {newProfileParsed.education?.length || 0} form
              </span>
            )}
            <span style={{ flex: 1 }} />
            <span style={{ fontSize: 10, color: 'var(--ink-muted)', fontStyle: 'italic' }}>CV optionnel, tu pourras compléter après</span>
          </div>
          <div style={{ display: 'flex', gap: 6 }}>
            <button onClick={createNewProfile} disabled={creatingProfile || newProfileParsing || !newProfileName.trim()}
              style={{ padding: '8px 18px', background: 'var(--brand)', border: 'none', borderRadius: 'var(--radius-sm)', color: 'var(--on-brand)', fontSize: 12, fontWeight: 700, cursor: 'pointer', opacity: (!newProfileName.trim() || creatingProfile || newProfileParsing) ? 0.5 : 1 }}>
              {creatingProfile ? 'Création...' : 'Créer le profil'}
            </button>
            <button onClick={() => { setShowNewProfile(false); setNewProfileName(''); setNewProfileCv(null); setNewProfileParsed(null) }}
              style={{ padding: '8px 14px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink-muted)', fontSize: 12, cursor: 'pointer' }}>
              Annuler
            </button>
          </div>
        </div>
      )}

      {msg && (
        <div style={{ padding: '8px 12px', borderRadius: 'var(--radius-sm)', fontSize: 11, background: msg.type === 'ok' ? 'var(--score-a-soft)' : 'var(--danger-soft)', color: msg.type === 'ok' ? 'var(--score-a)' : 'var(--danger)', border: `1px solid ${msg.type === 'ok' ? 'var(--score-a)' : 'var(--danger)'}`, marginBottom: 10 }}>
          {msg.text}
        </div>
      )}

      <SearchSettings apiFetch={apiFetch} onRescan={onRescan} />
      <PersonalData apiFetch={apiFetch} />

      {truth && truth.profile && (
        <div style={{ display: 'grid', gridTemplateColumns: '5fr 7fr', gap: 12, alignItems: 'start', marginTop: 12 }}>

          {/* ── LEFT COLUMN ── */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {/* Personal Info */}
          <div style={CARD} className="profile-card" data-open={openSections.has('personal') || editSection === 'personal' ? 'true' : undefined}>
            <div className="profile-section-head" style={SECTION_HDR}>
              <button type="button" className="profile-section-title" aria-expanded={openSections.has('personal') || editSection === 'personal'} onClick={() => toggleSection('personal')} style={SECTION_TITLE}>Informations personnelles</button>
              <SectionActions section="personal" />
            </div>
            {editSection === 'personal' && editTruth ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                  {[['Nom', 'name'], ['Email', 'email'], ['Tel', 'phone'], ['LinkedIn', 'linkedin'], ['GitHub', 'github'], ['Lieu', 'location']].map(([label, key]) => (
                    <div key={key}>
                      <div style={{ fontSize: 10, color: 'var(--ink-muted)', marginBottom: 3, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em' }}>{label}</div>
                      <input aria-label={label} value={editTruth.profile[key] || ''} onChange={e => setEditTruth(t => ({ ...t, profile: { ...t.profile, [key]: e.target.value } }))}
                        style={{ width: '100%', padding: '7px 10px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 12, outline: 'none' }} />
                    </div>
                  ))}
                </div>
                <div>
                  <div style={{ fontSize: 10, color: 'var(--ink-muted)', marginBottom: 4, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em' }}>Langues</div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                    {(editTruth.profile.languages || []).map((lang, li) => (
                      <div key={li} className="profile-language-row" style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                        <input aria-label={`Langue ${li + 1}`} value={lang.lang || ''} onChange={e => setEditTruth(t => { const l = [...(t.profile.languages || [])]; l[li] = { ...l[li], lang: e.target.value }; return { ...t, profile: { ...t.profile, languages: l } } })}
                          placeholder="Langue" style={{ flex: 1, padding: '6px 8px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 11, outline: 'none' }} />
                        <input aria-label={`Niveau de la langue ${li + 1}`} value={lang.level || ''} onChange={e => setEditTruth(t => { const l = [...(t.profile.languages || [])]; l[li] = { ...l[li], level: e.target.value }; return { ...t, profile: { ...t.profile, languages: l } } })}
                          placeholder="Niveau" style={{ width: 100, padding: '6px 8px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 11, outline: 'none' }} />
                        <button aria-label="Supprimer cette langue" onClick={() => setEditTruth(t => ({ ...t, profile: { ...t.profile, languages: (t.profile.languages || []).filter((_, i) => i !== li) } }))} style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 14, padding: '0 4px' }}>×</button>
                      </div>
                    ))}
                    <button onClick={() => setEditTruth(t => ({ ...t, profile: { ...t.profile, languages: [...(t.profile.languages || []), { lang: '', level: '' }] } }))} style={{ alignSelf: 'flex-start', fontSize: 11, color: 'var(--ink-muted)', background: 'none', border: '1px dashed var(--line)', borderRadius: 'var(--radius-sm)', padding: '4px 10px', cursor: 'pointer' }}>+ Ajouter une langue</button>
                  </div>
                </div>
              </div>
            ) : (
              <>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6, fontSize: 12 }}>
                  {[['Nom', truth.profile.name], ['Email', truth.profile.email], ['Tel', truth.profile.phone], ['LinkedIn', truth.profile.linkedin], ['Lieu', truth.profile.location], ['GitHub', truth.profile.github]].map(([l, v]) => v ? (
                    <div key={l}><span style={{ color: 'var(--ink-muted)' }}>{l}:</span> <span style={{ color: 'var(--ink)' }}>{v}</span></div>
                  ) : <div key={l} style={{ color: 'var(--ink-muted)', opacity: 0.4, fontSize: 11 }}>{l}: —</div>)}
                </div>
                {truth.profile.languages?.length > 0 && (
                  <div style={{ marginTop: 8, fontSize: 11, color: 'var(--ink-muted)' }}>Langues: {truth.profile.languages.map(l => `${l.lang} (${l.level})`).join(', ')}</div>
                )}
              </>
            )}
          </div>

          {/* ── Compétences ── */}
          <div style={CARD} className="profile-card" data-open={openSections.has('skills') || editSection === 'skills' ? 'true' : undefined}>
            <div className="profile-section-head" style={SECTION_HDR}>
              <button type="button" className="profile-section-title" aria-expanded={openSections.has('skills') || editSection === 'skills'} onClick={() => toggleSection('skills')} style={SECTION_TITLE}>Compétences techniques</button>
              <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                {editSection === 'skills' && (
                  <div style={{ display: 'flex', background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)', padding: 1, gap: 1 }}>
                    {['tech', 'consulting'].map(t => (
                      <button key={t} onClick={() => setSkillTrack(t)} style={{ padding: '2px 8px', borderRadius: 'var(--radius-sm)', fontSize: 10, cursor: 'pointer', background: skillTrack === t ? 'var(--surface-300)' : 'transparent', color: skillTrack === t ? 'var(--ink)' : 'var(--ink-muted)', border: 'none', fontWeight: 600 }}>{t}</button>
                    ))}
                  </div>
                )}
                {editSection !== 'skills' ? (
                  <button onClick={() => { startEdit('skills'); setSkillTrack('tech') }} style={EDIT_BTN}><EditPencil /> Modifier</button>
                ) : (
                  <div className="profile-section-actions">
                    <button onClick={saveTruth} disabled={saving} style={SAVE_BTN}>{saving ? '...' : 'Sauvegarder'}</button>
                    <button onClick={cancelEdit} style={CANCEL_BTN}>Annuler</button>
                  </div>
                )}
              </div>
            </div>
            {editSection === 'skills' && editTruth ? (
              <div>
                <div style={{ display: 'flex', background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)', padding: 2, gap: 2, marginBottom: 12, width: 'fit-content' }}>
                  {['tech', 'consulting'].map(t => (
                    <button key={t} onClick={() => setSkillTrack(t)} style={{ padding: '5px 14px', borderRadius: 'var(--radius-sm)', fontSize: 11, fontWeight: 600, cursor: 'pointer', background: skillTrack === t ? 'var(--surface-300)' : 'transparent', color: skillTrack === t ? 'var(--ink)' : 'var(--ink-muted)', border: 'none' }}>{t}</button>
                  ))}
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {Object.entries(editTruth.skills?.[skillTrack] || {}).map(([cat, val], i) => (
                    <div key={i} className="m-skill-row" style={{ display: 'flex', gap: 6, alignItems: 'flex-start' }}>
                      <input aria-label="Catégorie de compétences" value={cat} onChange={e => renameSkill(skillTrack, cat, e.target.value)}
                        style={{ ...INP, width: 150, flexShrink: 0, fontSize: 11, fontWeight: 600 }} />
                      <input aria-label={`Compétences : ${cat}`} value={val} onChange={e => setSkill(skillTrack, cat, e.target.value)}
                        style={{ ...INP, flex: 1, fontSize: 11 }} />
                      <button aria-label="Supprimer cette catégorie" onClick={() => removeSkillCat(skillTrack, cat)} style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 16, paddingTop: 6, flexShrink: 0 }}>×</button>
                    </div>
                  ))}
                  <button onClick={() => setEditTruth(t => ({ ...t, skills: { ...t.skills, [skillTrack]: { ...(t.skills?.[skillTrack] || {}), 'Nouvelle categorie': '' } } }))}
                    style={{ alignSelf: 'flex-start', fontSize: 11, color: 'var(--ink-muted)', background: 'none', border: '1px dashed var(--line)', borderRadius: 'var(--radius-sm)', padding: '4px 12px', cursor: 'pointer' }}>
                    + Ajouter une catégorie
                  </button>
                </div>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {Object.entries(truth.skills?.tech || {}).map(([cat, val]) => (
                  <div key={cat} style={{ marginBottom: 2 }}>
                    <div style={{ fontSize: 10, fontWeight: 700, color: 'var(--ink-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 4 }}>{cat}</div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 3 }}>
                      {val.split(',').map((s, si) => (
                        <span key={si} style={{ fontSize: 10, padding: '2px 7px', background: 'var(--surface-300)', color: 'var(--ink-muted)', borderRadius: 'var(--radius-md)', border: '1px solid var(--line)' }}>{s.trim()}</span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* ── Certifications ── */}
          <div style={CARD} className="profile-card" data-open={openSections.has('certifications') || editSection === 'certifications' ? 'true' : undefined}>
            <div className="profile-section-head" style={SECTION_HDR}>
              <button type="button" className="profile-section-title" aria-expanded={openSections.has('certifications') || editSection === 'certifications'} onClick={() => toggleSection('certifications')} style={SECTION_TITLE}>Certifications ({(editSection === 'certifications' ? editTruth : truth).certifications?.length || 0})</button>
              <SectionActions section="certifications" />
            </div>
            {editSection === 'certifications' && editTruth ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {(editTruth.certifications || []).map((c, i) => (
                  <div key={i} style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                    <input aria-label={`Certification ${i + 1}`} value={c} onChange={e => setEditTruth(t => { const a = [...(t.certifications || [])]; a[i] = e.target.value; return { ...t, certifications: a } })} style={INP} />
                    <button aria-label="Supprimer cette certification" onClick={() => setEditTruth(t => ({ ...t, certifications: (t.certifications || []).filter((_, ci) => ci !== i) }))} style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 16, flexShrink: 0 }}>×</button>
                  </div>
                ))}
                <button onClick={() => setEditTruth(t => ({ ...t, certifications: [...(t.certifications || []), ''] }))}
                  style={{ alignSelf: 'flex-start', fontSize: 11, color: 'var(--ink-muted)', background: 'none', border: '1px dashed var(--line)', borderRadius: 'var(--radius-sm)', padding: '4px 12px', cursor: 'pointer' }}>
                  + Ajouter une certification
                </button>
              </div>
            ) : (
              <div>
                {(truth.certifications || []).length === 0
                  ? <div style={{ fontSize: 12, color: 'var(--ink-muted)', opacity: 0.5 }}>Aucune certification ajoutée.</div>
                  : (truth.certifications || []).map((c, i) => (
                    <div key={i} style={{ fontSize: 11, color: 'var(--ink-muted)', padding: '3px 0' }}>• {c}</div>
                  ))
                }
              </div>
            )}
          </div>

          </div>{/* end left col */}

          {/* ── RIGHT COLUMN ── */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>

          {/* ── Experiences ──────────────────────────────────── */}
          <div style={CARD} className="profile-card" data-open={openSections.has('experiences') || editSection === 'experiences' ? 'true' : undefined}>
            <div className="profile-section-head" style={SECTION_HDR}>
              <button type="button" className="profile-section-title" aria-expanded={openSections.has('experiences') || editSection === 'experiences'} onClick={() => toggleSection('experiences')} style={SECTION_TITLE}>Experiences ({(editSection === 'experiences' ? editTruth : truth).experiences?.length || 0})</button>
              <SectionActions section="experiences" />
            </div>

            {editSection === 'experiences' && editTruth ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                {editTruth.experiences.map((exp, i) => (
                  <div key={i} style={{ padding: '14px', background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                      <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--ink-muted)', textTransform: 'uppercase' }}>Experience {i + 1}</div>
                      <button aria-label="Supprimer cette expérience" onClick={() => setEditTruth(t => ({ ...t, experiences: t.experiences.filter((_, ei) => ei !== i) }))} style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 16, lineHeight: 1 }}>×</button>
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 10 }}>
                      {[['Entreprise', 'company'], ['Localisation', 'location'], ['Debut', 'date_start'], ['Fin', 'date_end']].map(([label, key]) => (
                        <div key={key}>
                          <label style={LBL}>{label}</label>
                          <input aria-label={`${label}, expérience ${i + 1}`} value={exp[key] || ''} onChange={e => setExp(i, { [key]: e.target.value })} style={INP} />
                        </div>
                      ))}
                      <div>
                        <label style={LBL}>Titre (tech)</label>
                        <input aria-label={`Titre technique, expérience ${i + 1}`} value={exp.titles?.tech || ''} onChange={e => setExpTitle(i, 'tech', e.target.value)} style={INP} />
                      </div>
                      <div>
                        <label style={LBL}>Titre (consulting)</label>
                        <input aria-label={`Titre conseil, expérience ${i + 1}`} value={exp.titles?.consulting || ''} onChange={e => setExpTitle(i, 'consulting', e.target.value)} style={INP} />
                      </div>
                    </div>
                    {/* Stack */}
                    <div style={{ marginBottom: 10 }}>
                      <label style={LBL}>Stack</label>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginBottom: 6 }}>
                        {(exp.stack || []).map((s, si) => (
                          <span key={si} style={{ display: 'inline-flex', alignItems: 'center', gap: 3, padding: '2px 8px', background: 'var(--surface-300)', color: 'var(--ink)', borderRadius: 'var(--radius-md)', fontSize: 11, border: '1px solid var(--line)' }}>
                            {s}
                            <button aria-label="Retirer cette technologie" onClick={() => setExpStack(i, exp.stack.filter((_, xi) => xi !== si))} style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 13, padding: 0, lineHeight: 1 }}>×</button>
                          </span>
                        ))}
                      </div>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <input aria-label={`Ajouter une technologie, expérience ${i + 1}`} value={newStackVal[i] || ''} onChange={e => setNewStackVal(v => ({ ...v, [i]: e.target.value }))}
                          onKeyDown={e => { if (e.key === 'Enter' && (newStackVal[i] || '').trim()) { setExpStack(i, [...(exp.stack || []), newStackVal[i].trim()]); setNewStackVal(v => ({ ...v, [i]: '' })) } }}
                          placeholder="ex: Docker" style={{ ...INP, width: 'auto', flex: 1 }} />
                        <button onClick={() => { if ((newStackVal[i] || '').trim()) { setExpStack(i, [...(exp.stack || []), newStackVal[i].trim()]); setNewStackVal(v => ({ ...v, [i]: '' })) } }}
                          style={{ padding: '7px 12px', background: 'var(--surface-300)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink-muted)', fontSize: 12, cursor: 'pointer' }}>+</button>
                      </div>
                    </div>
                    {/* Bullets */}
                    <div>
                      <label style={LBL}>Réalisations</label>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                        {(exp.bullets_pool?.tech || []).map((b, bi) => (
                          <div key={bi} style={{ display: 'flex', gap: 6, alignItems: 'flex-start' }}>
                            <textarea aria-label={`Réalisation ${bi + 1}, expérience ${i + 1}`} value={b} onChange={e => { const bullets = [...(exp.bullets_pool?.tech || [])]; bullets[bi] = e.target.value; setExpBullets(i, bullets) }}
                              style={{ flex: 1, padding: '7px 10px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 11, lineHeight: 1.5, resize: 'vertical', outline: 'none', fontFamily: 'inherit', minHeight: 60 }} />
                            <button aria-label="Supprimer cette réalisation" onClick={() => setExpBullets(i, (exp.bullets_pool?.tech || []).filter((_, bi2) => bi2 !== bi))}
                              style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 16, paddingTop: 8, flexShrink: 0 }}>×</button>
                          </div>
                        ))}
                        <button onClick={() => setExpBullets(i, [...(exp.bullets_pool?.tech || []), ''])}
                          style={{ alignSelf: 'flex-start', fontSize: 11, color: 'var(--ink-muted)', background: 'none', border: '1px dashed var(--line)', borderRadius: 'var(--radius-sm)', padding: '4px 12px', cursor: 'pointer' }}>+ Ajouter une réalisation</button>
                      </div>
                    </div>
                  </div>
                ))}
                <button onClick={() => setEditTruth(t => ({ ...t, experiences: [...(t.experiences || []), { id: `exp_${Date.now()}`, company: '', titles: { tech: '', consulting: '' }, date_start: '', date_end: '', location: '', stack: [], bullets_pool: { tech: [] } }] }))}
                  style={{ padding: '10px', background: 'transparent', border: '1px dashed var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink-muted)', fontSize: 12, cursor: 'pointer', width: '100%' }}>
                  + Ajouter une experience
                </button>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {(truth.experiences || []).map((exp, i) => {
                  const isExpanded = expandedExp[i]
                  const bullets = exp.bullets_pool?.tech || exp.bullets_pool?.consulting || []
                  return (
                    <div key={i} style={{ padding: '12px 14px', background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)' }}>
                      <div className="m-exp-head" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 4 }}>
                        <div>
                          <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--ink)' }}>{exp.company}</div>
                          <div style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 1 }}>{exp.titles?.tech || exp.titles?.consulting || ''} {exp.location ? `· ${exp.location}` : ''}</div>
                        </div>
                        <div style={{ fontSize: 10, color: 'var(--ink-muted)', flexShrink: 0, marginLeft: 8 }}>{exp.date_start} — {exp.date_end || 'Present'}</div>
                      </div>
                      {exp.stack?.length > 0 && <div style={{ fontSize: 10, color: 'var(--brand-text)', marginBottom: 6, marginTop: 4, fontFamily: 'monospace' }}>{exp.stack.join(' · ')}</div>}
                      {bullets.length > 0 && (
                        <div>
                          {(isExpanded ? bullets : bullets.slice(0, 3)).map((b, j) => (
                            <div key={j} className="m-exp-bullet" style={{ fontSize: 11, color: 'var(--ink-muted)', paddingLeft: 10, borderLeft: '2px solid var(--line)', lineHeight: 1.5, marginBottom: 3 }}>{b}</div>
                          ))}
                          {bullets.length > 3 && (
                            <button className="m-exp-more" onClick={() => setExpandedExp(e => ({ ...e, [i]: !e[i] }))} style={{ marginTop: 4, fontSize: 10, color: 'var(--ink-muted)', background: 'none', border: 'none', cursor: 'pointer', textDecoration: 'underline', padding: 0 }}>
                              {isExpanded ? 'Voir moins' : `+ ${bullets.length - 3} autres réalisations`}
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </div>

          {/* ── Formation ──────────────────────────────────── */}
          <div style={CARD} className="profile-card" data-open={openSections.has('education') || editSection === 'education' ? 'true' : undefined}>
            <div className="profile-section-head" style={SECTION_HDR}>
              <button type="button" className="profile-section-title" aria-expanded={openSections.has('education') || editSection === 'education'} onClick={() => toggleSection('education')} style={SECTION_TITLE}>Formation ({(editSection === 'education' ? editTruth : truth).education?.length || 0})</button>
              <SectionActions section="education" />
            </div>
            {editSection === 'education' && editTruth ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {editTruth.education.map((edu, i) => (
                  <div key={i} style={{ padding: '14px', background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                      <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--ink-muted)', textTransform: 'uppercase' }}>Formation {i + 1}</div>
                      <button aria-label="Supprimer cette formation" onClick={() => setEditTruth(t => ({ ...t, education: t.education.filter((_, ei) => ei !== i) }))} style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 16 }}>×</button>
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                      <div style={{ gridColumn: '1 / -1' }}>
                        <label style={LBL}>Etablissement</label>
                        <input aria-label={`Établissement, formation ${i + 1}`} value={edu.school || ''} onChange={e => setEdu(i, { school: e.target.value })} style={INP} />
                      </div>
                      <div style={{ gridColumn: '1 / -1' }}>
                        <label style={LBL}>Diplôme / Mention</label>
                        <input aria-label={`Diplôme, formation ${i + 1}`} value={edu.degree || ''} onChange={e => setEdu(i, { degree: e.target.value })} style={INP} />
                      </div>
                      {[['Debut', 'date_start'], ['Fin', 'date_end'], ['Lieu', 'location']].map(([label, key]) => (
                        <div key={key}>
                          <label style={LBL}>{label}</label>
                          <input aria-label={`${label}, formation ${i + 1}`} value={edu[key] || ''} onChange={e => setEdu(i, { [key]: e.target.value })} style={INP} />
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
                <button onClick={() => setEditTruth(t => ({ ...t, education: [...(t.education || []), { id: `edu_${Date.now()}`, school: '', degree: '', date_start: '', date_end: '', location: '' }] }))}
                  style={{ padding: '10px', background: 'transparent', border: '1px dashed var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink-muted)', fontSize: 12, cursor: 'pointer', width: '100%' }}>
                  + Ajouter une formation
                </button>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
                {(truth.education || []).map((edu, i) => (
                  <div key={i} style={{ padding: '10px 0', borderBottom: i < (truth.education.length - 1) ? '1px solid var(--line)' : 'none' }}>
                    <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--ink)' }}>{edu.school}</div>
                    <div style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 1 }}>{edu.degree} {edu.date_start && `(${edu.date_start}–${edu.date_end || ''})`}</div>
                    {edu.location && <div style={{ fontSize: 10, color: 'var(--ink-muted)', marginTop: 1 }}>{edu.location}</div>}
                  </div>
                ))}
              </div>
            )}
          </div>

          </div>
        </div>
      )}


    </div>
  )
}

// ─── Template Library ────────────────────────────────────────────────────────

function TemplateLibrary({ onSelect }) {
  const [data, setData] = useState(null)
  const [tab, setTab] = useState('letter') // 'cv' | 'letter'
  const [selected, setSelected] = useState(null)
  const [previewUrl, setPreviewUrl] = useState(null)
  const [loadingPreview, setLoadingPreview] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    apiFetch('/api/templates/library').then(r => r.json()).then(setData).catch(() => {})
  }, [])

  const templates = tab === 'cv' ? (data?.cvs || []) : (data?.letters || [])

  // Auto-load first template preview
  useEffect(() => {
    if (templates.length && !selected) {
      loadPreview(templates[0])
    }
  }, [templates.length, tab])

  const loadPreview = async (tpl) => {
    setSelected(tpl.id)
    setLoadingPreview(true)
    try {
      const r = await apiFetch(tpl.preview_url)
      if (previewUrl) URL.revokeObjectURL(previewUrl)
      const blob = await r.blob()
      setPreviewUrl(URL.createObjectURL(blob))
    } catch {}
    setLoadingPreview(false)
  }

  const handleSelect = async (id) => {
    setSaving(true)
    try {
      await apiFetch('/api/templates/library/select', { method: 'POST', body: JSON.stringify({ letter_id: id }) })
      if (onSelect) onSelect(id)
    } catch {}
    setSaving(false)
  }

  if (!data) return <div style={{ padding: 40, textAlign: 'center', color: 'var(--ink-muted)', fontSize: 13 }}>Chargement...</div>

  return (
    <div className="m-template-library" style={{ display: 'flex', gap: 20, minHeight: 500 }}>
      {/* Template grid */}
      <div style={{ width: 300, flexShrink: 0 }}>
        {/* Tab toggle */}
        <div style={{ display: 'flex', background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)', padding: 3, gap: 2, marginBottom: 14 }}>
          {[{ v: 'cv', l: 'CV' }, { v: 'letter', l: 'Lettre' }].map(t => (
            <button key={t.v} onClick={() => { setTab(t.v); setSelected(null); setPreviewUrl(null) }} style={{
              flex: 1, background: tab === t.v ? 'var(--surface-300)' : 'transparent',
              color: tab === t.v ? 'var(--ink)' : 'var(--ink-muted)',
              border: 'none', borderRadius: 'var(--radius-sm)', padding: '7px 12px', cursor: 'pointer', fontSize: 12, fontWeight: 600,
            }}>{t.l}</button>
          ))}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          {templates.map(tpl => (
            <button key={tpl.id} onClick={() => loadPreview(tpl)} style={{
              display: 'flex', alignItems: 'center', gap: 10, padding: '10px 12px',
              background: selected === tpl.id ? 'var(--surface-300)' : 'var(--surface-200)',
              border: selected === tpl.id ? '1px solid var(--brand-text)' : '1px solid var(--line)',
              borderRadius: 'var(--radius-sm)', cursor: 'pointer', textAlign: 'left', transition: 'all 0.15s',
            }}>
              <div style={{ width: 36, height: 44, background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="var(--ink-muted)" strokeWidth={1.5}><path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
              </div>
              <div>
                <div style={{ fontSize: 13, fontWeight: 600, color: selected === tpl.id ? 'var(--ink)' : 'var(--ink-muted)' }}>{tpl.name}</div>
                <div style={{ fontSize: 10, color: 'var(--ink-muted)', marginTop: 2 }}>{tpl.style} — {tpl.desc}</div>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Preview */}
      <div style={{ flex: 1, background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-md)', overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
        {!selected ? (
          <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', flexDirection: 'column', gap: 10 }}>
            <svg width="32" height="32" fill="none" viewBox="0 0 24 24" stroke="var(--ink-muted)" strokeWidth={1}><path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
            <div style={{ fontSize: 13, color: 'var(--ink-muted)' }}>Selectionnez un template pour l'apercu</div>
          </div>
        ) : loadingPreview ? (
          <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <div style={{ width: 20, height: 20, border: '2px solid var(--line)', borderTopColor: 'var(--ink-muted)', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
          </div>
        ) : previewUrl ? (
          <>
            <iframe src={`${previewUrl}#toolbar=0&navpanes=0&zoom=67`} style={{ flex: 1, border: 'none', background: '#fff' }} title="Template preview" />
            <div style={{ padding: '10px 16px', borderTop: '1px solid var(--line)', display: 'flex', justifyContent: 'flex-end' }}>
              <button onClick={() => handleSelect(selected)} disabled={saving} style={{
                padding: '8px 20px', background: 'var(--brand)', color: 'var(--on-brand)', border: 'none',
                borderRadius: 'var(--radius-sm)', fontSize: 13, fontWeight: 600, cursor: saving ? 'wait' : 'pointer',
              }}>{saving ? 'Sauvegarde...' : 'Utiliser ce template'}</button>
            </div>
          </>
        ) : null}
      </div>
    </div>
  )
}

function TemplateEditor() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState(null)
  const [customCv, setCustomCv] = useState('')
  const [customLetter, setCustomLetter] = useState('')
  const [previewKey, setPreviewKey] = useState(0)

  useEffect(() => {
    apiFetch('/api/templates').then(r => r.json()).then(d => {
      setData(d)
      setCustomCv(d.cv_custom || '')
      setCustomLetter(d.letter_custom || '')
      setLoading(false)
    }).catch(() => setLoading(false))
  }, [])

  const apiPut = async (body) => {
    setSaving(true); setMsg(null)
    try {
      const r = await apiFetch('/api/templates', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      const d = await r.json()
      if (d.ok) {
        setData(prev => ({
          ...prev, ...d.config,
          ...(body.cv_custom != null ? { cv_custom: body.cv_custom } : {}),
          ...(body.letter_custom != null ? { letter_custom: body.letter_custom } : {}),
        }))
        setMsg({ type: 'ok', text: 'Sauvegarde' })
      } else setMsg({ type: 'err', text: d.error || 'Erreur' })
    } catch (e) { setMsg({ type: 'err', text: e.message }) }
    finally { setSaving(false) }
  }

  const makeUploadHandler = (kind) => (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => {
      const content = ev.target.result
      if (kind === 'cv') { setCustomCv(content); apiPut({ cv_custom: content, cv_active: 'custom' }) }
      else { setCustomLetter(content); apiPut({ letter_custom: content, letter_active: 'custom' }) }
    }
    reader.readAsText(file)
    e.target.value = ''
  }

  if (loading || !data) return <div style={{ textAlign: 'center', padding: '80px 0', color: 'var(--ink-muted)', fontSize: 14 }}>Chargement...</div>

  return (
    <div className="m-profile" style={{ paddingTop: 24 }}>
      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--ink)', letterSpacing: '-0.02em' }}>Templates</div>
        <div style={{ fontSize: 13, color: 'var(--ink-muted)', marginTop: 4 }}>Visualise et personnalise tes templates de CV et de lettre.</div>
      </div>

      {msg && (
        <div style={{ padding: '10px 16px', borderRadius: 'var(--radius-sm)', fontSize: 12, fontWeight: 500, background: msg.type === 'ok' ? 'var(--score-a-soft)' : 'var(--danger-soft)', color: msg.type === 'ok' ? 'var(--score-a)' : 'var(--danger)', border: `1px solid ${msg.type === 'ok' ? 'var(--score-a)' : 'var(--danger)'}`, marginBottom: 16, animation: 'fadeUp 0.2s ease' }}>
          {msg.text}
        </div>
      )}

      <CvLayoutPanel initial={data.cv_layout} active={data.cv_active === 'layout'}
        onApply={async layout => { await apiPut({ cv_layout: layout, cv_active: 'layout' }); setData(prev => ({ ...prev, cv_layout: layout, cv_active: 'layout' })); setPreviewKey(k => k + 1) }} />

      {/* Template Library */}
      <div style={{ marginBottom: 32 }}>
        <div style={{ fontSize: 16, fontWeight: 600, color: 'var(--ink)', marginBottom: 14 }}>Choisir un template</div>
        <TemplateLibrary onSelect={(id) => setMsg({ type: 'ok', text: `Template "${id}" selectionne` })} />
      </div>

      {/* PDF Previews — side by side */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20, marginBottom: 24 }}>
        <TemplatePreview kind="cv" refreshKey={previewKey} />
        <TemplatePreview kind="letter" />
      </div>

      {/* Template editors below */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        <TemplateCard
          kind="cv" label="CV" icon=""
          activeVariant={data.cv_active || 'default'}
          defaultContent={data.cv_default || ''}
          customContent={customCv}
          hasCustom={!!data.cv_custom}
          onActivate={(v) => apiPut({ cv_active: v })}
          onUpload={makeUploadHandler('cv')}
          onCustomChange={setCustomCv}
          onSave={() => apiPut({ cv_custom: customCv, cv_active: 'custom' })}
          saving={saving}
        />
        <TemplateCard
          kind="letter" label="Lettre de motivation" icon=""
          activeVariant={data.letter_active || 'default'}
          defaultContent={data.letter_default || ''}
          customContent={customLetter}
          hasCustom={!!data.letter_custom}
          onActivate={(v) => apiPut({ letter_active: v })}
          onUpload={makeUploadHandler('letter')}
          onCustomChange={setCustomLetter}
          onSave={() => apiPut({ letter_custom: customLetter, letter_active: 'custom' })}
          saving={saving}
        />
      </div>
    </div>
  )
}

// Cards move between columns like on a board: drag with the mouse, or press
// and hold then drag on a phone. The move shows at once; the server confirms it.
function useBoardDrag(onDrop, boardRef) {
  const [drag, setDrag] = useState(null)
  const live = useRef(null)
  const start = (event, app) => {
    if (event.button > 0 || event.target.closest('button, a, input, select, textarea, summary, label, .kanban-card-details')) return
    const card = event.currentTarget
    const rect = card.getBoundingClientRect()
    const origin = { x: event.clientX, y: event.clientY }
    const touch = event.pointerType === 'touch'
    let active = false
    let timer = null
    const stopScroll = touchEvent => { if (active) touchEvent.preventDefault() }
    const begin = (x, y) => {
      active = true
      live.current = { app, from: app.status || 'to_apply', over: app.status || 'to_apply', x, y, dx: origin.x - rect.left, dy: origin.y - rect.top, width: rect.width }
      setDrag({ ...live.current })
      navigator.vibrate?.(8)
    }
    const move = moveEvent => {
      if (!active) {
        const distance = Math.hypot(moveEvent.clientX - origin.x, moveEvent.clientY - origin.y)
        if (touch) { if (distance > 10) finish(); return }  // the finger scrolls: no drag
        if (distance < 6) return
        begin(moveEvent.clientX, moveEvent.clientY)
      }
      moveEvent.preventDefault()
      const column = document.elementFromPoint(moveEvent.clientX, moveEvent.clientY)?.closest('[data-col]')?.dataset.col
      live.current = { ...live.current, x: moveEvent.clientX, y: moveEvent.clientY, over: column || live.current.over }
      setDrag({ ...live.current })
      const board = boardRef.current
      if (board) {
        const box = board.getBoundingClientRect()
        if (moveEvent.clientX < box.left + 60) board.scrollLeft -= 14
        else if (moveEvent.clientX > box.right - 60) board.scrollLeft += 14
      }
    }
    const finish = () => {
      clearTimeout(timer)
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', up)
      window.removeEventListener('pointercancel', finish)
      window.removeEventListener('touchmove', stopScroll)
      const done = active && live.current
      active = false
      live.current = null
      setDrag(null)
      return done
    }
    const up = () => {
      const done = finish()
      if (done && done.over !== done.from) onDrop(done.app, done.over)
    }
    if (touch) timer = setTimeout(() => begin(origin.x, origin.y), 280)
    window.addEventListener('pointermove', move, { passive: false })
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', finish)
    window.addEventListener('touchmove', stopScroll, { passive: false })
  }
  return [drag, start]
}

const COLUMN_PAGE = 6

function KanbanBoard({ applications, onStatusChange, onNotesChange, onSentDate }) {
  const [kanbanSearch, setKanbanSearch] = useState('')
  const [moved, setMoved] = useState({})
  const [limits, setLimits] = useState({})
  const boardRef = useRef(null)
  const drop = async (app, status) => {
    setMoved(current => ({ ...current, [app.id]: status }))
    try { await onStatusChange(app.id, status) }
    finally { setMoved(current => { const next = { ...current }; delete next[app.id]; return next }) }
  }
  const [drag, startDrag] = useBoardDrag(drop, boardRef)
  const statusOf = app => moved[app.id] || app.status || 'to_apply'
  const q = kanbanSearch.trim().toLowerCase()
  const idMatch = q.match(/^#?(\d+)$/)
  const filtered = q
    ? applications.filter(a => idMatch ? a.id === Number(idMatch[1]) : (a.company?.toLowerCase().includes(q) || a.role?.toLowerCase().includes(q) || a.notes?.toLowerCase().includes(q) || a.location?.toLowerCase().includes(q)))
    : applications
  return (
    <div>
      <div className="page-head">
        <h1 className="page-title">Tes candidatures</h1>
        <p className="page-summary"><span className="figure">{applications.length}</span> au total. Glisse une carte vers une autre colonne pour changer son étape.</p>
      </div>
      {!applications.length ? <div className="empty">Aucune candidature pour l'instant. Ouvre une offre, puis appuie sur « J'ai envoyé ma candidature » une fois envoyée, avec ou sans CV généré ici.</div> : <>
        <FollowUpList applications={applications} onFollowedUp={onStatusChange} />
        <div className="toolbar">
          <div className="search" style={{ maxWidth: 380 }}>
            <svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round"><path d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>
            <input type="text" aria-label="Rechercher une candidature" placeholder="Entreprise, poste, ville ou #ID" value={kanbanSearch} onChange={e => setKanbanSearch(e.target.value)} />
          </div>
        </div>
        <div className={`kanban${drag ? ' is-dragging' : ''}`} ref={boardRef}>
          {KANBAN_COLS.map(col => {
            // Due follow-ups first, then the most recent: a long column shows its first cards only.
            const cards = filtered.filter(a => statusOf(a) === col).sort((a, b) =>
              (Number(isFollowUpDue(b)) - Number(isFollowUpDue(a))) || (b.sent_at || b.apply_date || '').localeCompare(a.sent_at || a.apply_date || '') || b.id - a.id)
            const limit = q ? cards.length : (limits[col] || COLUMN_PAGE)
            const shown = cards.slice(0, limit)
            const hidden = cards.length - shown.length
            const over = drag && drag.over === col && drag.from !== col
            return (
              <div key={col} data-col={col} className={`kanban-col${over ? ' is-over' : ''}`} style={{ '--col-color': STATUS_CONFIG[col].color }}>
                <div className="kanban-head">
                  <span className="kanban-dot" />
                  {STATUS_CONFIG[col].label}
                  <span className="kanban-count">{cards.length}</span>
                </div>
                <div className="kanban-cards">
                  {shown.map(app => <KanbanCard key={app.id} app={{ ...app, status: statusOf(app) }} dragging={drag?.app.id === app.id} onDragStart={startDrag} onStatusChange={onStatusChange} onNotesChange={onNotesChange} onSentDate={onSentDate} />)}
                  {over && <div className="kanban-drop">Déposer ici</div>}
                  {cards.length === 0 && !over && <div className="kanban-empty">Rien ici</div>}
                  {hidden > 0 && <button className="kanban-page" onClick={() => setLimits(current => ({ ...current, [col]: limit + COLUMN_PAGE }))}>
                    Afficher {Math.min(hidden, COLUMN_PAGE)} de plus <span className="figure">· {hidden} restantes</span>
                  </button>}
                  {!q && limit > COLUMN_PAGE && hidden === 0 && cards.length > COLUMN_PAGE && <button className="kanban-page" onClick={() => setLimits(current => ({ ...current, [col]: COLUMN_PAGE }))}>Réduire la colonne</button>}
                </div>
              </div>
            )
          })}
        </div>
        {drag && <div className="kanban-ghost" style={{ left: drag.x - drag.dx, top: drag.y - drag.dy, width: drag.width }} aria-hidden="true">
          <div className="kanban-company">{drag.app.company || 'Client non communiqué'}</div>
          <div className="kanban-role">{drag.app.role}</div>
          <ApplicationPlace app={drag.app} />
        </div>}
      </>}
    </div>
  )
}

function RejectedOffers() {
  const [state, setState] = useState({ loaded: false, offers: [], logged: false, error: false })
  const load = event => {
    if (!event.currentTarget.open || state.loaded) return
    setState(current => ({ ...current, loading: true, error: false }))
    apiFetch('/api/offers/rejected').then(response => response.json())
      .then(data => setState({ loaded: true, offers: data.offers || [], logged: !!data.logged, error: false }))
      .catch(() => setState({ loaded: false, offers: [], logged: false, error: true }))
  }
  const groups = {}
  state.offers.forEach(offer => { (groups[offer.reason] = groups[offer.reason] || []).push(offer) })
  const ordered = Object.entries(groups).sort((a, b) => b[1].length - a[1].length)
  return (
    <details className="rejected" onToggle={load}>
      <summary>Voir les offres écartées{state.loaded ? ` (${state.offers.length})` : ''}</summary>
      <p className="offer-note">Vérifie ici ce que le tri a retiré, et ouvre une offre si le motif te semble faux.</p>
      {state.loading && <p className="offer-note" role="status">Chargement…</p>}
      {state.error && <div role="alert" className="offer-gaps">Liste indisponible. Referme et rouvre pour réessayer.</div>}
      {state.loaded && !state.logged && <p className="offer-note">La liste complète sera disponible après ton prochain scan.</p>}
      {state.loaded && state.logged && !state.offers.length && <p className="offer-note">Aucune offre écartée au dernier scan.</p>}
      {ordered.map(([reason, offers]) => (
        <details key={reason} className="rejected-group">
          <summary>{reason} (<span className="figure">{offers.length}</span>)</summary>
          <ul>
            {offers.slice(0, 100).map(offer => <li key={offer.url}>
              {/^https?:\/\//i.test(offer.url || '') ? <a href={offer.url} target="_blank" rel="noopener noreferrer">{offer.title || 'Offre sans titre'} ↗</a> : (offer.title || 'Offre sans titre')}
              <span className="offer-note"> {[offer.company, offer.location].filter(Boolean).join(' · ')}</span>
            </li>)}
          </ul>
        </details>
      ))}
    </details>
  )
}

// ─── Offer Card ──────────────────────────────────────────────────────────────

const _GENERIC_COMPANIES = /^(confidentiel|entreprise|cabinet|esn|ssii|consulting|groupe|societe|client|recrutement|non\s*communiqu)/i

function OfferCard({ offer, generated, onGenerate, isLiked, onToggleLike, onOpenPreview, onPrepare }) {
  const hasGen = generated && generated !== 'loading'
  const rate = rateLabel(offer)
  const place = [...new Set((offer.location || '').split(',').map(part => part.trim()).filter(Boolean))].join(', ')
  const meta = [place, REMOTE_LABELS[offer.remote], expLabel(offer), offer.duration === '1 ans' ? '1 an' : offer.duration, publishedLabel(offer.days_ago)].filter(Boolean)
  const isAnon = !offer.company || offer.company.length < 3 || _GENERIC_COMPANIES.test(offer.company)
  const link = linkStatus(offer)
  const sourceLabel = SOURCE_LABELS[offer.source] || offer.source

  return (
    <article className="offer" onClick={() => hasGen && onOpenPreview ? onOpenPreview(offer, generated) : onPrepare?.(offer)}>
      <div className="offer-top">
        <PriorityBadge offer={offer} />
        <button className="icon-btn" aria-label={isLiked ? 'Retirer des likes' : 'Ajouter aux likes'} aria-pressed={!!isLiked} onClick={event => { event.stopPropagation(); onToggleLike?.(offer.url) }}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill={isLiked ? 'var(--brand)' : 'none'} stroke={isLiked ? 'var(--brand)' : 'currentColor'} strokeWidth={1.75}><path strokeLinecap="round" strokeLinejoin="round" d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z" /></svg>
        </button>
      </div>
      <div>
        <h3 className="offer-title">{offer.title}</h3>
        <VerdictReason offer={offer} />
        <div className="offer-sub">{isAnon ? 'Client non communiqué' : offer.company}</div>
      </div>
      {rate && <div className="offer-rate">{rate}</div>}
      <div className="offer-meta">{meta.join(' · ')}</div>
      <div className="badges">
        {offer.focus_reason && <span className="chip chip-brand">{offer.focus_reason}</span>}
        {offer.contract && <span className="chip">{offer.contract}</span>}
        {offer.source_url
          ? <a className="chip" href={offer.source_url} target="_blank" rel="noopener noreferrer" onClick={event => event.stopPropagation()}>{sourceLabel} ↗</a>
          : <span className="chip">{sourceLabel}</span>}
        {hasGen && <span className="chip chip-ready">CV prêt</span>}
        {offer._applied && <span className="chip chip-ready">{APPLIED_LABELS[offer._applied] || 'Déjà postulé'}</span>}
        {offer.source === 'francetravail' && offer.title && <a className="chip" href={originalSearchUrl(offer, isAnon)} target="_blank" rel="noopener noreferrer" onClick={event => event.stopPropagation()}>Chercher l'annonce d'origine ↗</a>}
      </div>
      {offer.matched_skills?.length > 0 && <div className="offer-note"><strong style={{ fontWeight: 500, color: 'var(--ink)' }}>En commun :</strong> {offer.matched_skills.slice(0, 4).join(' · ')}</div>}
      {offer.location_warning && <div className="offer-gaps">{offer.location_warning}</div>}
      {link && !link.direct && <div className="offer-link">
        <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round"><path d="M10 13a5 5 0 007.5.5l3-3a5 5 0 00-7-7l-1.7 1.7" /><path d="M14 11a5 5 0 00-7.5-.5l-3 3a5 5 0 007 7l1.7-1.7" /></svg>
        {link.text}
      </div>}
      <div className="offer-actions">
        <button className="btn btn-primary" onClick={event => { event.stopPropagation(); onPrepare?.(offer) }}>Préparer</button>
        {hasGen
          ? <button className="btn" onClick={event => { event.stopPropagation(); onOpenPreview?.(offer, generated) }}>Voir le CV</button>
          : <button className="btn" disabled={generated === 'loading'} onClick={event => { event.stopPropagation(); onGenerate(offer) }}>{generated === 'loading' ? <><span className="spinner" />En cours…</> : 'Générer le CV'}</button>}
      </div>
    </article>
  )
}

// France Travail shows only the title of partner offers; a search opened by the
// user can lead to the original listing with its full text and rate.
function originalSearchUrl(offer, isAnon) {
  const city = (offer.location || '').replace(/^\d+\s*-\s*/, '').split(',')[0].trim()
  const title = offer.title
    .replace(/\(IT\)|\/\s*Freelance|\(?\bH\s*\/\s*F\b\)?/gi, ' ')
    .replace(/\s+/g, ' ').replace(/[\s/]+$/, '').trim()
  const terms = [`"${title}"`, isAnon ? '' : offer.company, city, '-site:francetravail.fr'].filter(Boolean)
  return `https://www.google.com/search?q=${encodeURIComponent(terms.join(' '))}`
}

// The same mission is often relayed by several sites: an application matches an
// offer by link, or by title when the companies do not contradict each other.
const normalizeLabel = text => (text || '').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
  .replace(/\(?\b[hfx]\s*\/\s*[hfx](\s*\/\s*[hfx])?\b\)?/g, ' ').match(/[a-z0-9+#]+/g)?.join(' ') || ''
function sameOffer(app, offer) {
  if (app.apply_link && app.apply_link === offer.url) return true
  const role = normalizeLabel(app.role), title = normalizeLabel(offer.title)
  if (!role || role !== title) return false
  const a = normalizeLabel(app.company).replace(/ /g, ''), b = normalizeLabel(offer.company).replace(/ /g, '')
  return !a || !b || a.includes(b) || b.includes(a)
}
const APPLIED_LABELS = { applied: 'Déjà postulé', followup: 'Relancé', interview: 'Entretien', offer: 'Proposition reçue', rejected: 'Refusé' }

// ─── Offer Row ───────────────────────────────────────────────────────────────

function OfferRow({ offer, applied, onPrepare }) {
  return (
    <button className="offer-row" onClick={() => onPrepare?.(offer)}>
      <PriorityBadge offer={offer} short />
      <div className="offer-row-main">
        <div className="offer-row-title">{offer.title}</div>
        <div className="offer-sub">{offer.company}</div>
      </div>
      {offer._applied ? <span className="chip chip-ready">{APPLIED_LABELS[offer._applied] || 'Déjà postulé'}</span> : applied && <span className="chip chip-ready">CV prêt</span>}
      <span className="offer-row-side">{offer.location}</span>
      <span className="offer-row-side">{SOURCE_LABELS[offer.source] || offer.source}</span>
      <span className="offer-row-side figure">{daysLabel(offer.days_ago)}</span>
    </button>
  )
}

// ─── Home ────────────────────────────────────────────────────────────────────

function PanelRow({ label, value }) {
  return <div className="home-panel-row"><span>{label}</span><span className="figure">{value}</span></div>
}

function HomeFeature({ title, text, action, onAction, children }) {
  return (
    <section className="home-feature">
      <h3 className="home-feature-title">{title}</h3>
      <p>{text}</p>
      <button className="link-button" onClick={onAction}>{action} →</button>
      <div className="home-panel">{children}</div>
    </section>
  )
}

function isoDaysAgo(days) {
  const date = new Date()
  date.setDate(date.getDate() - days)
  return date.toISOString().slice(0, 10)
}

function HomePage({ offers, counts, applications, scanLabel, onShowOffers, onShowKanban, onFollowedUp, onConfirmSent }) {
  const ongoing = applications.filter(app => !['rejected', 'offer'].includes(app.status || 'to_apply')).length
  const toFollowUp = applications.filter(isFollowUpDue).length
  const weekStart = isoDaysAgo(7)
  const sentThisWeek = applications.filter(app => app.sent_at && app.sent_at.slice(0, 10) > weekStart).length
  // A work page: today's numbers, the next offer to send, then the follow-ups due.
  return (
    <div className="home-work">
      <div className="home-today">
        <h1 className="home-today-title">Aujourd'hui</h1>
        <div className="home-stats">
          <button className="home-stat" onClick={() => onShowOffers('go')}><span className="home-stat-value">{(counts.go || 0) + (counts.prep || 0)}</span><span className="home-stat-label">React ou Java à envoyer</span></button>
          <button className="home-stat" onClick={onShowKanban}><span className="home-stat-value">{toFollowUp}</span><span className="home-stat-label">Relances dues</span></button>
          <button className="home-stat" onClick={onShowKanban}><span className="home-stat-value">{sentThisWeek}</span><span className="home-stat-label">Envoyées en 7 jours</span></button>
          <button className="home-stat" onClick={onShowKanban}><span className="home-stat-value">{ongoing}</span><span className="home-stat-label">Candidatures en cours</span></button>
        </div>
        {scanLabel && <div className="offer-note">Dernier scan : {scanLabel}. <button className="link-button" onClick={() => onShowOffers(null)}>Toutes les offres →</button></div>}
      </div>
      <QuickApplyQueue offers={offers} onConfirmSent={onConfirmSent} />
      <FollowUpList applications={applications} onFollowedUp={onFollowedUp} />
    </div>
  )
}

// ─── Account menu ────────────────────────────────────────────────────────────

function AccountMenu({ user, items, profiles, activeProfileId, generationLabel, generationValue, onNavigate, onActivateProfile, signOut }) {
  const active = profiles.find(item => item.id === activeProfileId)
  const name = user?.user_metadata?.full_name || active?.name || user?.email?.split('@')[0] || 'Mon compte'
  const incomplete = active && active.completeness != null && active.completeness < 100
  return (
    <div className="account-menu" role="menu" onClick={event => event.stopPropagation()}>
      <div className="account-head">
        <div className="account-name">{name}</div>
        <div className="account-sub">
          <span>{active?.type || 'Freelance'}</span>
          <button className="link-button" onClick={() => onNavigate('profile')}>Modifier le profil</button>
        </div>
      </div>
      <div className="menu-group">
        {items.map(item => (
          <button key={item.id} role="menuitem" className="menu-item" onClick={() => onNavigate(item.id)}>
            {item.icon}{item.label}
            {item.count > 0 && <span className="nav-count">{item.count}</span>}
          </button>
        ))}
      </div>
      {incomplete && <div className="menu-card">
        <strong>Complète ton profil</strong>
        Ton profil est rempli à <span className="figure">{active.completeness} %</span>. C'est la seule source utilisée pour tes candidatures.
        <button className="btn btn-small" onClick={() => onNavigate('profile')}>Compléter</button>
      </div>}
      {profiles.length > 1 && <div className="menu-group">
        <div className="menu-label">Profils</div>
        {profiles.map(item => (
          <button key={item.id} role="menuitem" className="menu-item" aria-current={item.id === activeProfileId ? 'true' : undefined} onClick={() => onActivateProfile(item)}>
            <span className={`menu-dot${item.id === activeProfileId ? ' on' : ''}`} />{item.name}
            <span className="nav-count">{item.completeness} %</span>
          </button>
        ))}
      </div>}
      <div className="menu-group">
        <button role="menuitem" className="menu-item" onClick={() => onNavigate('profile')}>
          <svg width="20" height="20" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round"><path d="M12 5v14M5 12h14" /></svg>
          Nouveau profil
        </button>
        <div className="menu-item" style={{ cursor: 'default', background: 'none', color: 'var(--ink-muted)', fontSize: 13 }}>
          {generationLabel}<span className="nav-count">{generationValue}</span>
        </div>
        {localMode && !authEnabled() && (currentWorkspace()
          ? <button role="menuitem" className="menu-item" onClick={leaveWorkspace}>Revenir à mon compte</button>
          : <button role="menuitem" className="menu-item" onClick={openNewWorkspace}>Essayer comme nouvel utilisateur</button>)}
        {signOut && <button role="menuitem" className="menu-item" onClick={signOut}>
          <svg width="20" height="20" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round"><path d="M17 16l4-4-4-4M21 12H9M13 20H6a2 2 0 01-2-2V6a2 2 0 012-2h7" /></svg>
          Se déconnecter
        </button>}
      </div>
    </div>
  )
}

// ─── Onboarding ─────────────────────────────────────────────────────────────

function CvGateModal({ offer, onComplete, onClose }) {
  const [mode, setMode] = useState('upload') // 'upload' | 'paste'
  const [text, setText] = useState('')
  const [profileName, setProfileName] = useState('')
  const [profileType, setProfileType] = useState('EMPLOYEE')
  const [parsing, setParsing] = useState(false)
  const [error, setError] = useState(null)

  const handleFile = async (e) => {
    const file = e.target?.files?.[0]
    if (!file) return
    setParsing(true); setError(null)
    const formData = new FormData()
    formData.append('file', file)
    try {
      const r = await apiFetch('/api/parse-cv', { method: 'POST', body: formData, headers: {} })
      const d = await r.json()
      if (d.ok && d.truth) {
        // Create named profile
        const name = profileName.trim() || d.truth.profile?.name || 'Mon profil'
        await apiFetch('/api/profiles', { method: 'POST', body: JSON.stringify({ profile_name: name, truth: d.truth }) })
        // Enrich preferences with CV skills
        try {
          const sr = await apiFetch('/api/profile/extract-skills', { method: 'POST', body: JSON.stringify(d.truth) })
          const sd = await sr.json()
          if (sd.skills?.length || sd.titles?.length) {
            const pr = await apiFetch('/api/profile/preferences').then(r => r.json())
            const updated = { ...pr, skills_core: [...new Set([...(pr.skills_core || []), ...(sd.skills || []).slice(0, 10)])], titles_target: [...new Set([...(pr.titles_target || []), ...(sd.titles || []).slice(0, 5)])] }
            await apiFetch('/api/profile/preferences', { method: 'PUT', body: JSON.stringify(updated) })
          }
        } catch {}
        onComplete(offer)
      } else { setError(d.error || 'Erreur lors de l\'analyse') }
    } catch (e) { setError(e.message) }
    finally { setParsing(false) }
    if (e.target) e.target.value = ''
  }

  const handlePaste = async () => {
    if (!text.trim()) return
    setParsing(true); setError(null)
    try {
      const r = await apiFetch('/api/parse-cv', { method: 'POST', body: JSON.stringify({ text: text.trim() }) })
      const d = await r.json()
      if (d.ok && d.truth) {
        const name = profileName.trim() || d.truth.profile?.name || 'Mon profil'
        await apiFetch('/api/profiles', { method: 'POST', body: JSON.stringify({ profile_name: name, truth: d.truth }) })
        try {
          const sr = await apiFetch('/api/profile/extract-skills', { method: 'POST', body: JSON.stringify(d.truth) })
          const sd = await sr.json()
          if (sd.skills?.length || sd.titles?.length) {
            const pr = await apiFetch('/api/profile/preferences').then(r => r.json())
            const updated = { ...pr, skills_core: [...new Set([...(pr.skills_core || []), ...(sd.skills || []).slice(0, 10)])], titles_target: [...new Set([...(pr.titles_target || []), ...(sd.titles || []).slice(0, 5)])] }
            await apiFetch('/api/profile/preferences', { method: 'PUT', body: JSON.stringify(updated) })
          }
        } catch {}
        onComplete(offer)
      } else { setError(d.error || 'Erreur lors de l\'analyse') }
    } catch (e) { setError(e.message) }
    finally { setParsing(false) }
  }

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.6)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 200, backdropFilter: 'blur(4px)' }}>
      <div style={{ background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-lg)', width: '100%', maxWidth: 500, padding: '32px 36px', animation: 'fadeUp 0.3s ease' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 20 }}>
          <div>
            <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--ink)' }}>Importe ton CV</div>
            <div style={{ fontSize: 12, color: 'var(--ink-muted)', marginTop: 4 }}>Pour générer une candidature, on a besoin de ton parcours.</div>
          </div>
          <button onClick={onClose} style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 18 }}>x</button>
        </div>

        {/* Profile name + type */}
        <div style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--ink-muted)', marginBottom: 6 }}>Nom du profil</div>
          <input value={profileName} onChange={e => setProfileName(e.target.value)}
            placeholder="ex: Consultant SAP, Dev Fullstack, Data Engineer..."
            style={{ width: '100%', padding: '9px 12px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 12, outline: 'none', marginBottom: 8 }} />
          <div style={{ display: 'flex', gap: 6 }}>
            {[{ v: 'EMPLOYEE', l: 'Employe' }, { v: 'STUDENT', l: 'Etudiant' }, { v: 'FREELANCER', l: 'Freelance' }].map(t => (
              <button key={t.v} onClick={() => setProfileType?.(t.v)} style={{
                padding: '4px 12px', borderRadius: 'var(--radius-lg)', fontSize: 11, fontWeight: 600, cursor: 'pointer',
                background: (profileType || 'EMPLOYEE') === t.v ? 'var(--surface-300)' : 'transparent',
                color: (profileType || 'EMPLOYEE') === t.v ? 'var(--ink)' : 'var(--ink-muted)',
                border: (profileType || 'EMPLOYEE') === t.v ? '1px solid var(--ink-muted)' : '1px solid var(--line)',
              }}>{t.l}</button>
            ))}
          </div>
        </div>

        {parsing ? (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 12, padding: '40px 0' }}>
            <div style={{ width: 28, height: 28, border: '3px solid var(--brand-text)', borderTopColor: 'var(--brand-text)', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
            <div style={{ fontSize: 13, color: 'var(--ink-muted)' }}>Analyse de ton CV…</div>
          </div>
        ) : (
          <>
            {/* Mode tabs */}
            <div style={{ display: 'flex', background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)', padding: 3, gap: 2, marginBottom: 16 }}>
              {[{ v: 'upload', l: 'Fichier PDF' }, { v: 'paste', l: 'Coller le texte' }].map(m => (
                <button key={m.v} onClick={() => setMode(m.v)} style={{
                  flex: 1, background: mode === m.v ? 'var(--surface-300)' : 'transparent',
                  color: mode === m.v ? 'var(--ink)' : 'var(--ink-muted)', border: 'none',
                  borderRadius: 'var(--radius-sm)', padding: '7px 12px', cursor: 'pointer', fontSize: 12, fontWeight: 600,
                }}>{m.l}</button>
              ))}
            </div>

            {mode === 'upload' ? (
              <label style={{
                display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10,
                padding: '36px 24px', border: '2px dashed var(--line)',
                borderRadius: 'var(--radius-md)', cursor: 'pointer', background: 'var(--surface-100)',
              }}>
                <svg width="24" height="24" fill="none" viewBox="0 0 24 24" stroke="var(--ink-muted)" strokeWidth={1.5}><path strokeLinecap="round" strokeLinejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" /></svg>
                <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--ink-muted)' }}>Glisse ton CV ici</div>
                <div style={{ fontSize: 11, color: 'var(--ink-muted)' }}>PDF ou fichier texte</div>
                <input type="file" accept=".pdf,.doc,.docx,.txt" onChange={handleFile} style={{ display: 'none' }} />
              </label>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <textarea value={text} onChange={e => setText(e.target.value)}
                  placeholder={"Colle ton CV ici...\n\nPrenom Nom\nPoste actuel\n\nExperience :\n- Entreprise (dates) : description...\n\nFormation :\n- Diplome, Ecole..."}
                  style={{ width: '100%', minHeight: 180, padding: '12px 14px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 12, lineHeight: 1.6, resize: 'vertical', outline: 'none', fontFamily: 'inherit' }} />
                <button onClick={handlePaste} disabled={!text.trim()} style={{
                  alignSelf: 'flex-end', padding: '8px 20px',
                  background: text.trim() ? 'var(--brand)' : 'var(--surface-300)',
                  color: text.trim() ? 'var(--on-brand)' : 'var(--ink-muted)',
                  border: 'none', borderRadius: 'var(--radius-sm)', fontSize: 13, fontWeight: 600,
                  cursor: text.trim() ? 'pointer' : 'not-allowed',
                }}>Analyser et generer</button>
              </div>
            )}
          </>
        )}

        {error && (
          <div style={{ marginTop: 12, padding: '8px 12px', borderRadius: 'var(--radius-sm)', background: 'var(--danger-soft)', color: 'var(--danger)', fontSize: 11, border: '1px solid var(--danger)' }}>{error}</div>
        )}

        <div style={{ marginTop: 16, padding: '10px 14px', background: 'var(--surface-100)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--line)', fontSize: 11, color: 'var(--ink-muted)', lineHeight: 1.5 }}>
          Ton CV est analysé par l'IA pour extraire tes expériences et compétences. Ces informations servent à adapter chaque candidature. Tu pourras modifier tes templates dans l'onglet Templates.
        </div>
      </div>
    </div>
  )
}

// ─── Generation Walkthrough Modal ─────────────────────────────────────────────

const GEN_STEPS = [
  { id: 'analyze',        label: 'Analyse de l\'offre',          icon: '1' },
  { id: 'generate',       label: 'Redaction IA (CV + Lettre)',   icon: '2' },
  { id: 'save',           label: 'Sauvegarde du profil',         icon: '3' },
  { id: 'compile_cv',     label: 'Compilation du CV en PDF',     icon: '4' },
  { id: 'compile_letter', label: 'Compilation de la lettre',     icon: '5' },
  { id: 'track',          label: 'Enregistrement',               icon: '6' },
]

function GenerationModal({ genModal, onCancel, onMinimize }) {
  if (!genModal) return null
  const { offer, steps, abortController } = genModal
  const stepMap = {}
  steps.forEach(s => { stepMap[s.step] = s })
  const doneEvent = stepMap['done']
  const isSuccess = doneEvent?.status === 'success'
  const isError = doneEvent?.status === 'error'
  const isRunning = !doneEvent

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.6)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 200, backdropFilter: 'blur(4px)' }}>
      <div style={{ background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-lg)', width: '100%', maxWidth: 480, padding: '32px 36px', animation: 'fadeUp 0.3s ease' }}>

        {/* Header */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
          <div style={{ width: 40, height: 40, borderRadius: '50%', background: isSuccess ? 'var(--score-a-soft)' : isError ? 'var(--danger-soft)' : 'var(--brand-soft)', border: `1px solid ${isSuccess ? 'var(--score-a)' : isError ? 'var(--danger)' : 'var(--brand-text)'}`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            {isSuccess
              ? <svg width="20" height="20" fill="none" viewBox="0 0 24 24" stroke="var(--score-a)" strokeWidth={2.5}><path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" /></svg>
              : isError
              ? <svg width="20" height="20" fill="none" viewBox="0 0 24 24" stroke="var(--danger)" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" /></svg>
              : <div style={{ width: 18, height: 18, border: '2px solid var(--brand-text)', borderTopColor: 'var(--brand-text)', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />}
          </div>
          <div>
            <div style={{ fontSize: 16, fontWeight: 700, color: 'var(--ink)' }}>
              {isSuccess ? "CV prêt. Vérifie-le avant d'envoyer." : isError ? 'La génération a échoué' : 'On adapte ton CV à cette offre…'}
            </div>
            <div style={{ fontSize: 12, color: 'var(--ink-muted)', marginTop: 2 }}>{offer.company} — {offer.title?.slice(0, 40)}</div>
          </div>
        </div>

        {/* Steps */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4, marginBottom: 24 }}>
          {GEN_STEPS.map((step, i) => {
            const event = stepMap[step.id]
            const status = event?.status || 'pending'
            const isActive = status === 'running'
            const isDone = status === 'done'
            const color = isDone ? 'var(--score-a)' : isActive ? 'var(--ink)' : 'var(--ink-muted)'

            return (
              <div key={step.id} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '10px 14px', borderRadius: 'var(--radius-sm)', background: isActive ? 'var(--surface-300)' : 'transparent', transition: 'all 0.3s', border: isActive ? '1px solid var(--line)' : '1px solid transparent' }}>
                {/* Status icon */}
                <div style={{ width: 24, height: 24, borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, fontSize: 11, fontWeight: 700, background: isDone ? 'var(--score-a-soft)' : isActive ? 'var(--surface-300)' : 'var(--surface-100)', color, border: `1px solid ${isDone ? 'var(--score-a)' : isActive ? 'var(--line)' : 'var(--line)'}`, transition: 'all 0.3s' }}>
                  {isDone
                    ? <svg width="12" height="12" fill="none" viewBox="0 0 24 24" stroke="var(--score-a)" strokeWidth={3}><path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" /></svg>
                    : isActive
                    ? <div style={{ width: 10, height: 10, border: '2px solid var(--ink-muted)', borderTopColor: 'var(--ink)', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
                    : step.icon}
                </div>
                {/* Label */}
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, fontWeight: isActive ? 600 : 400, color, transition: 'all 0.3s' }}>{step.label}</div>
                  {event?.detail && (isDone || isActive) && (
                    <div style={{ fontSize: 11, color: 'var(--ink-muted)', marginTop: 2 }}>{event.detail}</div>
                  )}
                </div>
                {/* Keywords badge for generate step */}
                {step.id === 'generate' && event?.data?.keywords && (
                  <div style={{ display: 'flex', gap: 3, flexWrap: 'wrap' }}>
                    {event.data.keywords.map(k => (
                      <span key={k} style={{ fontSize: 9, padding: '1px 6px', borderRadius: 'var(--radius-sm)', background: 'var(--surface-100)', color: 'var(--ink-muted)', border: '1px solid var(--line)' }}>{k}</span>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </div>

        {isError && <p role="alert" style={{ color: 'var(--danger)', overflowWrap: 'anywhere' }}>{doneEvent.detail}</p>}
        {/* Footer */}
        <div style={{ display: 'flex', justifyContent: 'center', gap: 10 }}>
          {isError && <button onClick={onCancel} style={{ minHeight: 44 }}>Fermer</button>}
          {isRunning && (
            <>
              <button onClick={() => onMinimize?.()} style={{
                padding: '8px 24px', background: 'var(--surface-300)', border: 'none',
                color: 'var(--ink)', borderRadius: 'var(--radius-sm)', fontSize: 13,
                fontWeight: 600, cursor: 'pointer',
              }}>Continuer en arriere-plan</button>
              <button onClick={() => { abortController?.abort(); onCancel() }} style={{
                padding: '8px 24px', background: 'transparent', border: '1px solid var(--line)',
                color: 'var(--ink-muted)', borderRadius: 'var(--radius-sm)', fontSize: 13,
                fontWeight: 600, cursor: 'pointer',
              }}>Annuler</button>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

// ─── Select ──────────────────────────────────────────────────────────────────

function Select({ value, onChange, options, label }) {
  return (
    <select className="select" aria-label={label} value={value} onChange={e => onChange(e.target.value)}>
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  )
}

// ─── Main App ─────────────────────────────────────────────────────────────────

function LocalOfferForm({ onGenerate, busy }) {
  const [draft, setDraft] = useState({ title: '', company: '', location: 'Paris / télétravail', description: '', url: '', document_language: '' })
  const update = (key) => (event) => setDraft(value => ({ ...value, [key]: event.target.value }))
  return (
    <details className="disclosure">
      <summary>Coller une offre</summary>
      <div className="disclosure-body">
        <p style={{ margin: '0 0 12px' }}>Colle une offre pour préparer ton CV, ta lettre et ton message de candidature.</p>
        <form onSubmit={event => { event.preventDefault(); onGenerate({ ...draft, contract: 'Freelance', source: 'manual', url: draft.url.trim(), _clientKey: `manual:${Date.now()}`, _companyOverride: true }) }}>
          <div className="form-grid">
            {[['title', 'Intitulé de la mission'], ['company', 'Entreprise ou intermédiaire'], ['location', 'Localisation']].map(([key, label]) => (
              <label key={key} className="form-label">{label}<input className="field" required value={draft[key]} onChange={update(key)} /></label>
            ))}
          </div>
          <label className="form-label" style={{ marginTop: 12 }}>Lien de l'offre (facultatif)
            <input className="field" type="url" value={draft.url} onChange={update('url')} placeholder="https://…" />
          </label>
          <label className="form-label" style={{ marginTop: 12 }}>Description de la mission
            <textarea className="field" required rows={6} maxLength={20000} value={draft.description} onChange={update('description')} />
          </label>
          <DocumentLanguageField value={draft.document_language} onChange={document_language => setDraft(value => ({ ...value, document_language }))} />
          <button className="btn" type="submit" disabled={busy || !draft.title.trim() || !draft.company.trim() || !draft.description.trim()} style={{ marginTop: 12 }}>
            {busy ? 'Génération en cours…' : 'Générer le CV et la lettre'}
          </button>
        </form>
      </div>
    </details>
  )
}

export default function App() {
  const { user, signOut, google } = useAuth()
  const [profile, setProfile]                   = useState(null) // { has_truth }
  const [profileLoading, setProfileLoading]     = useState(true)
  const [offersLoading, setOffersLoading] = useState(true)
  const [offersError, setOffersError] = useState(false)
  const [data, setData]                         = useState(null)
  // Each page has its own address (#offres…), so the browser's back button and bookmarks work.
  const [tab, setTab]                           = useState(() => HASH_TABS[window.location.hash] || 'home')
  useEffect(() => {
    const hash = Object.keys(HASH_TABS).find(key => HASH_TABS[key] === tab) || ''
    if (window.location.hash !== hash) window.history.pushState(null, '', hash || window.location.pathname)
  }, [tab])
  useEffect(() => {
    const onPop = () => setTab(HASH_TABS[window.location.hash] || 'home')
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])
  const [search, setSearch]                     = useState('')
  const [tier, setTier]                         = useState('all')
  const [source, setSource]                     = useState('all')
  const [metierFilter, setMetierFilter]         = useState('all')
  const [sort, setSort]                         = useState('opportunity')
  const [remoteFilter, setRemoteFilter] = useState('all')
  const [statsFilter, setStatsFilter]           = useState(null)
  const [view, setView]                         = useState('cards')
  const [applicationOffer, setApplicationOffer] = useState(null)
  const [generations, setGenerations]           = useState({})
  const [generatedOffers, setGeneratedOffers] = useState(new Set())
  const [applications, setApplications]         = useState([])
  const [scanning, setScanning]                 = useState(false)
  const scanController = useRef(null)
  useEffect(() => () => scanController.current?.abort(), [])
  const [toast, setToast]                       = useState(null)
  const [genLog, setGenLog]                     = useState([])
  const [preview, setPreview]                   = useState(null)
  const likeKey = `liked_offers_${user?.id || 'anon'}`
  const [liked, setLiked]                       = useState(() => { try { return new Set(JSON.parse(localStorage.getItem(likeKey) || '[]')) } catch { return new Set() } })
  const isMobile                                = useIsMobile()
  const [filtersOpen, setFiltersOpen]           = useState(false)
  const [sidebarProfiles, setSidebarProfiles]   = useState([])
  const [activeProfileId, setActiveProfileId]   = useState(null)
  const [profileDropOpen, setProfileDropOpen]   = useState(false)
  const [shouldAutoScan, setShouldAutoScan]     = useState(false)

  useEffect(() => {
    if (!profileDropOpen) return
    const close = () => setProfileDropOpen(false)
    const escape = event => { if (event.key === 'Escape') close() }
    const timer = setTimeout(() => document.addEventListener('click', close), 0)
    document.addEventListener('keydown', escape)
    return () => { clearTimeout(timer); document.removeEventListener('click', close); document.removeEventListener('keydown', escape) }
  }, [profileDropOpen])

  // Check if user has completed onboarding
  useEffect(() => {
    apiFetch('/api/profile').then(r => r.json()).then(d => {
      setProfile(d)
      setProfileLoading(false)
    }).catch(() => setProfileLoading(false))
  }, [])

  const loadSidebarProfiles = useCallback(() => {
    apiFetch('/api/profiles').then(r => r.json()).then(d => {
      setSidebarProfiles(d.profiles || [])
      setActiveProfileId(d.active || null)
    }).catch(() => {})
  }, [])

  const loadOffers = useCallback(async (autoScan = false) => {
    setOffersLoading(true); setOffersError(false)
    try {
      const next = await requestJson(apiFetch, '/api/offers')
      if (!Array.isArray(next.offers)) throw new Error('Réponse invalide')
      setData(next)
      if (autoScan && next.pending_scan) setShouldAutoScan(true)
    } catch { setOffersError(true) }
    finally { setOffersLoading(false) }
  }, [])
  const loadApplications = useCallback(() => {
    apiFetch('/api/applications').then(r => r.json()).then(d => {
      const apps = d.applications || []
      setApplications(apps)
      setGeneratedOffers(new Set(apps.filter(a => a.cv_url && a.letter_url && a.apply_link).map(a => a.apply_link)))
      const gen = {}
      apps.forEach(a => { if (a.cv_url && a.letter_url && a.apply_link) gen[a.apply_link] = { cv_url: a.cv_url, letter_url: a.letter_url, application_id: a.id, inspo: a.inspo || {} } })
      setGenerations(g => ({ ...gen, ...g }))
    }).catch(() => {})
  }, [])

  const showToast = useCallback((msg, type = 'ok', duration = 6000) => { setToast({ msg, type }); setTimeout(() => setToast(null), duration) }, [])
  const toggleLike = (url) => { setLiked(prev => { const next = new Set(prev); if (next.has(url)) next.delete(url); else next.add(url); localStorage.setItem(likeKey, JSON.stringify([...next])); return next }) }
  const addLog = (msg, type = 'info') => { const time = new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' }); setGenLog(l => [...l.slice(-50), { time, msg, type }]) }

  const handleScan = useCallback(async (resume = false) => {
    if (scanController.current) return
    const controller = new AbortController()
    scanController.current = controller
    setScanning(true); setToast(null)
    try {
      const result = await runOfferScan(apiFetch, { signal: controller.signal, resume: resume === true })
      if (result) showToast(result.message, result.new > 0 ? 'ok' : 'warn')
    } catch (error) {
      if (!controller.signal.aborted) showToast(error.message || 'Serveur non disponible', 'err', 12000)
    } finally {
      scanController.current = null
      if (!controller.signal.aborted) {
        setScanning(false)
        loadOffers(); loadApplications()
      }
    }
  }, [loadOffers, loadApplications, showToast])

  useEffect(() => { if (shouldAutoScan && !scanning) { setShouldAutoScan(false); handleScan() } }, [shouldAutoScan, scanning, handleScan])

  useEffect(() => {
    loadOffers(true); loadApplications(); loadSidebarProfiles()
    const controller = new AbortController()
    requestJson(apiFetch, '/api/scan/status', { signal: controller.signal })
      .then(status => {
        if (controller.signal.aborted || !status) return
        if (status.running) handleScan(true)
        else if (status.error) showToast(status.error, 'err', 12000)
      }).catch(() => {})
    return () => controller.abort()
  }, [handleScan, showToast, loadOffers, loadApplications, loadSidebarProfiles])

  // Generation state for the walkthrough modal
  const [genModal, setGenModal] = useState(null) // { offer, steps: [{step, status, detail, data}], abortController }
  const [page, setPage] = useState(0)
  const PAGE_SIZE = 24
  const [cvGate, setCvGate] = useState(null) // { offer } — show CV upload modal before generation
  const [companyGate, setCompanyGate] = useState(null) // { offer } — ask company name for anonymous offers
  const [hasRealCv, setHasRealCv] = useState(profile?.has_real_cv || false)

  // Check if user has a real CV (truth.json with experiences)
  const checkCv = async () => {
    try {
      const r = await apiFetch('/api/profile')
      const d = await r.json()
      // Admin always has CV; for others, check if truth has real experiences
      if (d.is_admin) { setHasRealCv(true); return true }
      const r2 = await apiFetch('/api/profile/truth')
      if (r2.ok) {
        const truth = await r2.json()
        const hasExp = truth?.experiences?.length > 0
        setHasRealCv(hasExp)
        return hasExp
      }
    } catch {}
    return false
  }

  const handleGenerate = async (offer, { previewUpdate = false } = {}) => {
    // Check if company name is anonymous — ask user first
    const co = offer.company || ''
    if (!previewUpdate && !offer._prompt && (co.length < 3 || _GENERIC_COMPANIES.test(co)) && !offer._companyOverride) {
      setCompanyGate({ offer })
      return
    }

    // Check if user has uploaded a real CV
    if (!hasRealCv && !profile?.is_admin) {
      const hasCv = await checkCv()
      if (!hasCv) {
        setCvGate({ offer })
        return
      }
    }

    const key = offer._clientKey || offer.url
    const priorGenerated = previewUpdate ? generations[key] : null
    const clearGeneration = () => setGenerations(g => {
      const next = { ...g }
      if (previewUpdate && priorGenerated && priorGenerated !== 'loading') next[key] = priorGenerated
      else delete next[key]
      return next
    })
    const controller = new AbortController()
    setGenerations(g => ({ ...g, [key]: 'loading' }))
    if (!previewUpdate) setGenModal({ offer, steps: [], abortController: controller })
    addLog(`Demarrage : ${offer.company} — ${offer.title}`, 'info')

    try {
      const res = await apiFetch('/api/generate', {
        method: 'POST', body: JSON.stringify(offer), signal: controller.signal,
      })

      if (!res.ok) {
        const failure = await res.json().catch(() => ({}))
        throw new Error(failure.error || `Erreur API (${res.status})`)
      }
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let finalData = null
      let finalError = null

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        const lines = buffer.split('\n')
        buffer = lines.pop() // keep incomplete line

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          try {
            const event = JSON.parse(line.slice(6))
            if (!previewUpdate) setGenModal(m => m ? { ...m, steps: [...m.steps.filter(s => s.step !== event.step), event] } : null)

            if (event.step === 'done') {
              if (event.status === 'success' && event.data) {
                finalData = event.data
                setGenerations(g => ({ ...g, [key]: { cv_url: event.data.cv_url, letter_url: event.data.letter_url, application_id: event.data.application_id, inspo: event.data.inspo || {} } }))
                setGeneratedOffers(s => new Set([...s, offer.url]))
                addLog(`OK ${event.data.analysis?.title_suggestion || ''}`, 'ok')
                loadApplications()
              } else {
                clearGeneration()
                addLog(`Erreur: ${event.detail}`, 'err')
                finalError = event.detail || 'Génération échouée'
              }
            }
          } catch {}
        }
      }

      // After stream ends, if we got final data show preview
      if (finalData) {
        if (previewUpdate) {
          setPreview(p => p ? { ...p, result: { success: true, ...finalData } } : null)
        } else {
          setTimeout(() => {
            setGenModal(null)
            setPreview({ offer, result: { success: true, ...finalData } })
          }, 1500) // brief pause to show "done" state
        }
        return finalData
      } else {
        clearGeneration()
        if (previewUpdate) throw new Error(finalError || 'La connexion s’est terminée avant la génération des PDFs.')
        setGenModal(m => m ? { ...m, steps: [...m.steps.filter(s => s.step !== 'done'), { step: 'done', status: 'error', detail: finalError || 'La connexion s’est terminée avant la génération des PDFs.' }] } : null)
      }

    } catch (err) {
      if (err.name === 'AbortError') {
        addLog('Generation annulee', 'info')
        showToast('Generation annulee', 'warn')
      } else {
        addLog(`Erreur: ${err.message}`, 'err')
        showToast(`Erreur : ${err.message}`, 'err')
      }
      clearGeneration()
      if (!previewUpdate) setGenModal(null)
      if (previewUpdate) throw err
    }
  }

  const [batchProgress, setBatchProgress] = useState(null) // { running, total, done, current, results }

  const handleBatchGenerate = async () => {
    if (batchProgress?.running) return
    const likedOffers = allOffers.filter(o => liked.has(o.url) && !generations[o.url])
    if (!likedOffers.length) { showToast('Tous les likes sont deja generes', 'warn'); return }

    showToast(`Lancement de ${likedOffers.length} generations en arriere-plan...`, 'warn', 5000)
    try {
      const r = await apiFetch('/api/batch-generate', { method: 'POST', body: JSON.stringify({ offers: likedOffers }) })
      const d = await r.json()
      if (d.status === 'started' || d.status === 'already_running') {
        // Start polling
        setBatchProgress({ running: true, total: d.total || likedOffers.length, done: 0, current: null, results: [] })
        const poll = setInterval(async () => {
          try {
            const s = await apiFetch('/api/batch-generate/status').then(r => r.json())
            setBatchProgress(s)
            if (!s.running) {
              clearInterval(poll)
              const ok = (s.results || []).filter(r => r.success).length
              showToast(`${ok}/${s.total} candidatures générées`, ok > 0 ? 'ok' : 'err')
              loadApplications()
              loadOffers()
            }
          } catch { clearInterval(poll); setBatchProgress(null) }
        }, 3000)
      }
    } catch (e) { showToast(`Erreur: ${e.message}`, 'err') }
  }

  const handleRecompile = async (modifiedInspo, outputDir) => {
    try {
      const res = await apiFetch('/api/recompile', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ inspo: modifiedInspo, output_dir: outputDir }), signal: AbortSignal.timeout(120000) })
      const result = await res.json()
      if (result.success) {
        setPreview(p => p ? { ...p, result: { ...p.result, cv_url: result.cv_url, letter_url: result.letter_url } } : null)
        showToast('Recompilation réussie', 'ok')
        if (preview) setGenerations(g => ({ ...g, [preview.offer.url]: { cv_url: result.cv_url, letter_url: result.letter_url } }))
      } else { showToast(`Erreur : ${result.error}`, 'err') }
    } catch (err) { showToast(`Erreur : ${err.message}`, 'err') }
  }

  const handleStatusUpdate = async (appId, status) => {
    try {
      const application = await saveApplication(`/api/applications/${appId}/status`, 'PATCH', { status })
      mergeApplication(application)
    } catch (err) { showToast(`Enregistrement impossible : ${err.message}. Réessaie.`, 'err') }
  }

  const saveApplication = async (url, method, body) => {
    const response = await apiFetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    const result = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(result.error || 'Le serveur ne répond pas')
    return result.application
  }

  const mergeApplication = application => setApplications(apps => apps.map(app => app.id === application.id ? { ...app, ...application } : app))

  const handleSentDate = async (appId, sentAt) => {
    mergeApplication(await saveApplication(`/api/applications/${appId}/sent`, 'PATCH', { sent_at: sentAt }))
    showToast('Date enregistrée', 'ok')
  }

  const handleConfirmSent = async (offer, sentAt) => {
    const application = await saveApplication('/api/applications/sent', 'POST', { offer: { title: offer.title, company: offer.company, url: offer.url, location: offer.location }, sent_at: sentAt })
    // Shown at once: the card must close even if the reload below fails.
    if (application) setApplications(apps => [...apps.filter(app => app.id !== application.id), application])
    loadApplications()
    showToast('Candidature enregistrée. Relance programmée.', 'ok')
  }

  const handleNotesUpdate = async (appId, notes) => {
    try { await apiFetch(`/api/applications/${appId}/notes`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ notes }) }); setApplications(apps => apps.map(a => a.id === appId ? { ...a, notes } : a)) }
    catch (err) { showToast(`Erreur : ${err.message}`, 'err') }
  }

  const allOffers = useMemo(() => {
    if (!data?.offers) return []
    const sent = applications.filter(app => (app.status || 'to_apply') !== 'to_apply')
    return data.offers.map(offer => {
      const app = sent.find(item => sameOffer(item, offer))
      return app ? { ...offer, _applied: app.status } : offer
    })
  }, [data, applications])

  const filtered = useMemo(() => {
    let offers = allOffers
    if (search.trim()) {
      const q = search.trim().toLowerCase()
      const idMatch = q.match(/^#?(\d+)$/)
      if (idMatch) { offers = offers.filter(o => o.id === Number(idMatch[1])) }
      else { offers = offers.filter(o => o.title?.toLowerCase().includes(q) || o.company?.toLowerCase().includes(q) || o.description?.toLowerCase().includes(q) || o.matched_skills?.some(s => s.toLowerCase().includes(q))) }
    }
    if (VERDICTS[statsFilter]) offers = offers.filter(o => verdictOf(o) === statsFilter && !o._applied)
    if (statsFilter === 'today')     offers = offers.filter(o => o.days_ago === 0)
    if (statsFilter === 'generated') offers = offers.filter(o => generatedOffers.has(o.url))
    if (statsFilter === 'liked')     offers = offers.filter(o => liked.has(o.url))
    if (tier !== 'all') {
      if (['T1', 'T2', 'T3'].includes(tier)) {
        offers = offers.filter(o => o.location_tier === tier)
      } else {
        // Filter by city name
        offers = offers.filter(o => (o.location || '').toLowerCase().includes(tier))
      }
    }
    if (remoteFilter !== 'all') offers = offers.filter(o => remoteFilter === 'unknown' ? !o.remote : o.remote === remoteFilter)
    if (source !== 'all')       offers = offers.filter(o => o.source === source)
    if (metierFilter !== 'all') {
      offers = offers.filter(o => detectMetier(o).label === metierFilter)
    }

    return [...offers].sort((a, b) => {
      if (sort === 'opportunity') return byFocus(a, b) || ((b.score || 0) - (a.score || 0))
      if (sort === 'fresh') return (a.days_ago ?? 99) - (b.days_ago ?? 99) || (b.score || 0) - (a.score || 0)
      if (sort === '_legacy_fresh') {
        const sa = a.score ?? 0, sb = b.score ?? 0
        if (sa !== sb) return sb - sa
        const ea = a.experience_min ?? 0, eb = b.experience_min ?? 0
        if (ea !== eb) return ea - eb
        return (a.days_ago ?? 99) - (b.days_ago ?? 99)
      }
      if (sort === 'score') {
        const sa = a.score ?? 0, sb = b.score ?? 0
        if (sa !== sb) return sb - sa
        const ea = a.experience_min ?? 0, eb = b.experience_min ?? 0
        if (ea !== eb) return ea - eb
        return (a.days_ago ?? 99) - (b.days_ago ?? 99)
      }
      return (a.title || '').localeCompare(b.title || '')
    })
  }, [allOffers, search, tier, source, sort, remoteFilter, metierFilter, statsFilter, generatedOffers, liked])

  // Reset page when filters change
  useEffect(() => { setPage(0) }, [search, tier, source, sort, remoteFilter, metierFilter, statsFilter])

  const totalPages = Math.ceil(filtered.length / PAGE_SIZE)
  const paginatedOffers = filtered.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)

  const stats = useMemo(() => ({
    total:     allOffers.length,
    ...Object.fromEntries(Object.keys(VERDICTS).map(key => [key, allOffers.filter(o => verdictOf(o) === key && !o._applied).length])),
    today:     allOffers.filter(o => o.days_ago === 0).length,
    generated: generatedOffers.size,
  }), [allOffers, generatedOffers])

  const metierCounts = useMemo(() => {
    const counts = {}
    allOffers.forEach(o => { const m = detectMetier(o).label; counts[m] = (counts[m] || 0) + 1 })
    return counts
  }, [allOffers])

  const scanDate = data?.scan_date || null
  const scanDateFmt = scanDate ? new Date(scanDate).toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : null

  // Loading state
  if (profileLoading) return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 12 }} role="status">
      Chargement de Missora…
      <div style={{ width: 24, height: 24, border: '2px solid var(--brand-text)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
    </div>
  )

  // Onboarding: show if user hasn't completed setup (non-admin without truth+prefs)
  if (profile && !profile.onboarding_complete) {
    return <Onboarding apiFetch={apiFetch} onLeave={google ? signOut : currentWorkspace() ? leaveWorkspace : null} onComplete={() => {
      apiFetch('/api/profile').then(r => r.json()).then(d => {
        setProfile(d); loadOffers(); loadApplications(); loadSidebarProfiles()
        setTab('offers')
        handleScan()
      })
    }} />
  }

  const navIcon = path => <svg width="20" height="20" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round">{path}</svg>
  const NAV_ITEMS = [
    { id: 'home', label: 'Accueil', count: 0, icon: navIcon(<path d="M3 11l9-8 9 8M5 9.5V20a1 1 0 001 1h4v-6h4v6h4a1 1 0 001-1V9.5" />) },
    { id: 'offers', label: 'Offres', count: stats.total, icon: navIcon(<><rect x="3" y="7" width="18" height="13" rx="2" /><path d="M8 7V5a2 2 0 012-2h4a2 2 0 012 2v2M3 13h18" /></>) },
    { id: 'kanban', label: 'Candidatures', count: applications.length, icon: navIcon(<><rect x="5" y="4" width="14" height="17" rx="2" /><path d="M9 4a2 2 0 012-2h2a2 2 0 012 2v1H9zM9 13l2 2 4-4" /></>) },
    { id: 'templates', label: 'Templates', count: 0, icon: navIcon(<path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8zM14 3v5h5M9 13h6M9 17h6" />) },
    { id: 'profile', label: 'Profil', count: 0, icon: navIcon(<><circle cx="12" cy="8" r="4" /><path d="M5 21a7 7 0 0114 0" /></>) },
  ]
  const TOP_ITEMS = NAV_ITEMS.filter(item => item.id !== 'profile')
  const activeProfileName = sidebarProfiles.find(item => item.id === activeProfileId)?.name
  const quotaUsed = applications.filter(a => { const d = new Date(a.created_at || 0); const now = new Date(); return d.getMonth() === now.getMonth() && d.getFullYear() === now.getFullYear() }).length
  const quotaMax = 15

  const offerProps = {
    onGenerate: handleGenerate,
    onPrepare: setApplicationOffer,
    onToggleLike: toggleLike,
    onOpenPreview: (o, gen) => setPreview({ offer: o, result: { success: true, cv_url: gen.cv_url, letter_url: gen.letter_url, application_id: gen.application_id, inspo: gen.inspo || {} } }),
  }
  const renderOffer = (offer, i) => <OfferCard key={`${offer.url}-${i}`} offer={offer} generated={generations[offer.url]} isLiked={liked.has(offer.url)} {...offerProps} />
  const goTo = nextTab => { setTab(nextTab); setStatsFilter(null); setProfileDropOpen(false); window.scrollTo(0, 0) }
  const showOffers = filter => { setTab('offers'); setStatsFilter(filter); window.scrollTo(0, 0) }
  const activateProfile = async item => {
    if (item.id !== activeProfileId) {
      await apiFetch(`/api/profiles/${item.id}/activate`, { method: 'POST' })
      setActiveProfileId(item.id)
      loadOffers(); loadApplications(); loadSidebarProfiles()
      handleScan()
    }
    setProfileDropOpen(false)
  }
  const QUICK_FILTERS = [
    { f: null, label: 'Toutes', count: stats.total },
    { f: 'go', label: 'Postule', count: stats.go },
    { f: 'prep', label: 'Prépare un point', count: stats.prep },
    { f: 'try', label: 'Tente ta chance', count: stats.try },
    { f: 'maybe', label: 'Hors React/Java', count: stats.maybe },
    { f: 'skip', label: 'Ne postule pas', count: stats.skip },
    { f: 'today', label: "Aujourd'hui", count: stats.today },
    { f: 'liked', label: 'Enregistrées', count: liked.size },
    { f: 'generated', label: 'CV prêts', count: stats.generated },
  ]
  const activeFilters = [sort !== 'opportunity', tier !== 'all', remoteFilter !== 'all', source !== 'all', metierFilter !== 'all'].filter(Boolean).length
  const scanButton = (
    <button className="btn btn-small" onClick={handleScan} disabled={scanning}>
      {scanning
        ? <><span className="spinner" />Scan en cours</>
        : <><svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round"><path d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>Scanner</>}
    </button>
  )

  return (
    <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100dvh', background: 'var(--surface-100)' }}>
      <header className="topbar">
        <div className="topbar-inner">
          <button onClick={() => goTo('home')} aria-label="Missora, accueil" style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', flexShrink: 0 }}><Logo /></button>
          <nav className="topnav" aria-label="Navigation principale">
            {TOP_ITEMS.map(item => (
              <button key={item.id} aria-current={tab === item.id ? 'page' : undefined} onClick={() => goTo(item.id)}>
                {item.label}{item.count > 0 && <span className="nav-count">{item.count}</span>}
              </button>
            ))}
          </nav>
          <div className="topbar-actions">
            {scanButton}
            <button className="avatar" aria-label="Menu du compte" aria-haspopup="menu" aria-expanded={profileDropOpen} onClick={() => setProfileDropOpen(open => !open)}>
              {user?.user_metadata?.avatar_url ? <img src={user.user_metadata.avatar_url} alt="" /> : (user?.user_metadata?.full_name?.[0] || activeProfileName?.[0] || user?.email?.[0] || '?').toUpperCase()}
            </button>
            {profileDropOpen && <AccountMenu user={user} items={NAV_ITEMS} profiles={sidebarProfiles} activeProfileId={activeProfileId} generationLabel={localMode ? 'Modèle local' : 'Générations ce mois-ci'} generationValue={localMode ? profile?.llm_model || 'Local' : `${quotaUsed}/${quotaMax}`} onNavigate={goTo} onActivateProfile={activateProfile} signOut={google || !localMode ? signOut : null} />}
          </div>
        </div>
      </header>

      <main className="page">
        {(tab === 'home' || tab === 'offers') && <>
          {offersLoading && <div className="load-state" role="status"><span className="spinner" /> Chargement de tes offres…</div>}
          {offersError && <div className="load-state" role="alert">
            <p>Impossible de charger les offres. Vérifie ta connexion puis réessaie.</p>
            {data && <p>Les derniers résultats restent affichés avec leur date de scan.</p>}
            <button className="btn" onClick={() => loadOffers()}>Réessayer</button>
          </div>}
        </>}

        {tab === 'home' ? (
          <HomePage onFollowedUp={handleStatusUpdate} onConfirmSent={handleConfirmSent} hasCv={profile?.has_real_cv} offers={allOffers} counts={stats} applications={applications} sourceStatus={data?.source_status} profiles={sidebarProfiles} activeProfileId={activeProfileId} scanLabel={scanDateFmt} onShowOffers={showOffers} onShowKanban={() => goTo('kanban')} onShowProfile={() => goTo('profile')} renderOffer={renderOffer} />
        ) : tab === 'profile' ? (
          <ProfilePage onRescan={handleScan} onCreateProfile={() => setCvGate({ offer: null })} onProfileChange={loadSidebarProfiles} />
        ) : tab === 'templates' ? (
          <TemplateEditor />
        ) : tab === 'kanban' ? (
          <KanbanBoard applications={applications} onStatusChange={handleStatusUpdate} onNotesChange={handleNotesUpdate} onSentDate={handleSentDate} />
        ) : (
          <>
            <div className="page-head">
              <h1 className="page-title">Tes offres du jour</h1>
              <p className="page-summary">
                <span className="figure">{stats.go + stats.prep}</span> à postuler, dont <span className="figure">{stats.prep}</span> avec un point à préparer. <span className="figure">{stats.try}</span> à tenter (4 ans demandés), <span className="figure">{stats.maybe}</span> hors React/Java, <span className="figure">{stats.skip}</span> à ne pas envoyer.
                {data?.qualification_counts?.exclude > 0 && <> <span className="figure">{data.qualification_counts.exclude}</span> écartées.</>}
                {scanDateFmt && <span className="page-summary-scan"> Dernier scan : {scanDateFmt}.</span>}
              </p>
            </div>

            {(!isMobile || filtersOpen) && <>
              <details className="priority-help">
                <summary>Comment lire le verdict</summary>
                <p><strong>Postule :</strong> mission React ou Java, rien de bloquant. Si le TJM manque, demande-le dans ton message. <strong>Postule, prépare un point :</strong> envoie-la, mais prépare ta réponse sur le point affiché (une techno citée, le niveau). <strong>Hors React/Java :</strong> compatible avec ton profil, mais pas ta cible. <strong>Ne postule pas :</strong> TJM trop bas, trop d'expérience demandée, ou une techno que tu n'as pas au cœur du poste.</p>
                <p>Ordre : les offres à postuler d'abord, React avant Java, freelance avant CDI, au plus 2 ans d'expérience demandés, puis le TJM et la fraîcheur.</p>
              </details>
            </>}
            <div className="quick-filters" role="group" aria-label="Filtrer par verdict">
              {QUICK_FILTERS.map(item => (
                <button key={item.label} className="pill" aria-pressed={statsFilter === item.f} onClick={() => setStatsFilter(item.f)}>
                  {item.label}<span className="figure">{item.count}</span>
                </button>
              ))}
            </div>

            <div className="toolbar">
              <div className="search">
                <svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round"><path d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>
                <input type="text" aria-label="Rechercher une offre" placeholder="Titre, entreprise, compétence ou #ID" value={search} onChange={e => setSearch(e.target.value)} />
              </div>
              {isMobile && <button className="btn" aria-expanded={filtersOpen} onClick={() => setFiltersOpen(value => !value)}>Filtres{activeFilters > 0 ? ` (${activeFilters})` : ''}</button>}
              {(!isMobile || filtersOpen) && <div className={isMobile ? 'toolbar-filters' : undefined} style={isMobile ? undefined : { display: 'contents' }}>
                <Select label="Trier" value={sort} onChange={setSort} options={[['opportunity', 'Priorité de traitement'], ['fresh', 'Plus récentes'], ['alpha', 'A → Z']]} />
                <Select label="Catégorie" value={metierFilter} onChange={setMetierFilter} options={[['all', 'Toutes catégories'], ...METIER_RULES.filter(m => metierCounts[m.label]).map(m => [m.label, `${m.label} (${metierCounts[m.label]})`])]} />
                <Select label="Lieu" value={tier} onChange={setTier} options={[['all', 'Tous les lieux'], ['paris', 'Paris / IDF'], ['lyon', 'Lyon'], ['marseille', 'Marseille / Sud'], ['lille', 'Lille'], ['toulouse', 'Toulouse'], ['bordeaux', 'Bordeaux'], ['nantes', 'Nantes'], ['nice', 'Nice / Sophia'], ['montpellier', 'Montpellier'], ['strasbourg', 'Strasbourg'], ['rennes', 'Rennes']]} />
                <Select label="Télétravail" value={remoteFilter} onChange={setRemoteFilter} options={[['all', 'Tout télétravail'], ['full', 'Télétravail complet'], ['partial', 'Hybride'], ['none', 'Sur site'], ['unknown', 'Télétravail à confirmer']]} />
                <Select label="Source" value={source} onChange={setSource} options={[['all', 'Toutes les sources'], ...Object.entries(SOURCE_LABELS)]} />
              </div>}
              {!isMobile && <div className="view-toggle" role="group" aria-label="Affichage">
                <button aria-label="Cartes" aria-pressed={view === 'cards'} onClick={() => setView('cards')}><svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinejoin="round"><rect x="4" y="4" width="7" height="7" rx="1.5" /><rect x="13" y="4" width="7" height="7" rx="1.5" /><rect x="4" y="13" width="7" height="7" rx="1.5" /><rect x="13" y="13" width="7" height="7" rx="1.5" /></svg></button>
                <button aria-label="Liste" aria-pressed={view === 'list'} onClick={() => setView('list')}><svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round"><path d="M4 6h16M4 12h16M4 18h16" /></svg></button>
              </div>}
              {liked.size > 0 && <button className="btn" onClick={handleBatchGenerate} disabled={batchProgress?.running}>
                {batchProgress?.running ? <><span className="spinner" /><span className="figure">{batchProgress.done}/{batchProgress.total}</span></> : `Générer ${liked.size} CV likés`}
              </button>}
              <div className="toolbar-count"><span className="figure">{filtered.length}</span> résultats</div>
            </div>

            <SourceHealth statuses={data?.source_status} offers={data?.offers || []} scanDate={data?.scan_date} />
            {localMode && (!isMobile || filtersOpen) && <LocalOfferForm onGenerate={handleGenerate} busy={Object.values(generations).some(value => value === 'loading')} />}

            {(data?.pending_scan || (allOffers.length === 0 && scanning)) ? (
              <div className="empty">
                <span className="spinner" style={{ width: 24, height: 24, marginBottom: 16 }} />
                <div style={{ color: 'var(--ink)', fontWeight: 600 }}>Scan en cours sur {Object.keys(data?.source_status || {}).length || 7} plateformes.</div>
                <div>Tes offres arrivent à la fin du scan, en 2 à 3 minutes.</div>
              </div>
            ) : (offersLoading || offersError) && !data ? null : filtered.length === 0 ? (
              <div className="empty">{statsFilter === 'go' ? "Pas d'offre sans point à préparer pour l'instant. Regarde « Prépare un point »." : 'Aucune offre ne correspond. Élargis tes critères.'}</div>
            ) : (
              <>
                {view === 'cards' || isMobile
                  ? <div className="offer-grid">{paginatedOffers.map(renderOffer)}</div>
                  : <div className="offer-list">{paginatedOffers.map((offer, i) => <OfferRow key={`${offer.url}-${i}`} offer={offer} applied={generatedOffers.has(offer.url)} onPrepare={setApplicationOffer} />)}</div>}
                {totalPages > 1 && (
                  <div className="pagination">
                    <button className="btn btn-small" onClick={() => setPage(p => Math.max(0, p - 1))} disabled={page === 0}>Précédent</button>
                    <span className="figure" style={{ fontSize: 13 }}>{page + 1} / {totalPages}</span>
                    <button className="btn btn-small" onClick={() => setPage(p => Math.min(totalPages - 1, p + 1))} disabled={page >= totalPages - 1}>Suivant</button>
                  </div>
                )}
                <RejectedOffers />
              </>
            )}
          </>
        )}
      </main>
      <footer className="site-footer">Missora · Fait pour postuler beaucoup, sans postuler mal.</footer>

      {/* ── Preview Modal ── */}
      {/* ── Generation Walkthrough Modal ── */}
      {/* CV Upload Gate */}
      {applicationOffer && <OfferApplicationModal offer={applicationOffer} apiFetch={apiFetch} onClose={() => setApplicationOffer(null)} onGenerate={handleGenerate} application={applications.find(app => app.apply_link && app.apply_link === applicationOffer.url)} onConfirmSent={handleConfirmSent} onPreview={(offer, app) => setPreview({ offer, result: { ...app, application_id: app.id } })} />}
      {/* Company name gate for anonymous offers */}
      {companyGate && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.6)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 200, backdropFilter: 'blur(4px)' }}>
          <div style={{ background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-lg)', width: '100%', maxWidth: 420, padding: '28px 32px', animation: 'fadeUp 0.3s ease' }}>
            <div style={{ fontSize: 16, fontWeight: 700, color: 'var(--ink)', marginBottom: 6 }}>Nom de l'entreprise</div>
            <div style={{ fontSize: 12, color: 'var(--ink-muted)', marginBottom: 16, lineHeight: 1.5 }}>
              Cette offre ne donne pas le nom de l'entreprise. Ouvre l'offre pour le trouver, puis saisis-le ici pour adapter ta candidature.
            </div>
            <a href={companyGate.offer.url} target="_blank" rel="noopener noreferrer" style={{ fontSize: 12, color: 'var(--brand-text)', textDecoration: 'none', fontWeight: 600, display: 'inline-block', marginBottom: 12 }}>Voir l'offre ↗</a>
            <input value={companyGate._name || ''} onChange={e => setCompanyGate(g => ({...g, _name: e.target.value}))}
              onKeyDown={e => { if (e.key === 'Enter') { const o = {...companyGate.offer, company: (companyGate._name || '').trim() || companyGate.offer.company, _companyOverride: true}; setCompanyGate(null); handleGenerate(o) } }}
              placeholder="ex: Capgemini, Sopra Steria..."
              autoFocus
              style={{ width: '100%', padding: '10px 14px', background: 'var(--surface-100)', border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)', color: 'var(--ink)', fontSize: 13, outline: 'none', marginBottom: 12 }} />
            <div style={{ display: 'flex', gap: 8 }}>
              <button onClick={() => { const o = {...companyGate.offer, company: (companyGate._name || '').trim() || companyGate.offer.company, _companyOverride: true}; setCompanyGate(null); handleGenerate(o) }} style={{
                flex: 1, padding: '10px', background: 'var(--brand)', color: 'var(--on-brand)', border: 'none',
                borderRadius: 'var(--radius-sm)', fontSize: 13, fontWeight: 600, cursor: 'pointer',
              }}>{(companyGate._name || '').trim() ? 'Générer le CV' : 'Générer quand même'}</button>
              <button onClick={() => setCompanyGate(null)} style={{
                padding: '10px 16px', background: 'none', border: '1px solid var(--line)',
                color: 'var(--ink-muted)', borderRadius: 'var(--radius-sm)', fontSize: 13, cursor: 'pointer',
              }}>Annuler</button>
            </div>
          </div>
        </div>
      )}

      {/* CV upload gate */}
      {cvGate && <CvGateModal offer={cvGate.offer} onComplete={(offer) => { setCvGate(null); setHasRealCv(true); if (offer) handleGenerate(offer); handleScan() }} onClose={() => setCvGate(null)} />}

      {/* Generation Walkthrough */}
      <GenerationModal genModal={genModal} onCancel={() => { genModal?.abortController?.abort(); setGenModal(null) }} onMinimize={() => setGenModal(null)} />

      {/* ── Preview Modal ── */}
      {preview && <PreviewModal preview={preview} onConfirm={() => setPreview(null)} onRecompile={handleRecompile} onClose={() => setPreview(null)} onRegenerate={offer => handleGenerate(offer, { previewUpdate: true })} />}

      {/* ── Batch Progress (floating) ── */}
      {batchProgress?.running && (
        <div style={{ position: 'fixed', bottom: 80, right: 20, background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-md)', padding: '14px 18px', width: 300, zIndex: 98, boxShadow: 'var(--shadow-lift)', animation: 'fadeUp 0.3s ease' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
            <div style={{ width: 16, height: 16, border: '2px solid var(--brand-text)', borderTopColor: 'var(--brand-text)', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
            <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--ink)' }}>Génération en cours</div>
          </div>
          <div style={{ width: '100%', height: 6, borderRadius: 'var(--radius-sm)', background: 'var(--surface-300)', overflow: 'hidden', marginBottom: 8 }}>
            <div style={{ width: `${(batchProgress.done / batchProgress.total) * 100}%`, height: '100%', borderRadius: 'var(--radius-sm)', background: 'var(--brand)', transition: 'width 0.5s ease' }} />
          </div>
          <div style={{ fontSize: 11, color: 'var(--ink-muted)' }}>
            {batchProgress.done} / {batchProgress.total} candidatures
            {batchProgress.current && <span style={{ color: 'var(--ink-muted)' }}> — {batchProgress.current.company}</span>}
          </div>
        </div>
      )}

      {/* ── Gen Log ── */}
      {genLog.length > 0 && (
        <div style={{ position: 'fixed', bottom: 20, right: 20, background: 'var(--surface-200)', border: '1px solid var(--line)', borderRadius: 'var(--radius-md)', padding: '12px 16px', width: 340, maxHeight: 200, overflowY: 'auto', zIndex: 99, boxShadow: 'var(--shadow-lift)', fontFamily: 'var(--font-mono)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
            <span style={{ color: 'var(--ink-muted)', fontSize: 10, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.06em' }}>Log</span>
            <button onClick={() => setGenLog([])} style={{ background: 'none', border: 'none', color: 'var(--ink-muted)', cursor: 'pointer', fontSize: 12 }}>×</button>
          </div>
          {genLog.map((l, i) => (
            <div key={i} style={{ fontSize: 11, lineHeight: 1.7, color: l.type === 'ok' ? 'var(--score-a)' : l.type === 'err' ? 'var(--danger)' : l.type === 'meta' ? 'var(--ink-muted)' : 'var(--ink-muted)' }}>
              <span style={{ color: 'var(--ink-muted)', marginRight: 6 }}>{l.time}</span>{l.msg}
            </div>
          ))}
        </div>
      )}

      {/* ── Mobile bottom navigation ── */}
      <nav className="m-bottom-nav" aria-label="Navigation principale">
        {NAV_ITEMS.filter(item => ['home', 'offers', 'kanban', 'profile'].includes(item.id)).map(item => (
          <button key={item.id} aria-current={tab === item.id ? 'page' : undefined} onClick={() => goTo(item.id)}>
            {item.icon}<span>{item.label}</span>
          </button>
        ))}
      </nav>

      {/* ── Toast ── */}
      {toast && (
        <div style={{
          position: 'fixed', bottom: isMobile ? 76 : 20, left: '50%', transform: 'translateX(-50%)',
          background: toast.type === 'ok' ? 'var(--score-a-soft)' : toast.type === 'warn' ? 'var(--score-b-soft)' : 'var(--danger-soft)',
          border: `1px solid ${toast.type === 'ok' ? 'var(--score-a)' : toast.type === 'warn' ? 'var(--score-b)' : 'var(--danger)'}`,
          color: toast.type === 'ok' ? 'var(--score-a)' : toast.type === 'warn' ? 'var(--score-b)' : 'var(--danger)',
          borderRadius: 'var(--radius-md)', padding: '10px 20px', fontSize: 13, fontWeight: 500,
          zIndex: 100, boxShadow: 'var(--shadow-lift)', display: 'flex', alignItems: 'center', gap: 8,
          animation: 'fadeIn 0.2s ease', backdropFilter: 'blur(12px)',
        }}>
          {toast.msg}
          <button onClick={() => setToast(null)} style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', opacity: 0.6, fontSize: 14, marginLeft: 4 }}>×</button>
        </div>
      )}
    </div>
  )
}
