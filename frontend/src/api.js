import { LATEST as RELEASE_NOW } from './changelog'
import { reactive } from 'vue'

const TOKEN_KEY = 'fv_token'

function readToken() {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export const store = reactive({
  token: readToken(),
  user: null,
  rules: null,
  showIntro: false,
  slip: [], // scommesse scelte per la multipla: {id, label, odds, match_id, template, player_id}
})

const RESULT_TEMPLATES = ['win', 'win_3_0', 'win_3_1', 'win_3_2', 'tie_break', 'set_min_1', 'win_set_1']
// Le stesse regole del server, per avvisare subito: numero massimo di scommesse, niente doppioni, un solo risultato per partita,
// un solo tipo di scommessa per giocatore. Restituisce il motivo se non si può aggiungere.
// dalla quinta scommessa in su (o quanto deciso sul server) la multipla diventa una "super multipla"
// Funzioni accese dall'admin (scommesse, scout, campetto). Finché le regole non arrivano valgono quelle di base.
const FEATURE_DEFAULTS = { bets: true, scout: true, court: false }
export const feature = (name) => store.rules?.features?.[name] ?? FEATURE_DEFAULTS[name]

export const isSuper = (legs) => legs >= (store.rules?.super_multiple_legs ?? 5)

export function slipProblem(option) {
  if (store.slip.some((o) => o.id === option.id)) return "È già nella multipla"
  const max = store.rules?.multiple_max_legs ?? 10
  if (store.slip.length >= max) return `La multipla ha al massimo ${max} scommesse`
  if (RESULT_TEMPLATES.includes(option.template) &&
      store.slip.some((o) => o.match_id === option.match_id && RESULT_TEMPLATES.includes(o.template)))
    return "C'è già una scommessa sul risultato di questa partita"
  if (option.player_id && store.slip.some((o) => o.player_id === option.player_id && o.template === option.template))
    return 'Due scommesse dello stesso tipo sullo stesso giocatore non vanno insieme'
  return ''
}

// La guida iniziale si vede una volta per utente su questo dispositivo, poi dal menu.
const introKey = (user) => `fv_intro_seen_${user.id}`
export function maybeShowIntro() {
  try {
    if (store.user && !localStorage.getItem(introKey(store.user))) store.showIntro = true
  } catch {
    /* senza storage la riapre solo dal menu */
  }
}
export function closeIntro() {
  // chi ha appena visto la guida iniziale non ha bisogno anche delle novità di questa versione
  try {
    localStorage.setItem('fv_whatsnew_seen', RELEASE_NOW)
  } catch {
    /* ignora */
  }
  store.showIntro = false
  try {
    localStorage.setItem(introKey(store.user), '1')
  } catch {
    /* ignora */
  }
}

export function setSession(token, user) {
  store.token = token
  store.user = user
  try {
    token ? localStorage.setItem(TOKEN_KEY, token) : localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* modalità privata: la sessione dura finché l'app resta aperta */
  }
}

export function logout() {
  setSession(null, null)
  store.rules = null
}

export async function api(path, { method = 'GET', body } = {}) {
  const headers = { 'Content-Type': 'application/json' }
  if (store.token) headers.Authorization = `Bearer ${store.token}`
  let res
  try {
    res = await fetch(`/api${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined })
  } catch {
    const err = new Error('Connessione assente, riprova')
    err.offline = true // rete assente: chi può lavorare senza (lo scout) tiene le azioni sul telefono
    throw err
  }
  const data = await res.json().catch(() => ({}))
  if (res.status === 401 && store.token) {
    logout()
    window.location.assign('/login')
  }
  if (!res.ok) throw new Error(data.error || 'Qualcosa è andato storto')
  // tieni il saldo in testata sempre aggiornato
  if (typeof data.balance === 'number' && store.user) store.user.balance = data.balance
  return data
}

// Modalità prova (./avvia.sh prova): si entra da soli come admin. Altrove il server risponde 404.
let provaTried = false
export async function tryProvaLogin() {
  if (provaTried) return false
  provaTried = true
  try {
    const { token, user } = await api('/auth/prova', { method: 'POST' })
    setSession(token, user)
    await refreshMe() // regole e guida, come dopo un accesso normale
    return true
  } catch {
    return false
  }
}

// l'ultimo utente e le ultime regole restano sul telefono: senza rete l'app si apre lo stesso (lo scout può lavorare)
const ME_CACHE = 'fv_cache_me'
export async function refreshMe() {
  try {
    const { user } = await api('/me')
    store.user = user
    if (!store.rules) store.rules = await api('/rules')
    try {
      localStorage.setItem(ME_CACHE, JSON.stringify({ user, rules: store.rules }))
    } catch {
      /* niente memoria: pazienza */
    }
  } catch (e) {
    if (!e.offline) throw e
    let cached = null
    try {
      cached = JSON.parse(localStorage.getItem(ME_CACHE))
    } catch {
      /* niente copia */
    }
    if (!cached?.user) throw e
    store.user = cached.user
    store.rules = store.rules || cached.rules
  }
  maybeShowIntro()
  return store.user
}

const dateFmt = new Intl.DateTimeFormat('it-IT', {
  weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
})
export const formatDate = (iso) => (iso ? dateFmt.format(new Date(iso)) : '')
export const formatOdds = (o) => Number(o).toFixed(2).replace('.', ',')
export const currencyName = () => store.rules?.currency?.name || 'pt'
export const formatPoints = (n) => new Intl.NumberFormat('it-IT').format(n)

export const STATUS_LABEL = {
  draft: 'Bozza',
  open: 'Aperta',
  locked: 'In corso',
  settled: 'Conclusa',
  cancelled: 'Annullata',
}
export const OUTCOME_LABEL = { pending: 'In attesa', won: 'Vinta', lost: 'Persa', void: 'Rimborsata' }
export const ROLES = { P: 'Palleggiatore', O: 'Opposto', S: 'Schiacciatore', C: 'Centrale', L: 'Libero', A: 'Allenatore' }
