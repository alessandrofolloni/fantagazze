// Le due parti "fanta" dell'app, separate dallo scout: scommesse e figurine, ognuna con le sue schede in alto.
import { feature, store } from './api'

export const fantaTabs = () => [
  { to: '/scommesse', label: '🎟️ Giocate' },
  { to: '/classifica', label: '🏆 Classifica' },
  { to: '/obiettivi', label: '🏅 Obiettivi' },
]

export const stickerTabs = () => [
  { to: '/figurine', label: '🃏 Album' },
  { to: '/bustine', label: '🎴 Bustine', badge: store.user?.packs || 0 },
  { to: '/scambi', label: '🤝 Scambi', badge: store.user?.trades || 0 },
]

// gli obiettivi contano anche le figurine: senza scommesse restano raggiungibili da lì
export const achievementsHome = () => (feature('bets') ? fantaTabs() : stickerTabs())
