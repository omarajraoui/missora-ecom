import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY

// Google sessions are selected by the API; they must not require legacy Supabase keys.
export const localMode = import.meta.env.VITE_LOCAL_MODE === 'true' || !supabaseUrl || !supabaseAnonKey
const localUser = { id: 'local', email: 'local@localhost', user_metadata: { full_name: 'Omar · Local' } }
const localSession = { user: localUser }
export const supabase = localMode ? {
  auth: {
    getSession: async () => ({ data: { session: localSession } }),
    refreshSession: async () => ({ data: { session: localSession } }),
    onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }),
    signOut: async () => {},
  },
} : createClient(supabaseUrl, supabaseAnonKey)
