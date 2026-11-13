// Icone dei temi delle espansioni a tempo limitato (i nomi arrivano dal server)
export const THEME_ICON = {
  natale: '🎄', carnevale: '🎭', pasqua: '🐣', tots: '⭐', totw: '🌟', halloween: '🎃', estate: '☀️', playoff: '🏆', speciale: '✨', diamante: '💎', icon: '👑',
}

// nome della carta speciale sotto la figurina e nell'apertura delle bustine
export const specialLabel = (special) =>
  special.theme === 'totw' ? 'Team of the Week' : special.theme === 'diamante' ? 'Diamante' : special.theme === 'icon' ? 'Icon' : 'Edizione limitata'

// la maglia (figurina diamante) non è un giocatore: per la carta basta il nome
export const jerseyPlayer = (card) => ({ name: card.special?.title || 'Maglia', number: null, role: '' })

