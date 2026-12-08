import { useEffect, useRef, useState } from 'react'

const CONTRACTS = [['cdi', 'CDI'], ['cdd', 'CDD'], ['freelance', 'Freelance'], ['alternance', 'Alternance'], ['stage', 'Stage'], ['interim', 'Intérim']]
const EMPTY_ANSWERS = { roles: [], mastered: [], notions: [], experience_years: null, contract_types: ['cdi'], cities: [], accept_remote: true, min_daily_rate: null, mobility: false, available_from: null, min_annual_salary: null, preferred_sectors: [], excluded_keywords: [], working_languages: [] }

async function readJson(response) {
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.error || 'Le serveur ne répond pas. Réessaie.')
  return data
}

function ChipInput({ label, values, onChange, placeholder, hint }) {
  const [draft, setDraft] = useState('')
  const add = () => {
    const value = draft.trim()
    if (value && !values.some(item => item.toLowerCase() === value.toLowerCase())) onChange([...values, value])
    setDraft('')
  }
  return <div className="ob-field">
    <label className="ob-label">
      {label}
      <input className="field" value={draft} placeholder={placeholder} onChange={event => setDraft(event.target.value)}
        onBlur={add} onKeyDown={event => { if (event.key === 'Enter' || event.key === ',') { event.preventDefault(); add() } }} />
    </label>
    {hint && <p className="ob-hint">{hint}</p>}
    {values.length > 0 && <ul className="ob-chips">
      {values.map(value => <li key={value}>
        <button type="button" className="ob-chip" aria-label={`Retirer ${value}`} onClick={() => onChange(values.filter(item => item !== value))}>{value} <span aria-hidden="true">×</span></button>
      </li>)}
    </ul>}
  </div>
}

// One tap moves a skill between the two levels. Removing is a separate, explicit button.
function SkillLevels({ answers, update }) {
  const [draft, setDraft] = useState('')
  const move = (skill, from, to) => update({ [from]: answers[from].filter(item => item !== skill), [to]: [...answers[to], skill] })
  const remove = (skill, from) => update({ [from]: answers[from].filter(item => item !== skill) })
  const add = () => {
    const value = draft.trim()
    if (value && ![...answers.mastered, ...answers.notions].some(item => item.toLowerCase() === value.toLowerCase())) update({ mastered: [...answers.mastered, value] })
    setDraft('')
  }
  const row = (skill, from, to, label) => <li key={skill} className="ob-skill">
    <span>{skill}</span>
    <span className="ob-skill-actions">
      <button type="button" className="btn btn-small" onClick={() => move(skill, from, to)}>{label}</button>
      <button type="button" className="btn btn-small" aria-label={`Retirer ${skill}`} onClick={() => remove(skill, from)}>×</button>
    </span>
  </li>
  return <div className="ob-field">
    <div className="ob-label">Mes compétences</div>
    <p className="ob-hint">Elles servent à trouver et classer les offres. Ajoute celles qui manquent, retire celles qui ne te représentent pas.</p>
    {answers.mastered.length > 0 && <><div className="ob-sublabel">Je maîtrise</div><ul className="ob-skills">{answers.mastered.map(skill => row(skill, 'mastered', 'notions', 'Notions'))}</ul></>}
    {answers.notions.length > 0 && <><div className="ob-sublabel">J'ai des notions</div><ul className="ob-skills">{answers.notions.map(skill => row(skill, 'notions', 'mastered', 'Maîtrisée'))}</ul></>}
    <label className="ob-label">
      Ajouter une compétence
      <input className="field" value={draft} placeholder="Ex. Comptabilité, Excel, Soins infirmiers" onChange={event => setDraft(event.target.value)}
        onBlur={add} onKeyDown={event => { if (event.key === 'Enter' || event.key === ',') { event.preventDefault(); add() } }} />
    </label>
  </div>
}

function SearchQuestions({ answers, update }) {
  const toggle = kind => {
    const next = answers.contract_types.includes(kind) ? answers.contract_types.filter(item => item !== kind) : [...answers.contract_types, kind]
    update({ contract_types: next })
  }
  return <>
    <ChipInput label="Postes recherchés" values={answers.roles} onChange={roles => update({ roles })} placeholder="Ex. Comptable, Chef de projet" hint="Écris-les comme sur une annonce. Valide chacun avec Entrée." />
    <fieldset className="ob-field ob-fieldset">
      <legend className="ob-label">Type de contrat</legend>
      <div className="ob-options">
        {CONTRACTS.map(([kind, label]) => <label key={kind} className={`ob-option${answers.contract_types.includes(kind) ? ' selected' : ''}`}>
          <input type="checkbox" checked={answers.contract_types.includes(kind)} onChange={() => toggle(kind)} />{label}
        </label>)}
      </div>
    </fieldset>
    <ChipInput label="Villes" values={answers.cities} onChange={cities => update({ cities })} placeholder="Ex. Lyon" hint="Villes où tu peux travailler. Laisse vide pour chercher dans toute la France ; pas besoin de ton adresse." />
    <label className="ob-toggle">
      <input type="checkbox" checked={answers.accept_remote} onChange={event => update({ accept_remote: event.target.checked })} />
      J'accepte aussi le télétravail complet (pays autorisés à vérifier)
    </label>
    {answers.contract_types.includes('freelance') && <label className="ob-label ob-field">
      Tarif journalier minimum, en euros (facultatif)
      <input className="field" type="number" inputMode="numeric" min="0" value={answers.min_daily_rate ?? ''} onChange={event => update({ min_daily_rate: event.target.value === '' ? null : Number(event.target.value) })} />
    </label>}
    {answers.contract_types.some(kind => ['cdi', 'cdd'].includes(kind)) && <label className="ob-label ob-field">
      Salaire annuel brut minimum, en euros (facultatif)
      <input className="field" type="number" inputMode="numeric" min="0" value={answers.min_annual_salary ?? ''} onChange={event => update({ min_annual_salary: event.target.value === '' ? null : Number(event.target.value) })} />
      <span className="ob-hint">Ce montant sert à signaler les offres sous ton seuil, jamais à compléter ton CV.</span>
    </label>}
    <details className="ob-optional">
      <summary>Affiner ma recherche (facultatif)</summary>
      <p className="ob-hint">Ces choix servent seulement à chercher et classer les offres. Ils ne sont jamais ajoutés au CV.</p>
      <label className="ob-toggle"><input type="checkbox" checked={answers.mobility} onChange={event => update({ mobility: event.target.checked })} />J'envisage une mobilité hors de ces villes</label>
      <p className="ob-hint">Tes villes et ta mobilité servent à vérifier la présence demandée ; aucune adresse précise n'est nécessaire.</p>
      <label className="ob-label ob-field">Disponible à partir du
        <input className="field" type="date" value={answers.available_from || ''} onChange={event => update({ available_from: event.target.value || null })} />
        <span className="ob-hint">Cette date signale les démarrages trop tôt. Laisse vide si tu ne veux pas la préciser.</span>
      </label>
      <ChipInput label="Secteurs préférés" values={answers.preferred_sectors} onChange={preferred_sectors => update({ preferred_sectors })} placeholder="Ex. Santé, énergie" hint="Ils sont favorisés lorsqu'ils apparaissent dans l'offre, sans exclure les autres secteurs." />
      <ChipInput label="À éviter dans les offres" values={answers.excluded_keywords} onChange={excluded_keywords => update({ excluded_keywords })} placeholder="Ex. Astreinte" hint="Une offre contenant un de ces termes sera écartée. Utilise des termes précis." />
      <ChipInput label="Langues de travail" values={answers.working_languages} onChange={working_languages => update({ working_languages })} placeholder="Ex. Français, Anglais" hint="Proposées depuis le CV : elles servent à signaler une langue obligatoire manquante. Ne renseigne pas ta nationalité." />
    </details>
  </>
}

export function SearchSettings({ apiFetch, onRescan }) {
  const [answers, setAnswers] = useState(null)
  const [open, setOpen] = useState(false)
  const [state, setState] = useState({ busy: false, error: '', saved: false })
  useEffect(() => {
    apiFetch('/api/profile/search').then(readJson).then(data => setAnswers({ ...EMPTY_ANSWERS, ...data })).catch(() => setState(value => ({ ...value, error: 'Recherche indisponible. Recharge la page.' })))
  }, [apiFetch])
  if (!answers) return state.error ? <div role="alert" className="ob-card ob-error">{state.error}</div> : null
  const update = change => { setAnswers(value => ({ ...value, ...change })); setState(value => ({ ...value, saved: false })) }
  const save = async () => {
    setState({ busy: true, error: '', saved: false })
    try {
      await readJson(await apiFetch('/api/profile/search', { method: 'PUT', body: JSON.stringify(answers) }))
      setState({ busy: false, error: '', saved: true })
    } catch (error) { setState({ busy: false, error: error.message, saved: false }) }
  }
  return <section className="ob-card ob-settings">
    <button type="button" className="ob-settings-toggle" aria-expanded={open} onClick={() => setOpen(value => !value)}>
      <span>Ce que je recherche</span><span aria-hidden="true">{open ? '−' : '+'}</span>
    </button>
    {open && <>
      <SearchQuestions answers={answers} update={update} />
      <label className="ob-label ob-field">
        Années d'expérience
        <input className="field" type="number" inputMode="numeric" min="0" value={answers.experience_years ?? ''} onChange={event => update({ experience_years: event.target.value === '' ? null : Number(event.target.value) })} />
      </label>
      <SkillLevels answers={answers} update={update} />
      {state.error && <div role="alert" className="ob-error">{state.error}</div>}
      <div className="ob-actions">
        <button type="button" className="btn btn-primary" disabled={state.busy} onClick={save}>{state.busy ? 'Enregistrement…' : 'Enregistrer'}</button>
        {state.saved && onRescan && <button type="button" className="btn" onClick={onRescan}>Relancer un scan</button>}
      </div>
      {state.saved && <p role="status" className="ob-hint">Enregistré. Le tri est à jour, un scan cherche de nouvelles offres avec ces choix.</p>}
    </>}
  </section>
}

export default function Onboarding({ apiFetch, onComplete, onLeave }) {
  const [step, setStep] = useState(1)
  const [mode, setMode] = useState('file')
  const [text, setText] = useState('')
  const [truth, setTruth] = useState(null)
  const [answers, setAnswers] = useState(EMPTY_ANSWERS)
  const [identity, setIdentity] = useState({ name: '', current_title: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const heading = useRef(null)
  useEffect(() => { heading.current?.focus({ preventScroll: true }); window.scrollTo(0, 0) }, [step])
  const update = change => setAnswers(value => ({ ...value, ...change }))

  const readCv = async (request) => {
    setBusy(true)
    setError('')
    try {
      const { truth: read } = await readJson(await request())
      const suggested = await readJson(await apiFetch('/api/profile/suggest', { method: 'POST', body: JSON.stringify(read) }))
      setTruth(read)
      setIdentity({ name: read.profile?.name || '', current_title: read.profile?.current_title || '' })
      setAnswers({ ...EMPTY_ANSWERS, ...suggested })
      setStep(2)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }
  const sendFile = file => {
    if (!file) return
    const body = new FormData()
    body.append('file', file)
    readCv(() => apiFetch('/api/parse-cv', { method: 'POST', body }))
  }
  const sendText = () => readCv(() => apiFetch('/api/parse-cv', { method: 'POST', body: JSON.stringify({ text }) }))
  const skipCv = () => { setError(''); setTruth(null); setStep(2) }

  const finish = async () => {
    if (!identity.name.trim()) { setStep(2); setError('Indique ton nom.'); return }
    setBusy(true)
    setError('')
    try {
      const base = truth || { experiences: [], education: [], skills: {}, certifications: [], summaries: {}, profile: {} }
      const merged = { ...base, profile: { ...base.profile, name: identity.name.trim(), current_title: identity.current_title.trim() } }
      await readJson(await apiFetch('/api/profile/truth', { method: 'PUT', body: JSON.stringify(merged) }))
      await readJson(await apiFetch('/api/profile/search', { method: 'PUT', body: JSON.stringify(answers) }))
      onComplete()
    } catch (failure) {
      setError(failure.message)
      setBusy(false)
    }
  }
  const experiences = truth?.experiences || []

  return <main className="ob">
    <div className="ob-top">
      <img src="/brand/mark.svg" alt="" width="32" height="32" />
      <p className="ob-step" aria-live="polite">Étape {step} sur 3</p>
      {onLeave && <button type="button" className="link-button" onClick={onLeave}>Quitter ce parcours</button>}
    </div>
    <div className="ob-progress" aria-hidden="true"><span style={{ width: `${step * 33.34}%` }} /></div>

    {step === 1 && <section className="ob-card">
      <h1 ref={heading} tabIndex={-1} className="ob-title">Commence avec ton CV</h1>
      <p className="ob-lead">On le lit pour remplir le reste à ta place. Tu n'auras plus qu'à corriger.</p>
      <p className="ob-hint">Ton CV sert à proposer ton métier, tes compétences et ton expérience. Lecture sans IA ; le fichier importé n'est pas conservé. Tu peux masquer tes coordonnées ou continuer sans CV.</p>
      {mode === 'file'
        ? <label className={`ob-drop${busy ? ' busy' : ''}`}>
            <input type="file" accept=".pdf,.txt,application/pdf,text/plain" disabled={busy} onChange={event => sendFile(event.target.files[0])} />
            <strong>{busy ? 'Lecture du CV…' : 'Choisir mon CV'}</strong>
            <span>PDF ou texte</span>
          </label>
        : <label className="ob-label">
            Texte de ton CV
            <textarea className="field" rows={9} value={text} onChange={event => setText(event.target.value)} />
            <button type="button" className="btn btn-primary" disabled={busy || text.trim().length < 20} onClick={sendText}>{busy ? 'Lecture du CV…' : 'Continuer'}</button>
          </label>}
      {error && <div role="alert" className="ob-error">{error}</div>}
      <div className="ob-links">
        <button type="button" className="link-button" onClick={() => { setMode(mode === 'file' ? 'text' : 'file'); setError('') }}>{mode === 'file' ? 'Coller le texte à la place' : 'Choisir un fichier à la place'}</button>
        <button type="button" className="link-button" onClick={skipCv}>Continuer sans CV</button>
      </div>
    </section>}

    {step === 2 && <section className="ob-card">
      <h1 ref={heading} tabIndex={-1} className="ob-title">{truth ? 'Voici ce qu\'on a compris' : 'Parle-nous de toi'}</h1>
      <p className="ob-lead">{truth ? 'Corrige ce qui ne va pas. Le reste de ton CV reste modifiable plus tard, dans ton profil.' : 'Quelques informations suffisent pour commencer.'}</p>
      <label className="ob-label ob-field">Nom<input className="field" autoComplete="name" value={identity.name} onChange={event => setIdentity(value => ({ ...value, name: event.target.value }))} /></label>
      <label className="ob-label ob-field">Métier actuel<input className="field" placeholder="Ex. Comptable" value={identity.current_title} onChange={event => setIdentity(value => ({ ...value, current_title: event.target.value }))} /></label>
      <label className="ob-label ob-field">
        Années d'expérience
        <input className="field" type="number" inputMode="numeric" min="0" value={answers.experience_years ?? ''} onChange={event => update({ experience_years: event.target.value === '' ? null : Number(event.target.value) })} />
      </label>
      {truth && <p className="ob-hint">{experiences.length > 0 ? `${experiences.length} expérience${experiences.length > 1 ? 's' : ''} trouvée${experiences.length > 1 ? 's' : ''} dans ton CV.` : "Aucune expérience détectée automatiquement : tu pourras les ajouter dans ton profil."}</p>}
      <SkillLevels answers={answers} update={update} />
      {error && <div role="alert" className="ob-error">{error}</div>}
      <div className="ob-actions">
        <button type="button" className="btn" onClick={() => { setError(''); setStep(1) }}>Retour</button>
        <button type="button" className="btn btn-primary" onClick={() => { if (!identity.name.trim()) { setError('Indique ton nom.'); return } setError(''); setStep(3) }}>Continuer</button>
      </div>
    </section>}

    {step === 3 && <section className="ob-card">
      <h1 ref={heading} tabIndex={-1} className="ob-title">Que recherches-tu ?</h1>
      <p className="ob-lead">C'est la dernière étape. Tout reste modifiable ensuite.</p>
      <SearchQuestions answers={answers} update={update} />
      {error && <div role="alert" className="ob-error">{error}</div>}
      <div className="ob-actions">
        <button type="button" className="btn" disabled={busy} onClick={() => { setError(''); setStep(2) }}>Retour</button>
        <button type="button" className="btn btn-primary" disabled={busy || !answers.roles.length || !answers.contract_types.length} onClick={finish}>{busy ? 'Enregistrement…' : 'Voir mes offres'}</button>
      </div>
      {(!answers.roles.length || !answers.contract_types.length) && <p className="ob-hint">Indique au moins un poste et un type de contrat.</p>}
    </section>}
  </main>
}

export function PersonalData({ apiFetch }) {
  const [confirmation, setConfirmation] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const exportData = async () => {
    setBusy(true); setError('')
    try {
      const response = await apiFetch('/api/account/export')
      if (!response.ok) throw new Error('Export indisponible. Réessaie.')
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a'); link.href = url; link.download = 'missora-mes-donnees.zip'; link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (failure) { setError(failure.message) }
    finally { setBusy(false) }
  }
  const remove = async () => {
    setBusy(true); setError('')
    try {
      await readJson(await apiFetch('/api/account', { method: 'DELETE', body: JSON.stringify({ confirmation }) }))
      window.location.href = '/'
    } catch (failure) { setError(failure.message); setBusy(false) }
  }
  return <details className="ob-card personal-data">
    <summary>Mes données</summary>
    <p>Ton CV lu, tes préférences, tes profils, tes messages et tes candidatures restent dans ton espace.</p>
    <button className="btn" disabled={busy} onClick={exportData}>Exporter mes données</button>
    <details className="ob-optional">
      <summary>Supprimer mes données et mon compte Missora</summary>
      <p>Cette action efface les données de cet espace et ferme ses sessions. Elle ne supprime pas ton compte Google. Exporte d'abord ce que tu veux conserver.</p>
      <label className="ob-label">Écris SUPPRIMER pour confirmer<input className="field" autoComplete="off" value={confirmation} onChange={event => setConfirmation(event.target.value)} /></label>
      <button className="btn" disabled={busy || confirmation !== 'SUPPRIMER'} onClick={remove}>{busy ? 'Suppression…' : 'Supprimer définitivement mes données'}</button>
    </details>
    {error && <p role="alert" className="ob-error">{error}</p>}
  </details>
}
