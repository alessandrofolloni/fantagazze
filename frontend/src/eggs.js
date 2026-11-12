// Segreti nascosti nell'app (easter egg): il server controlla e sblocca gli obiettivi rari.
import { api, store } from './api'
import { checkAchievements } from './achievements'

export async function foundEgg(key, notify) {
  if (!store.user) return
  try {
    const res = await api('/eggs', { method: 'POST', body: { key } })
    if (res.new) {
      notify(`🥚 Hai trovato un segreto! (${res.found}/${res.total})`)
      checkAchievements(true)
    }
  } catch {
    /* niente da trovare: nessun messaggio, il segreto resta segreto */
  }
}

// ora italiana, per il segreto notturno
export const romeHour = () =>
  Number(new Intl.DateTimeFormat('it-IT', { hour: 'numeric', hourCycle: 'h23', timeZone: 'Europe/Rome' }).format(new Date()))
