// Copia sul telefono delle partite da scoutare: appena c'è rete si scaricano tutte, così poi si può scoutare anche
// in palestra senza internet (le azioni partono quando torna la rete).
import { api } from './api'

const LIST_KEY = 'fv_scout_list'
const read = (key) => {
  try {
    return JSON.parse(localStorage.getItem(key))
  } catch {
    return null
  }
}
const write = (key, value) => {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* memoria piena: pazienza */
  }
}

export const cachedScoutList = () => read(LIST_KEY)

// elenco delle partite (anche dalla copia, se manca la rete) e, con la rete, una copia di ognuna già iniziata
export async function loadScoutList() {
  try {
    const { matches } = await api('/scout/matches')
    write(LIST_KEY, matches)
    prefetchPacks(matches)
    return { matches, cached: false }
  } catch (e) {
    const cached = read(LIST_KEY)
    if (e.offline && cached) return { matches: cached, cached: true }
    throw e
  }
}

async function prefetchPacks(matches) {
  for (const m of matches) {
    if (!m.can_scout) continue
    const pending = read(`fv_scout_outbox_${m.id}`)
    if (pending && pending.length) continue // azioni ancora sul telefono: la copia si aggiorna dopo l'invio
    try {
      const data = await api(`/scout/matches/${m.id}`)
      write(`fv_scout_pack_${m.id}`, {
        match: data.match,
        players: data.players.map(({ stat, sets_played, ...p }) => p), // eslint-disable-line no-unused-vars
        options: data.options, court_enabled: data.court_enabled, coach: data.coach, report_url: data.report_url,
        other_scorer: data.other_scorer, events: data.events || [],
      })
    } catch {
      /* senza rete o non ancora iniziata: pazienza */
    }
  }
}
