// Tabellino per fondamentale, uguale in scout, referto a mano e riepilogo (e nel PDF, lato server).
// Si segnano le singole azioni; i "Tot" e i punti si calcolano sempre da soli.
export const STAT_GROUPS = [
  {
    label: 'Attacco',
    cols: [
      { key: 'attack', short: 'Punto', label: 'Attacchi punto' },
      { key: 'attacks_in_play', short: 'In campo', label: 'Attacchi rimasti in campo' },
      { key: 'attack_errors', short: 'Errore', label: 'Attacchi sbagliati', bad: true },
      { key: 'blocked', short: 'Murato', label: 'Murate prese', bad: true },
      { key: 'attacks', short: 'Tot', label: 'Attacchi totali', sum: ['attack', 'attacks_in_play', 'attack_errors', 'blocked'] },
    ],
  },
  {
    label: 'Battuta',
    cols: [
      { key: 'aces', short: 'Ace', label: 'Ace' },
      { key: 'serves_in_play', short: 'In campo', label: 'Battute in campo' },
      { key: 'serve_errors', short: 'Errore', label: 'Battute sbagliate', bad: true },
      { key: 'serves', short: 'Tot', label: 'Battute totali', sum: ['aces', 'serves_in_play', 'serve_errors'] },
    ],
  },
  { label: 'Muro', cols: [{ key: 'blocks', short: 'Punto', label: 'Muri punto' }] },
  { label: 'Altro', cols: [{ key: 'other_errors', short: 'Errori', label: 'Altri errori (invasioni, doppie…)', bad: true }] },
]

const n = (v) => Number(v) || 0

// attacchi punto: nello scout e nel referto salvato ci sono i punti totali, ace e muri
export const attackOf = (s) => Math.max(0, n(s.points) - n(s.aces) - n(s.blocks))

// valore di una colonna: le colonne "Tot" sono la somma delle altre del gruppo
export const cellValue = (row, col) => (col.sum ? col.sum.reduce((acc, k) => acc + n(row[k]), 0) : n(row[col.key]))

// punti totali = attacchi punto + ace + muri
export const pointsOf = (row) => n(row.attack) + n(row.aces) + n(row.blocks)

// gruppi in più, se l'admin li ha accesi in Funzioni (scout e referto a mano)
export const EXTRA_STAT_GROUPS = [
  {
    feature: 'scout_rec',
    label: 'Ricezione',
    cols: [
      { key: 'rec_pp', short: '++', label: 'Ricezioni perfette' },
      { key: 'rec_p', short: '+', label: 'Ricezioni buone' },
      { key: 'rec_m', short: '−', label: 'Ricezioni scarse' },
      { key: 'rec_err', short: 'Err', label: 'Errori in ricezione (ace loro)', bad: true },
      { key: 'rec_tot', short: 'Tot', label: 'Ricezioni totali', sum: ['rec_pp', 'rec_p', 'rec_m', 'rec_err'] },
    ],
  },
  {
    feature: 'scout_def',
    label: 'Difesa',
    cols: [
      { key: 'def_pp', short: '++', label: 'Difese perfette' },
      { key: 'def_p', short: '+', label: 'Difese buone' },
      { key: 'def_m', short: '−', label: 'Difese scarse' },
      { key: 'def_err', short: 'Err', label: 'Palloni non difesi', bad: true },
      { key: 'def_tot', short: 'Tot', label: 'Difese totali', sum: ['def_pp', 'def_p', 'def_m', 'def_err'] },
    ],
  },
]
