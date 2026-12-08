import { clearCvDrafts, setCvDraftOwner } from './cvDraftStorage'
import { useState, useEffect, createContext, useContext } from 'react'
import { supabase } from './supabase'
import { loadAuth, apiFetch, authEnabled } from './api'
import { Logo } from './Logo.jsx'

const AuthContext = createContext(null)

export function useAuth() {
  return useContext(AuthContext)
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [google, setGoogle] = useState(false)
  const [error, setError] = useState('')

  const acceptUser = next => { setCvDraftOwner(next?.id); setUser(next) }

  const refresh = async () => {
    setError(''); setLoading(true)
    try {
      const session = await loadAuth()
      setGoogle(session.enabled)
      if (session.enabled) acceptUser(session.user)
      else {
        const { data: { session: legacy } } = await supabase.auth.getSession()
        acceptUser(legacy?.user ?? null)
      }
    } catch (failure) { setError(failure.message) }
    finally { setLoading(false) }
  }
  useEffect(() => {
    refresh()
    const expired = () => { clearCvDrafts(); acceptUser(null); setError('Ta session a expiré. Reconnecte-toi.') }
    window.addEventListener('missora-session-expired', expired)
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, session) => { if (!authEnabled()) acceptUser(session?.user ?? null) })
    return () => { window.removeEventListener('missora-session-expired', expired); subscription.unsubscribe() }
  }, [])
  const signOut = async () => {
    if (google) {
      const response = await apiFetch('/api/auth/logout', { method: 'POST' })
      if (!response.ok) throw new Error('Déconnexion impossible. Réessaie.')
      clearCvDrafts(); acceptUser(null)
      await loadAuth()
    } else { await supabase.auth.signOut(); clearCvDrafts(); acceptUser(null) }
  }

  if (loading) {
    return (
      <div style={{ height: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--surface-100)' }}>
        <div style={{ width: 20, height: 20, border: '2px solid var(--line)', borderTopColor: 'var(--brand-text)', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
      </div>
    )
  }

  return (
    <AuthContext.Provider value={{ user, signOut, google }}>
      {user ? <div key={user.id}>{children}</div> : google ? <GoogleLogin error={error} /> : error ? <main className="ob"><div className="ob-card"><p role="alert">{error}</p><button className="btn" onClick={refresh}>Réessayer</button></div></main> : <LoginPage />}
    </AuthContext.Provider>
  )
}

function LoginPage() {
  const [loading, setLoading] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [mode, setMode] = useState('social') // 'social' | 'password' | 'magic'
  const [sent, setSent] = useState(false)
  const [error, setError] = useState(null)
  const [isSignUp, setIsSignUp] = useState(false)

  const handleGoogle = async () => {
    setLoading(true); setError(null)
    const { error } = await supabase.auth.signInWithOAuth({
      provider: 'google',
      options: { redirectTo: window.location.origin },
    })
    if (error) { setError(error.message); setLoading(false) }
  }

  const handlePassword = async (e) => {
    e.preventDefault()
    if (!email.trim() || !password.trim()) return
    setLoading(true); setError(null)
    if (isSignUp) {
      const { error } = await supabase.auth.signUp({ email: email.trim(), password: password.trim() })
      if (error) { setError(error.message); setLoading(false) }
      else { setLoading(false) }
    } else {
      const { error } = await supabase.auth.signInWithPassword({ email: email.trim(), password: password.trim() })
      if (error) { setError(error.message); setLoading(false) }
    }
  }

  const handleMagicLink = async (e) => {
    e.preventDefault()
    if (!email.trim()) return
    setLoading(true); setError(null)
    const { error } = await supabase.auth.signInWithOtp({
      email: email.trim(),
      options: { emailRedirectTo: window.location.origin },
    })
    if (error) { setError(error.message); setLoading(false) }
    else { setSent(true); setLoading(false) }
  }

  return (
    <div className="login">
      <div>
        <Logo size={36} />
        <h1 className="login-title">Toutes les missions. Le bon CV. Un clic.</h1>
        <p className="login-lead">Missora scanne les plateformes, garde les offres que tu peux vraiment décrocher et prépare une candidature adaptée à chacune.</p>
        <ul className="login-args">
          <li><strong>Tout au même endroit.</strong> Une seule liste, sans doublons.</li>
          <li><strong>Tes vraies chances.</strong> Chaque offre est comparée à ta stack et ton niveau.</li>
          <li><strong>Direct à la candidature.</strong> On suit les liens jusqu'à la page où postuler.</li>
        </ul>
      </div>
      <div>
        <div className="login-card">
          {sent ? (
            <div style={{ textAlign: 'center' }}>
              <div style={{ width: 48, height: 48, borderRadius: '50%', background: 'var(--score-a-soft)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', fontSize: 22, marginBottom: 16, border: '1px solid var(--score-a)' }}>
                <svg width="22" height="22" fill="none" viewBox="0 0 24 24" stroke="var(--score-a)" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
              </div>
              <div style={{ fontSize: 16, fontWeight: 600, color: 'var(--ink)', marginBottom: 6 }}>Vérifie tes e-mails</div>
              <div style={{ fontSize: 13, color: 'var(--ink-muted)', lineHeight: 1.5 }}>Un lien de connexion a été envoyé à <span style={{ color: 'var(--brand-text)', fontWeight: 500 }}>{email}</span></div>
              <button onClick={() => { setSent(false); setEmail('') }} style={{ marginTop: 20, background: 'none', border: '1px solid var(--line)', color: 'var(--ink-muted)', borderRadius: 'var(--radius-sm)', padding: '8px 16px', fontSize: 12, cursor: 'pointer', fontWeight: 500 }}>Retour</button>
            </div>
          ) : (
            <>
              {/* Google */}
              <button onClick={handleGoogle} disabled={loading} style={{
                width: '100%', padding: '12px 16px', background: '#fff', color: '#1a1a1a', border: 'none',
                borderRadius: 'var(--radius-sm)', fontSize: 14, fontWeight: 600, cursor: loading ? 'wait' : 'pointer',
                display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10,
                transition: 'all 0.15s', opacity: loading && mode === 'social' ? 0.6 : 1,
              }}>
                <svg width="18" height="18" viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 01-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/></svg>
                Continuer avec Google
              </button>

              {/* Divider */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 12, margin: '20px 0' }}>
                <div style={{ flex: 1, height: 1, background: 'var(--line)' }} />
                <span style={{ fontSize: 11, color: 'var(--ink-muted)', fontWeight: 500 }}>OU</span>
                <div style={{ flex: 1, height: 1, background: 'var(--line)' }} />
              </div>

              {/* Email + Password */}
              <form onSubmit={handlePassword}>
                <div style={{ marginBottom: 12 }}>
                  <label style={{ fontSize: 12, fontWeight: 500, color: 'var(--ink-muted)', display: 'block', marginBottom: 6 }}>E-mail</label>
                  <input
                    type="email" value={email} onChange={e => setEmail(e.target.value)}
                    placeholder="toi@exemple.fr" required
                    style={{
                      width: '100%', padding: '10px 14px', background: 'var(--surface-200)',
                      border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)',
                      color: 'var(--ink)', fontSize: 14, outline: 'none',
                      transition: 'border-color 0.15s',
                    }}
                    onFocus={e => e.target.style.borderColor = 'var(--brand-text)'}
                    onBlur={e => e.target.style.borderColor = 'var(--line)'}
                  />
                </div>
                <div style={{ marginBottom: 16 }}>
                  <label style={{ fontSize: 12, fontWeight: 500, color: 'var(--ink-muted)', display: 'block', marginBottom: 6 }}>Mot de passe</label>
                  <input
                    type="password" value={password} onChange={e => setPassword(e.target.value)}
                    placeholder="••••••••" required minLength={6}
                    style={{
                      width: '100%', padding: '10px 14px', background: 'var(--surface-200)',
                      border: '1px solid var(--line)', borderRadius: 'var(--radius-sm)',
                      color: 'var(--ink)', fontSize: 14, outline: 'none',
                      transition: 'border-color 0.15s',
                    }}
                    onFocus={e => e.target.style.borderColor = 'var(--brand-text)'}
                    onBlur={e => e.target.style.borderColor = 'var(--line)'}
                  />
                </div>
                <button type="submit" disabled={loading} style={{
                  width: '100%', padding: '10px 16px', background: 'var(--brand)', color: 'var(--on-brand)',
                  border: 'none', borderRadius: 'var(--radius-sm)', fontSize: 14, fontWeight: 600,
                  cursor: loading ? 'wait' : 'pointer', opacity: loading ? 0.6 : 1,
                  transition: 'all 0.15s',
                }}>
                  {loading ? 'Chargement…' : isSignUp ? 'Créer un compte' : 'Se connecter'}
                </button>
                <button type="button" onClick={() => setIsSignUp(!isSignUp)} style={{
                  width: '100%', marginTop: 8, padding: '8px', background: 'none', border: 'none',
                  color: 'var(--ink-muted)', fontSize: 12, cursor: 'pointer',
                }}>
                  {isSignUp ? 'Déjà un compte ? Se connecter' : 'Pas de compte ? Créer un compte'}
                </button>
              </form>

              {error && (
                <div style={{ marginTop: 14, padding: '8px 12px', borderRadius: 'var(--radius-sm)', background: 'var(--danger-soft)', color: 'var(--danger)', fontSize: 12, border: '1px solid var(--danger)' }}>
                  {error}
                </div>
              )}
            </>
          )}
        </div>

        <div className="login-footer">Missora · Fait pour postuler beaucoup, sans postuler mal.</div>
      </div>
    </div>
  )
}

function GoogleLogin({ error }) {
  const failed = new URLSearchParams(window.location.search).has('auth_error')
  return <main className="login">
    <div><Logo size={36} /><h1 className="login-title">Ta prochaine opportunité commence ici.</h1>
      <p className="login-lead">Trouve les offres adaptées à ton profil et suis tes candidatures au même endroit.</p>
    </div>
    <section className="login-card">
      <h2 className="ob-title">Bienvenue sur Missora</h2>
      <p className="ob-lead">Connecte-toi, ajoute ton CV et corrige ce qu'on a compris. Trois étapes pour commencer.</p>
      {(error || failed) && <p role="alert" className="ob-error">{error || 'La connexion a été annulée ou a échoué. Tu peux réessayer.'}</p>}
      <a className="btn btn-primary google-login" href="/api/auth/google">Continuer avec Google</a>
      <p className="ob-hint">Ton e-mail sert à retrouver ton compte et à protéger tes données. Missora ne demande pas l'accès à Gmail ni à tes contacts.</p>
    </section>
  </main>
}
