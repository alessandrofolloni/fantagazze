// Popup "obiettivo sbloccato": confronta gli obiettivi sbloccati con quelli già visti su questo dispositivo.
// La prima volta li segna come visti senza popup, per non sommergere chi li aveva già.
import { reactive } from 'vue'
import { api, store } from './api'

export const unlocks = reactive({ queue: [] })
const key = () => `fv_ach_seen_${store.user?.id}`
let last = 0

export async function checkAchievements(force = false) {
  if (!store.user) return
  const now = Date.now()
  if (!force && now - last < 20000) return // al massimo un controllo ogni 20 secondi
  last = now
  let data
  try {
    data = await api('/achievements')
  } catch {
    return
  }
  const unlocked = data.achievements.filter((a) => a.unlocked)
  let seen = null
  try {
    seen = JSON.parse(localStorage.getItem(key()))
  } catch {
    seen = null
  }
  const fresh = seen ? unlocked.filter((a) => !seen.includes(a.key)) : []
  try {
    localStorage.setItem(key(), JSON.stringify(unlocked.map((a) => a.key)))
  } catch {
    /* senza storage niente popup: pazienza */
  }
  unlocks.queue.push(...fresh)
}
