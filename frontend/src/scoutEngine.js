// Scout "tutto sul telefono": stesse regole del server (backend/app/livescore.py), così si può scoutare un'intera
// partita senza internet. Gli eventi sono l'unica fonte: punteggio, formazioni e statistiche si ricalcolano da qui.
// Il server resta la copia ufficiale: quando torna la rete le azioni partono in ordine e lui ricalcola le stesse cose.

const POINT_US = new Set(['attack', 'ace', 'block', 'opp_error', 'unknown'])
const POINT_THEM = new Set(['serve_error', 'attack_error', 'blocked', 'other_error', 'opp_point', 'rec_error', 'def_error', 'unknown'])
const PLAYER_NEEDED = new Set(['attack', 'ace', 'block', 'serve_error', 'blocked', 'rec_error', 'def_error'])
const QUALITY = new Set(['++', '+', '-'])
const RALLY_QUALITY = { attack: new Set(['+', '-', 'cov']), serve: new Set(['++', '+', '-']) }
const Q_KEY = { '++': 'pp', '+': 'p', '-': 'm', cov: 'cov' }
const RALLY = { attack: 'attacks_in_play', serve: 'serves_in_play' }
const STAT_OF = { attack: null, ace: 'aces', block: 'blocks' }
const MAX_SUBS = 6
const MAX_TIMEOUTS = 2
const CARDS = { yellow: 'giallo', red: 'rosso', expulsion: 'espulsione', disqualification: 'squalifica' }
const TIMEOUT_CALLERS = new Set(['coach', 'player', 'them'])
const ZONES = [1, 2, 3, 4, 5, 6]
const OUR_ATTACKS = new Set(['point_us:attack', 'point_them:attack_error', 'point_them:blocked', 'rally:attack'])
const OUR_SERVES = new Set(['point_us:ace', 'point_them:serve_error', 'rally:serve'])
const THEIR_ATTACK = 'point_them:opp_point'
const ARROW_RANGE = [-0.2, 1.2]
const FIELD_ROLES = 'PSCO' // chi può stare in campo oltre al libero (l'allenatore, A, no)

export class ScoutError extends Error {}
const fail = (msg) => {
  throw new ScoutError(msg)
}

export function zoneOf(x, y) {
  const col = Math.min(2, Math.max(0, Math.floor(Math.min(Math.max(x, 0), 0.999) * 3)))
  y = Math.min(Math.max(y, 0), 1)
  if (y >= 0.5) {
    const front = y < 0.5 + 1 / 6
    return front ? [4, 3, 2][col] : [5, 6, 1][col]
  }
  const front = y > 0.5 - 1 / 6
  return front ? [2, 3, 4][col] : [1, 6, 5][col]
}

const rotate = (court) => [...court.slice(1), court[0]]
const setTarget = (n) => (n === 5 ? 15 : 25)
const setOver = (n, us, them) => Math.max(us, them) >= setTarget(n) && Math.abs(us - them) >= 2
const bump = (obj, key, by = 1) => (obj[key] = (obj[key] || 0) + by)
const sum = (obj) => Object.values(obj).reduce((a, b) => a + b, 0)

export function replay(events) {
  const sets = [[0, 0]]
  const lineups = {}
  let court = []
  let libero = []
  let positions = false
  let serving = null
  const rallies = []
  let oppCourt = []
  let oppPositions = false
  let serveMarked = false
  let autoServes = 0
  const stats = {}
  let finished = false
  const subs = {}
  const timeouts = {}
  const oppTimeouts = {}
  let coachTimeouts = 0
  const breakdown = [{ us: {}, them: {} }]

  const st = (pid) =>
    (stats[pid] ||= {
      points: 0, aces: 0, blocks: 0, serve_errors: 0, attack_errors: 0, other_errors: 0, blocked: 0,
      attacks_in_play: 0, serves_in_play: 0, yellow_card: false, red_card: false, extra: {}, sets: new Set(), started: new Set(),
    })

  function score(side) {
    serveMarked = false
    const setNo = sets.length
    rallies.push({ set: setNo, court: positions ? [...court] : null, won: side === 0, serving })
    if (positions && serving) {
      if (side === 0 && serving === 'them') court = rotate(court)
      if (side === 1 && serving === 'us' && oppPositions && oppCourt.length === 6) oppCourt = rotate(oppCourt)
      serving = side === 0 ? 'us' : 'them'
    }
    sets[sets.length - 1][side] += 1
    const [us, them] = sets[sets.length - 1]
    if (setOver(setNo, us, them)) {
      const won = sets.filter(([a, b]) => a > b).length
      if (won === 3 || sets.length - won === 3) finished = true
      else {
        sets.push([0, 0])
        breakdown.push({ us: {}, them: {} })
        court = []
        libero = []
        positions = false
        serving = null
        if (oppPositions) oppPositions = false
      }
    }
  }

  for (const e of events) {
    const setNo = sets.length
    if (e.kind === 'lineup') {
      const l = e.players || {}
      court = [...(l.court || [])]
      libero = [...(l.libero || [])]
      positions = !!l.positions
      serving = positions ? l.serve : null
      lineups[setNo] = { court: [...court], libero: [...libero], positions, serve: serving }
      for (const pid of court) st(pid).started.add(setNo)
      for (const pid of [...court, ...libero]) st(pid).sets.add(setNo)
    } else if (e.kind === 'sub') {
      court = court.map((pid) => (pid === e.player_out_id ? e.player_id : pid))
      st(e.player_id).sets.add(setNo)
      bump(subs, setNo)
    } else if (e.kind === 'opp_lineup') {
      oppCourt = [...((e.players || {}).numbers || [])]
      oppPositions = !!(e.players || {}).positions
    } else if (e.kind === 'reception' || e.kind === 'defense') {
      const s = st(e.player_id)
      s.sets.add(setNo)
      bump(s.extra, `${e.kind === 'reception' ? 'rec' : 'def'}_${Q_KEY[e.quality]}`)
    } else if (e.kind === 'timeout') {
      if (e.detail === 'them') bump(oppTimeouts, setNo)
      else {
        bump(timeouts, setNo)
        if ((e.detail || 'coach') === 'coach') coachTimeouts += 1
      }
    } else if (e.kind === 'card') {
      const card = e.detail || 'yellow'
      const s = st(e.player_id)
      s.sets.add(setNo)
      if (card !== 'red') s.yellow_card = true
      if (card !== 'yellow') s.red_card = true
      if (card === 'red') {
        bump(breakdown[breakdown.length - 1].them, 'penalty')
        score(1)
      }
    } else if (e.kind === 'rally') {
      const s = st(e.player_id)
      s.sets.add(setNo)
      s[RALLY[e.detail]] += 1
      if (e.quality) bump(s.extra, `${e.detail === 'attack' ? 'att' : 'srv'}_${Q_KEY[e.quality]}`)
      if (e.detail === 'serve') serveMarked = true
    } else if (e.kind === 'point_us' || e.kind === 'point_them') {
      if (positions && serving === 'us' && court.length && !serveMarked && !['ace', 'serve_error'].includes(e.detail)) {
        st(court[0]).serves_in_play += 1
        autoServes += 1
      }
      if (e.player_id) {
        const s = st(e.player_id)
        s.sets.add(setNo)
        if (e.kind === 'point_us' && e.detail in STAT_OF) {
          s.points += 1
          if (STAT_OF[e.detail]) s[STAT_OF[e.detail]] += 1
        } else if (e.detail === 'serve_error') s.serve_errors += 1
        else if (e.detail === 'attack_error') s.attack_errors += 1
        else if (e.detail === 'other_error') s.other_errors += 1
        else if (e.detail === 'blocked') s.blocked += 1
        else if (e.detail === 'rec_error') bump(s.extra, 'rec_err')
        else if (e.detail === 'def_error') bump(s.extra, 'def_err')
      }
      bump(breakdown[breakdown.length - 1][e.kind === 'point_us' ? 'us' : 'them'], e.detail || 'unknown')
      score(e.kind === 'point_us' ? 0 : 1)
    }
  }

  const current = sets.length
  const doneSets = finished ? sets : sets.slice(0, -1)
  return {
    sets, completed: doneSets, current_set: current,
    sets_won: doneSets.filter(([a, b]) => a > b).length,
    sets_lost: doneSets.filter(([a, b]) => a < b).length,
    finished, court, libero,
    has_lineup: current in lineups,
    positions, serving,
    server: positions && serving === 'us' && court.length ? court[0] : null,
    rallies, auto_serves: autoServes, serve_marked: serveMarked,
    opp_court: oppCourt, opp_positions: oppPositions,
    opp_server: oppPositions && serving === 'them' && oppCourt.length === 6 ? oppCourt[0] : null,
    lineups, stats,
    subs: sum(subs), timeouts: coachTimeouts,
    set_subs: subs[current] || 0, set_timeouts: timeouts[current] || 0, set_opp_timeouts: oppTimeouts[current] || 0,
    breakdown, opp_timeouts: sum(oppTimeouts), team_timeouts: sum(timeouts),
  }
}

// Controlla un'azione come fa il server e restituisce l'evento da aggiungere (lancia ScoutError con il motivo).
// roster: {id: {role}} dei giocatori che si possono usare.
export function makeEvent(events, data, roster, cid, flags = {}) {
  data = { ...data }
  if (flags.court === false) delete data.with_court // campetto spento dall'admin
  if (flags.positions === false) delete data.positions // posizioni spente: formazione semplice
  const state = replay(events)
  if (state.finished) fail('La partita è finita: per correggere usa Annulla')
  const kind = data.kind
  const ev = {
    id: `local-${cid}`, local: true, set_no: state.current_set, kind, detail: null, player_id: null, player_out_id: null,
    players: null, quality: null, opp_number: null, fx: null, fy: null, tx: null, ty: null, from_zone: null, to_zone: null,
  }
  const player = (key = 'player_id', required = true) => {
    const pid = data[key]
    if (pid === null || pid === undefined || pid === '') {
      if (required) fail('Scegli il giocatore')
      return null
    }
    if (!roster[Number(pid)]) fail('Giocatore inesistente')
    return Number(pid)
  }
  if (kind === 'lineup') {
    if (state.has_lineup && state.sets[state.sets.length - 1][0] + state.sets[state.sets.length - 1][1] > 0)
      fail('Set già iniziato: per cambiare qualcuno usa Cambio')
    const court = (data.court || []).map(Number)
    const libero = (data.libero || []).map(Number)
    if (court.length < 1 || court.length > 6 || new Set(court).size !== court.length) fail('Scegli fino a 6 giocatori in campo')
    if (libero.length > 2 || libero.some((x) => court.includes(x))) fail('Libero non valido')
    for (const pid of [...court, ...libero]) if (!roster[pid]) fail('Giocatore inesistente')
    if ([...court, ...libero].some((pid) => !(FIELD_ROLES + 'L').includes(roster[pid].role))) fail("L'allenatore non va in campo")
    const lineup = { court, libero }
    if (data.positions) {
      if (court.length !== 6) fail('Per le posizioni servono 6 giocatori in campo')
      if (!['us', 'them'].includes(data.serve)) fail('Chi batte per primo nel set?')
      lineup.positions = true
      lineup.serve = data.serve
    }
    ev.players = lineup
  } else if (kind === 'opp_lineup') {
    const numbers = (data.numbers || []).map(Number)
    if (numbers.some(Number.isNaN)) fail('Numeri non validi')
    if (numbers.length > 6 || new Set(numbers).size !== numbers.length || numbers.some((n) => n < 0 || n > 99)) fail('Fino a 6 numeri diversi, da 0 a 99')
    const lineup = { numbers }
    if (data.positions) {
      if (numbers.length !== 6) fail('Per le posizioni servono i 6 numeri, da P1 a P6')
      lineup.positions = true
    }
    ev.players = lineup
  } else {
    if (!state.has_lineup && !(kind === 'card' && (data.detail || 'yellow') !== 'red'))
      fail(`Prima indica chi parte in campo nel set ${state.current_set}`)
    if (kind === 'timeout') {
      const caller = data.detail || 'coach'
      if (!TIMEOUT_CALLERS.has(caller)) fail('Chi ha chiamato il timeout?')
      ev.detail = caller
      const used = caller === 'them' ? state.set_opp_timeouts : state.set_timeouts
      if (used >= MAX_TIMEOUTS) fail(`${caller === 'them' ? 'Gli avversari hanno' : 'Abbiamo'} già chiamato ${MAX_TIMEOUTS} timeout in questo set`)
      if (caller === 'player') ev.player_id = player()
    } else if (kind === 'sub') {
      if (state.set_subs >= MAX_SUBS) fail(`Già fatti ${MAX_SUBS} cambi in questo set`)
      ev.player_id = player()
      ev.player_out_id = player('player_out_id')
      if (roster[ev.player_id].role === 'A') fail("L'allenatore non va in campo")
      if (!state.court.includes(ev.player_out_id)) fail('Chi esce deve essere in campo')
      if (state.court.includes(ev.player_id) || state.libero.includes(ev.player_id)) fail('Chi entra è già in campo')
    } else if (kind === 'rally') {
      ev.detail = data.detail
      if (!(ev.detail in RALLY)) fail('Azione non valida')
      ev.player_id = player()
      if (data.quality) {
        if (!RALLY_QUALITY[ev.detail].has(data.quality)) fail('Qualità non valida')
        ev.quality = data.quality
      }
    } else if (kind === 'reception' || kind === 'defense') {
      ev.player_id = player()
      if (!QUALITY.has(data.quality)) fail('Qualità non valida: ++, + o -')
      ev.quality = data.quality
    } else if (kind === 'card') {
      ev.detail = data.detail || 'yellow'
      if (!(ev.detail in CARDS)) fail('Tipo di cartellino non valido')
      ev.player_id = player()
    } else if (kind === 'point_us' || kind === 'point_them') {
      const detail = data.detail || 'unknown'
      if (!(kind === 'point_us' ? POINT_US : POINT_THEM).has(detail)) fail('Tipo di punto non valido')
      ev.detail = detail
      let d = data
      if (['ace', 'serve_error'].includes(detail) && (d.player_id === null || d.player_id === undefined || d.player_id === '') && state.server)
        d = { ...d, player_id: state.server }
      const pid = d.player_id
      if (pid === null || pid === undefined || pid === '') {
        if (PLAYER_NEEDED.has(detail)) fail('Scegli il giocatore')
      } else {
        if (!roster[Number(pid)]) fail('Giocatore inesistente')
        ev.player_id = Number(pid)
      }
      if (kind === 'point_us' && detail === 'opp_error') ev.player_id = null
      if (kind === 'point_them' && detail === 'opp_point') ev.player_id = null
      if (detail === 'rec_error' && (data.opp_number === null || data.opp_number === undefined || data.opp_number === '') && state.opp_server !== null)
        ev.opp_number = state.opp_server
    } else fail('Azione sconosciuta')
    zones(ev, data, kind)
  }
  return ev
}

function zones(ev, data, kind) {
  if (!data.with_court) return
  const pair = `${kind}:${ev.detail}`
  if (!OUR_ATTACKS.has(pair) && !OUR_SERVES.has(pair) && pair !== THEIR_ATTACK) return
  if (data.arrow) {
    const c = ['fx', 'fy', 'tx', 'ty'].map((k) => Number(data.arrow[k]))
    if (c.some(Number.isNaN)) fail('Freccia non valida')
    if (c.some((v) => v < ARROW_RANGE[0] || v > ARROW_RANGE[1])) fail('Freccia fuori dal campetto')
    ;[ev.fx, ev.fy, ev.tx, ev.ty] = c.map((v) => Math.round(v * 1000) / 1000)
    ev.from_zone = zoneOf(ev.fx, ev.fy)
    ev.to_zone = zoneOf(ev.tx, ev.ty)
  } else {
    for (const key of ['from_zone', 'to_zone']) {
      const v = data[key]
      if (v === null || v === undefined || v === '') continue
      if (!ZONES.includes(Number(v))) fail('Zona del campo non valida')
      ev[key] = Number(v)
    }
  }
  if (pair === THEIR_ATTACK && data.opp_number !== null && data.opp_number !== undefined && data.opp_number !== '') {
    const n = Number(data.opp_number)
    if (!(n >= 0 && n <= 99)) fail("Numero dell'avversario non valido")
    ev.opp_number = n
  }
}

const POINT_LABELS = {
  attack: 'attacco', ace: 'ace', block: 'muro', opp_error: 'errore loro', unknown: '', serve_error: 'errore in battuta',
  attack_error: 'errore in attacco', other_error: 'errore nostro', blocked: 'murata presa', rec_error: 'ace loro (ricezione)',
  def_error: 'difesa mancata', opp_point: '',
}

export function describe(e, names) {
  const who = names[e.player_id] || ''
  const p = e.players || {}
  if (e.kind === 'lineup')
    return p.positions ? `Set ${e.set_no}: formazione con posizioni, ${p.serve === 'us' ? 'battiamo noi' : 'battono loro'}` : `Set ${e.set_no}: formazione iniziale`
  if (e.kind === 'opp_lineup') {
    const nums = p.numbers || []
    if (p.positions) return 'Formazione loro: ' + nums.map((n, i) => `P${i + 1} n.${n}`).join(', ')
    return `Formazione loro: ${nums.join(', ') || 'tolta'}`
  }
  if (e.kind === 'sub') return `Cambio: entra ${who}, esce ${names[e.player_out_id] || ''}`
  if (e.kind === 'timeout') {
    if (e.detail === 'them') return 'Timeout avversari'
    return e.detail === 'player' ? `Timeout nostro · ${who || 'capitano'}` : 'Timeout nostro · allenatore'
  }
  const q = { '++': ' ++', '+': ' +', '-': ' −', cov: ' coperto' }[e.quality || ''] || ''
  if (e.kind === 'rally') return `${e.detail === 'attack' ? 'Attacco' : 'Battuta'} in campo${q} · ${who}`
  if (e.kind === 'reception') return `Ricezione${q} · ${who}`
  if (e.kind === 'defense') return `Difesa${q} · ${who}`
  if (e.kind === 'card') {
    const card = CARDS[e.detail || 'yellow']
    return `${card[0].toUpperCase()}${card.slice(1)} a ${who}${e.detail === 'red' ? ' (punto agli avversari)' : ''}`
  }
  const side = e.kind === 'point_us' ? 'Punto noi' : 'Punto loro'
  const w = e.opp_number !== null && e.opp_number !== undefined ? `n. ${e.opp_number}` : who
  let extra = [POINT_LABELS[e.detail] || '', w].filter(Boolean).join(' · ')
  if (e.from_zone && e.to_zone) extra += ` · da ${e.from_zone} a ${e.to_zone}`
  return `${side}${extra ? ' · ' + extra : ''}`
}

const BLANK = {
  points: 0, aces: 0, blocks: 0, serve_errors: 0, attack_errors: 0, blocked: 0, other_errors: 0,
  attacks_in_play: 0, serves_in_play: 0, yellow_card: false, red_card: false,
}

// Lo stato che la schermata usa, costruito sul telefono (stessa forma di quello che manda il server).
// pack: copia della partita (match, players, options, court_enabled, coach, report_url, other_scorer)
export function buildView(pack, events) {
  const state = replay(events)
  const base = pack.players || []
  const names = Object.fromEntries(base.map((p) => [p.id, p.name]))
  const roster = base.filter((p) => (p.active && !p.absent) || state.stats[p.id])
  const lastLineup = [...events].reverse().find((e) => e.kind === 'lineup')?.players
  let suggested
  if (lastLineup) {
    const first = lastLineup.serve
    suggested = {
      court: state.court.length ? state.court : lastLineup.court, libero: lastLineup.libero || [],
      positions: !!lastLineup.positions, serve: { us: 'them', them: 'us' }[first] ?? null,
    }
  } else {
    const starters = roster.filter((p) => p.usage === 'titolare' && p.role !== 'A')
    suggested = { court: starters.filter((p) => p.role !== 'L').slice(0, 6).map((p) => p.id), libero: starters.filter((p) => p.role === 'L').slice(0, 1).map((p) => p.id) }
  }
  const players = roster.map((p) => {
    const s = state.stats[p.id]
    return { ...p, stat: s ? Object.fromEntries(Object.keys(BLANK).map((k) => [k, s[k]])) : { ...BLANK }, sets_played: s ? s.sets.size : 0 }
  })
  const us = state.sets.reduce((a, [x]) => a + x, 0)
  const them = state.sets.reduce((a, [, y]) => a + y, 0)
  return {
    match: pack.match, players,
    sets: state.sets, current_set: state.current_set, sets_won: state.sets_won, sets_lost: state.sets_lost, finished: state.finished,
    court: state.court, libero: state.libero, has_lineup: state.has_lineup, positions: state.positions, serving: state.serving,
    server: state.server, serve_marked: state.serve_marked, opp_court: state.opp_court, opp_positions: state.opp_positions,
    opp_server: state.opp_server,
    options: pack.options, court_enabled: pack.court_enabled, suggested_lineup: suggested,
    totals: { us, them },
    set_subs: state.set_subs, set_timeouts: state.set_timeouts, set_opp_timeouts: state.set_opp_timeouts,
    subs: state.subs, timeouts: state.timeouts, coach: pack.coach,
    log: events.slice(-8).reverse().map((e) => ({ id: e.id, text: describe(e, names) + (e.local ? ' · da inviare' : '') })),
    other_scorer: pack.other_scorer || null, report_url: pack.report_url || null,
  }
}
