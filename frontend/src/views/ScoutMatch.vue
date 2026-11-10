<template>
  <div class="page scout">
    <div class="row between top">
      <router-link to="/scout" class="muted small">← Scout</router-link>
      <div class="row top-right">
        <a v-if="s?.report_url" :href="s.report_url" target="_blank" rel="noopener" class="btn btn-yellow btn-small">📄 PDF</a>
        <span class="sync small" :class="{ busy: pending > 0 }">{{ pending > 0 ? 'Salvo…' : 'Salvato' }}</span>
      </div>
    </div>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="!s" class="empty">{{ error ? '' : 'Caricamento…' }}</div>

    <template v-else>
      <div v-if="s.other_scorer" class="warn small">
        Anche <b>{{ s.other_scorer }}</b> sta scoutando questa partita. Potete passarvi lo scout quando volete (si riparte da dove era arrivato l'altro), ma non segnate lo stesso punto in due.
      </div>

      <div class="layout">
        <div class="main">
          <!-- Tabellone -->
          <section class="board card">
            <div class="row between small muted">
              <span>{{ s.finished ? 'Finale' : `Set ${s.current_set}` }}</span>
              <span>Set {{ s.sets_won }}-{{ s.sets_lost }}</span>
            </div>
            <div class="score">
              <div class="side">
                <div class="team">{{ teamName }}</div>
                <div class="big-num">{{ current[0] }}</div>
              </div>
              <div class="colon">:</div>
              <div class="side">
                <div class="team">{{ s.match.opponent.name }}</div>
                <div class="big-num">{{ current[1] }}</div>
              </div>
            </div>
            <div v-if="!s.finished && s.has_lineup" class="counters small muted">
              <span>Timeout noi {{ s.set_timeouts }}/2 · loro {{ s.set_opp_timeouts }}/2</span><span>Cambi {{ s.set_subs }}/6</span>
            </div>
            <div class="chips">
              <span v-for="(set, i) in s.sets" :key="i" class="chip"
                :class="{ live: !s.finished && i === s.sets.length - 1, w: isDone(i) && set[0] > set[1], l: isDone(i) && set[0] < set[1] }">
                {{ set[0] }}-{{ set[1] }}
              </span>
            </div>
          </section>

          <div v-if="s.finished" class="card done">
            <b>Partita finita {{ s.sets_won }}-{{ s.sets_lost }}.</b>
            <p class="small muted">Lo scout è completo. Se hai sbagliato qualcosa usa Annulla; poi l'admin controlla e chiude la giornata.</p>
            <a v-if="s.report_url" :href="s.report_url" target="_blank" rel="noopener" class="btn btn-light btn-block" style="margin-bottom: 8px">📄 Scarica il PDF con le statistiche</a>
            <router-link v-if="store.user.is_admin" :to="`/admin/partite/${id}`" class="btn btn-yellow btn-block">Vai al referto e chiudi la giornata</router-link>
          </div>

          <!-- Formazione a inizio set -->
          <section v-else-if="!s.has_lineup" class="card">
            <h2 class="tight">Chi parte in campo nel set {{ s.current_set }}?</h2>
            <p class="small muted">Tocca i 6 giocatori in campo e il libero. Ho già proposto la formazione {{ s.current_set > 1 ? 'del set prima' : 'dei titolari' }}.</p>
            <div class="tiles">
              <button v-for="p in fieldPlayers" :key="p.id" type="button" class="tile"
                :class="{ on: lineup.court.includes(p.id) }" @click="toggleCourt(p.id)">
                <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span><span class="rl">{{ ROLES[p.role] }}</span>
              </button>
            </div>
            <template v-if="liberos.length">
              <div class="small muted label">Libero</div>
              <div class="tiles">
                <button v-for="p in liberos" :key="p.id" type="button" class="tile lib"
                  :class="{ on: lineup.libero.includes(p.id) }" @click="toggleLibero(p.id)">
                  <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span><span class="rl">Libero</span>
                </button>
              </div>
            </template>
            <button class="btn-block big-btn" :disabled="!lineupReady" @click="startSet">
              {{ lineupReady ? `Inizia il set ${s.current_set}` : `Scegli ancora ${needed - lineup.court.length}` }}
            </button>
          </section>

          <!-- Punto per punto -->
          <template v-else>
            <div class="point-btns">
              <button class="pt us" @click="open('us')">+1 {{ teamShort }}</button>
              <button class="pt them" @click="open('them')">+1 Loro</button>
            </div>
            <!-- azioni senza punto: servono per contare i tentativi e calcolare l'efficienza -->
            <div class="rally-btns">
              <button class="btn-light" @click="openRally('attack')">🏐 Attacco in campo</button>
              <button class="btn-light" @click="openRally('serve')">🎯 Battuta in campo</button>
            </div>

            <section class="card">
              <div class="actions-row">
                  <button class="btn-light btn-small" :disabled="s.set_timeouts >= 2 && s.set_opp_timeouts >= 2" @click="open('timeout')">⏱ Timeout</button>
                  <button class="btn-light btn-small" :disabled="s.set_subs >= 6" @click="open('sub')">⇄ Cambio</button>
                  <button class="btn-light btn-small" @click="open('card')">🟨🟥 Cartellino</button>
              </div>
              <b>In campo</b>
              <div class="court">
                <div v-for="p in onCourt" :key="p.id" class="court-p">
                  <span class="n">{{ p.number ?? '–' }}</span>
                  <span class="nm">{{ p.name }}</span>
                  <span class="pts">{{ p.stat.points }} pt</span>
                </div>
              </div>
              <div v-if="liberoOnCourt.length" class="small muted">Libero: {{ liberoOnCourt.map((p) => p.name).join(', ') }}</div>
            </section>
          </template>

          <button class="btn-light btn-block undo" :disabled="!s.log.length || pending > 0" @click="undo">
            ↶ Annulla{{ s.log.length ? `: ${s.log[0].text}` : '' }}
          </button>
        </div>

        <aside class="side-col">
          <section class="card">
            <b>Ultime azioni</b>
            <ol class="log small">
              <li v-for="e in s.log" :key="e.id">{{ e.text }}</li>
              <li v-if="!s.log.length" class="muted">Ancora niente</li>
            </ol>
          </section>
          <section class="card">
            <b>Tabellino</b> <span class="small muted">· scorri di lato per tutte le colonne</span>
            <div class="table-wrap">
            <table class="small">
              <thead>
                <tr class="groups">
                  <th /><th />
                  <th v-for="g in STAT_GROUPS" :key="g.label" :colspan="g.cols.length" class="grp">{{ g.label }}</th>
                </tr>
                <tr>
                  <th>Giocatore</th><th class="num calc">Punti</th>
                  <template v-for="g in STAT_GROUPS" :key="g.label">
                    <th v-for="(c, i) in g.cols" :key="c.key" class="num" :class="{ calc: c.sum, first: i === 0 }" :title="c.label">{{ c.short }}</th>
                  </template>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in statRows" :key="p.id">
                  <td>{{ p.name }}<span v-if="p.stat.yellow_card"> 🟨</span><span v-if="p.stat.red_card"> 🟥</span></td>
                  <td class="num calc">{{ p.stat.points }}</td>
                  <template v-for="g in STAT_GROUPS" :key="g.label">
                    <td v-for="(c, i) in g.cols" :key="c.key" class="num" :class="{ calc: c.sum, first: i === 0, bad: c.bad && p.row[c.key] }">{{ cellValue(p.row, c) }}</td>
                  </template>
                </tr>
              </tbody>
            </table>
            </div>
            <div class="small team-line">
              <span>Squadra: fatti <b>{{ s.totals.us }}</b> · subiti <b>{{ s.totals.them }}</b></span>
              <span>{{ s.coach ? `Coach ${s.coach}` : 'Allenatore' }}: timeout <b>{{ s.timeouts }}</b> · cambi <b>{{ s.subs }}</b></span>
            </div>
          </section>
        </aside>
      </div>
    </template>

    <!-- Scelta rapida dopo un tocco -->
    <div v-if="sheet" class="overlay" @click.self="sheet = null">
      <div class="sheet">
        <template v-if="sheet === 'us'">
          <h2 class="tight">Punto {{ teamShort }}: come?</h2>
          <div class="seg">
            <button v-for="(l, k) in US_ACTIONS" :key="k" :class="{ on: action === k }" @click="action = k">{{ l }}</button>
          </div>
          <p class="small muted">Tocca chi ha fatto {{ US_ACTIONS[action].toLowerCase() }}:</p>
          <div class="tiles">
            <button v-for="p in onCourtNoLibero" :key="p.id" class="tile" @click="point('point_us', action, p.id)">
              <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
          <div class="row wrap end">
            <button class="btn-light" @click="point('point_us', 'opp_error')">Errore loro</button>
            <button class="btn-light" @click="point('point_us', 'unknown')">Non so</button>
          </div>
        </template>

        <template v-else-if="sheet === 'them'">
          <h2 class="tight">Punto loro: come?</h2>
          <button class="btn-block big-btn them-bg" @click="point('point_them', 'opp_point')">Punto loro (attacco, ace…)</button>
          <p class="small muted">Se ci hanno murato scegli <b>Murata presa</b> e chi ha attaccato.</p>
          <div class="seg">
            <button v-for="(l, k) in THEM_ERRORS" :key="k" :class="{ on: action === k }" @click="action = k">{{ l }}</button>
          </div>
          <p class="small muted">Nostro errore: chi l'ha fatto?</p>
          <div class="tiles">
            <button v-for="p in onCourt" :key="p.id" class="tile" @click="point('point_them', action, p.id)">
              <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
          <div class="row wrap end">
            <button v-if="!['serve_error', 'blocked'].includes(action)" class="btn-light" @click="point('point_them', action)">Non so chi</button>
            <button class="btn-light" @click="point('point_them', 'unknown')">Non so</button>
          </div>
        </template>

        <template v-else-if="sheet === 'confirm-end'">
          <h2 class="tight">🏁 Questo punto chiude la partita</h2>
          <p>
            Il {{ s.current_set }}° set finisce <b>{{ endPreview.score }}</b> e
            <b>{{ endPreview.won ? 'vinciamo' : 'perdiamo' }} la partita {{ endPreview.sets }}</b>.
          </p>
          <p class="small muted">Dopo la conferma lo scout è chiuso: si corregge solo con Annulla.</p>
          <button class="btn-block big-btn" :class="endPreview.won ? '' : 'them-bg'" @click="confirmEnd">Sì, chiudi la partita</button>
        </template>

        <template v-else-if="sheet === 'rally'">
          <h2 class="tight">{{ action === 'attack' ? 'Attacco rimasto in campo' : 'Battuta rimasta in campo' }}: di chi?</h2>
          <p class="small muted">
            Non cambia il punteggio: serve a sapere quanti {{ action === 'attack' ? 'attacchi' : 'servizi' }} ha fatto ognuno, per l'efficienza nel riepilogo.
            Punti, errori {{ action === 'attack' ? 'e murate prese' : '' }} si segnano già con +1.
          </p>
          <div class="tiles">
            <button v-for="p in onCourtNoLibero" :key="p.id" class="tile" @click="rally(p.id)">
              <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
        </template>

        <template v-else-if="sheet === 'sub'">
          <h2 class="tight">{{ subOut ? `Esce ${nameOf(subOut)}: chi entra?` : 'Cambio: chi esce?' }}</h2>
          <div class="tiles">
            <template v-if="!subOut">
              <button v-for="p in onCourtNoLibero" :key="p.id" class="tile" @click="subOut = p.id">
                <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
              </button>
            </template>
            <template v-else>
              <button v-for="p in bench" :key="p.id" class="tile" @click="doSub(p.id)">
                <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span><span class="rl">{{ ROLES[p.role] }}</span>
              </button>
              <p v-if="!bench.length" class="small muted">Nessuno in panchina</p>
            </template>
          </div>
        </template>

        <template v-else-if="sheet === 'card'">
          <h2 class="tight">Cartellino: quale?</h2>
          <div class="seg cards">
            <button v-for="(c, k) in CARD_TYPES" :key="k" :class="{ on: card === k }" @click="card = k">
              <span>{{ c.icon }}</span>{{ c.label }}
            </button>
          </div>
          <p class="small muted">{{ CARD_TYPES[card].hint }} Tocca a chi:</p>
          <div class="tiles">
            <button v-for="p in s.players" :key="p.id" class="tile" @click="giveCard(p.id)">
              <span class="n">{{ p.role === 'A' ? 'All.' : p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
        </template>

        <template v-else-if="sheet === 'timeout'">
          <h2 class="tight">Timeout: chi l'ha chiamato?</h2>
          <template v-if="!timeoutByPlayer">
            <div class="stack">
              <button class="btn-block big-btn" :disabled="s.set_timeouts >= 2" @click="callTimeout('coach')">
                Il nostro allenatore{{ s.coach ? ` (${s.coach})` : '' }}
              </button>
              <button class="btn-block btn-light" :disabled="s.set_timeouts >= 2" @click="timeoutByPlayer = true">
                Un nostro giocatore (capitano)
              </button>
              <button class="btn-block them-bg" :disabled="s.set_opp_timeouts >= 2" @click="callTimeout('them')">
                Gli avversari
              </button>
            </div>
            <p class="small muted">In questo set: noi {{ s.set_timeouts }}/2, loro {{ s.set_opp_timeouts }}/2. Le scommesse sul coach contano solo i timeout chiamati dall'allenatore.</p>
          </template>
          <div v-else class="tiles">
            <button v-for="p in onCourt" :key="p.id" class="tile" @click="callTimeout('player', p.id)">
              <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
        </template>

        <button class="btn-light btn-block" style="margin-top: 12px" @click="sheet = null">{{ sheet === 'confirm-end' ? 'No, torna indietro' : 'Chiudi' }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { api, ROLES, store } from '../api'
import { attackOf, cellValue, STAT_GROUPS } from '../statColumns'

const props = defineProps({ id: String })
const s = ref(null)
const error = ref('')
const pending = ref(0)
const sheet = ref(null)
const action = ref('attack')
const subOut = ref(null)
const lineup = reactive({ court: [], libero: [] })

const CARD_TYPES = {
  yellow: { icon: '🟨', label: 'Giallo', hint: 'Avvertimento, nessuna penalità.' },
  red: { icon: '🟥', label: 'Rosso', hint: 'Penalità: segno io il punto agli avversari.' },
  expulsion: { icon: '🟨🟥', label: 'Espulsione', hint: 'Giallo e rosso insieme: fuori per il resto del set (poi segna il cambio).' },
  disqualification: { icon: '🟨|🟥', label: 'Squalifica', hint: 'Giallo e rosso separati: fuori per tutta la partita (poi segna il cambio).' },
}
const card = ref('yellow')
const timeoutByPlayer = ref(false)
const US_ACTIONS = { attack: 'Attacco', ace: 'Ace', block: 'Muro' }
const THEM_ERRORS = { serve_error: 'Battuta sbagliata', attack_error: 'Attacco sbagliato', blocked: 'Murata presa', other_error: 'Altro errore' }

const teamName = computed(() => store.rules?.team_name || 'Noi')
const teamShort = computed(() => (teamName.value.length > 10 ? 'Noi' : teamName.value))
const byId = computed(() => Object.fromEntries((s.value?.players || []).map((p) => [p.id, p])))
const nameOf = (id) => byId.value[id]?.name || ''
const current = computed(() => {
  const sets = s.value?.sets || []
  return s.value?.finished ? [s.value.sets_won, s.value.sets_lost] : sets[sets.length - 1] || [0, 0]
})
const isDone = (i) => s.value.finished || i < s.value.sets.length - 1

const fieldPlayers = computed(() => s.value.players.filter((p) => !['L', 'A'].includes(p.role)))
const liberos = computed(() => s.value.players.filter((p) => p.role === 'L'))
const needed = computed(() => Math.min(6, fieldPlayers.value.length))
const lineupReady = computed(() => lineup.court.length === needed.value)
const onCourt = computed(() => (s.value?.court || []).map((id) => byId.value[id]).filter(Boolean))
const onCourtNoLibero = computed(() => onCourt.value)
const liberoOnCourt = computed(() => (s.value?.libero || []).map((id) => byId.value[id]).filter(Boolean))
const bench = computed(() =>
  s.value.players.filter((p) => !['L', 'A'].includes(p.role) && !s.value.court.includes(p.id) && !s.value.libero.includes(p.id)),
)
const statRows = computed(() =>
  [...(s.value?.players || [])]
    .filter((p) => p.role !== 'A' && (p.sets_played || p.stat.points))
    .sort((a, b) => b.stat.points - a.stat.points)
    .map((p) => ({ ...p, row: { ...p.stat, attack: attackOf(p.stat) } })),
)

function apply(data) {
  s.value = data
  if (!data.has_lineup) {
    lineup.court = [...(data.suggested_lineup.court || [])].filter((id) => byId.value[id]?.role !== 'L').slice(0, 6)
    lineup.libero = [...(data.suggested_lineup.libero || [])]
  }
}

// Le richieste partono in fila, nell'ordine dei tocchi.
let queue = Promise.resolve()
function send(path, options) {
  pending.value++
  const run = queue.then(async () => {
    try {
      apply(await api(`/scout/matches/${props.id}${path}`, options))
      error.value = ''
      return true
    } catch (e) {
      error.value = e.message
      return false
    } finally {
      pending.value--
    }
  })
  queue = run
  return run
}
const event = (body) => send('/events', { method: 'POST', body })

function open(kind) {
  sheet.value = kind
  action.value = kind === 'them' ? 'serve_error' : 'attack'
  subOut.value = null
  card.value = 'yellow'
  timeoutByPlayer.value = false
}
function openRally(kind) {
  open('rally')
  action.value = kind
}
function rally(playerId) {
  sheet.value = null
  event({ kind: 'rally', detail: action.value, player_id: playerId })
}
// regole del set come sul server: 25 punti (15 al quinto set) con 2 di scarto
function setOver(setNo, us, them) {
  const target = setNo === 5 ? 15 : 25
  return Math.max(us, them) >= target && Math.abs(us - them) >= 2
}
// il punto (side 0 = noi, 1 = loro) chiuderebbe la partita? Allora prima si chiede conferma
function endingPoint(side) {
  const [us, them] = current.value
  const next = side === 0 ? [us + 1, them] : [us, them + 1]
  if (!setOver(s.value.current_set, ...next)) return null
  const won = s.value.sets_won + (side === 0 ? 1 : 0)
  const lost = s.value.sets_lost + (side === 1 ? 1 : 0)
  if (won < 3 && lost < 3) return null
  return { score: `${next[0]}-${next[1]}`, sets: `${won}-${lost}`, won: won === 3 }
}
const endPreview = ref(null)
let pendingEnd = null
function askEnd(side, body) {
  const preview = endingPoint(side)
  if (!preview) return false
  endPreview.value = preview
  pendingEnd = body
  sheet.value = 'confirm-end'
  return true
}
function confirmEnd() {
  sheet.value = null
  if (pendingEnd) event(pendingEnd)
  pendingEnd = null
}
function point(kind, detail, playerId) {
  const body = { kind, detail, player_id: playerId ?? null }
  if (askEnd(kind === 'point_us' ? 0 : 1, body)) return
  sheet.value = null
  event(body)
}
function doSub(inId) {
  const out = subOut.value
  sheet.value = null
  event({ kind: 'sub', player_id: inId, player_out_id: out })
}
function giveCard(pid) {
  const body = { kind: 'card', detail: card.value, player_id: pid }
  if (card.value === 'red' && askEnd(1, body)) return  // il rosso dà il punto agli avversari
  sheet.value = null
  event(body)
}
function toggleCourt(id) {
  const i = lineup.court.indexOf(id)
  if (i >= 0) lineup.court.splice(i, 1)
  else if (lineup.court.length < 6) lineup.court.push(id)
}
function toggleLibero(id) {
  const i = lineup.libero.indexOf(id)
  if (i >= 0) lineup.libero.splice(i, 1)
  else if (lineup.libero.length < 2) lineup.libero.push(id)
}
function callTimeout(caller, playerId) {
  sheet.value = null
  event({ kind: 'timeout', detail: caller, player_id: playerId ?? null })
}
const startSet = () => event({ kind: 'lineup', court: lineup.court, libero: lineup.libero })
const undo = () => send('/events/last', { method: 'DELETE' })

async function load() {
  try {
    apply(await api(`/scout/matches/${props.id}`))
  } catch (e) {
    error.value = e.message
  }
}

// ogni tanto ricarico, per vedere anche i tocchi di un altro scout
let timer
function refresh() {
  if (pending.value === 0 && !sheet.value && document.visibilityState === 'visible') load()
}
watch(sheet, (v) => document.body.classList.toggle('no-scroll', !!v))
onMounted(() => {
  load()
  timer = setInterval(refresh, 5000)  // più scout sulla stessa partita: si vedono i tocchi dell'altro
  document.addEventListener('visibilitychange', refresh)
})
onUnmounted(() => {
  clearInterval(timer)
  document.removeEventListener('visibilitychange', refresh)
  document.body.classList.remove('no-scroll')
})
</script>

<style scoped>
.scout { max-width: 1100px; }
.top { margin-bottom: 8px; }
.top-right { gap: 10px; align-items: center; }
.sync { color: var(--green); font-weight: 600; }
.sync.busy { color: var(--muted); }
.warn { background: var(--amber-bg); padding: 10px 12px; border-radius: 10px; margin-bottom: 12px; }
.tight { margin: 0 0 6px; }
.label { margin: 12px 0 6px; }

.board { position: sticky; top: calc(56px + env(safe-area-inset-top)); z-index: 5; }
.score { display: flex; align-items: center; justify-content: center; gap: 12px; margin: 4px 0 8px; }
.side { flex: 1; min-width: 0; text-align: center; }
.team { font-size: 0.8rem; color: var(--muted); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.big-num { font-size: 3.2rem; font-weight: 800; line-height: 1; font-variant-numeric: tabular-nums; }
.colon { font-size: 2rem; font-weight: 800; color: var(--muted); }
.counters { display: flex; justify-content: center; gap: 14px; margin-bottom: 6px; font-weight: 600; }
.actions-row { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
.actions-row button { padding: 12px 6px; font-size: 0.95rem; }
.chips { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; }
.chip { padding: 3px 9px; border-radius: 999px; background: var(--line); font-weight: 700; font-size: 0.8rem; font-variant-numeric: tabular-nums; }
.chip.w { background: var(--green-bg); color: var(--green); }
.chip.l { background: var(--red-bg); color: var(--red); }
.chip.live { background: var(--amber-bg); }

.point-btns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 10px; }
.rally-btns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
.rally-btns button { padding: 12px 6px; font-weight: 700; }
.pt { height: 96px; font-size: 1.5rem; font-weight: 800; border-radius: var(--radius); }
.pt.us { background: var(--green); }
.pt.them, .them-bg { background: var(--red); }
.big-btn { padding: 16px; font-size: 1.05rem; margin-top: 12px; }

.court { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 10px 0 8px; }
.court-p { min-width: 0; background: var(--bg); border-radius: 10px; padding: 8px; display: flex; flex-direction: column; align-items: center; }
.court-p .n, .tile .n { font-weight: 800; font-size: 1.15rem; }
.court-p .nm, .tile .nm { font-size: 0.85rem; font-weight: 600; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.court-p .pts { font-size: 0.75rem; color: var(--muted); }

.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); gap: 8px; margin: 8px 0; }
.tile {
  min-width: 0;
  flex-direction: column;
  gap: 2px;
  min-height: 70px;
  padding: 8px 6px;
  background: var(--bg);
  color: var(--text);
  border: 2px solid var(--line);
}
.tile .rl { font-size: 0.7rem; color: var(--muted); font-weight: 500; }
.tile.on { border-color: var(--navy-2); background: var(--navy); color: #fff; }
.tile.on .rl { color: #cfd8ef; }
.tile.lib.on { background: var(--yellow); color: var(--navy); border-color: var(--yellow); }

.seg { display: flex; gap: 6px; margin: 10px 0; flex-wrap: wrap; }
.seg button { flex: 1; background: var(--bg); color: var(--text); border: 2px solid var(--line); padding: 10px 6px; }
.seg button.on { background: var(--navy); color: #fff; border-color: var(--navy); }
.end { justify-content: flex-end; gap: 8px; }
.seg.cards button { display: flex; flex-direction: column; align-items: center; gap: 2px; min-width: 70px; }
.stack .big-btn { margin-top: 0; }
.undo { margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block; }
.done p { margin: 6px 0 10px; }

.log { margin: 8px 0 0; padding-left: 18px; }
.log li { padding: 3px 0; }
.tot td { font-weight: 700; }
.calc { font-weight: 800; background: color-mix(in srgb, var(--line) 45%, transparent); }
.team-line { display: flex; flex-direction: column; gap: 4px; margin-top: 10px; }
.first { border-left: 2px solid var(--line); }
.bad { color: var(--red); font-weight: 700; }
tr.groups th { text-align: left; padding-left: 8px; color: var(--navy-2); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.04em; }
tr.groups th.grp { border-left: 2px solid var(--line); }

.overlay { position: fixed; inset: 0; z-index: 40; background: rgb(0 0 0 / 0.45); display: flex; align-items: flex-end; justify-content: center; }
.sheet {
  width: 100%;
  max-width: 640px;
  max-height: 88vh;
  overflow-y: auto;
  background: var(--card);
  border-radius: 20px 20px 0 0;
  padding: 18px 16px calc(16px + env(safe-area-inset-bottom));
}

/* Tablet e desktop: tabellone e tasti a sinistra, azioni e tabellino a destra */
@media (min-width: 760px) {
  .layout { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: 16px; align-items: start; }
  .side-col { position: sticky; top: calc(70px + env(safe-area-inset-top)); }
  .pt { height: 130px; font-size: 1.9rem; }
  .big-num { font-size: 4rem; }
  .overlay { align-items: center; }
  .sheet { border-radius: 20px; }
  .tiles { grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); }
}
</style>
