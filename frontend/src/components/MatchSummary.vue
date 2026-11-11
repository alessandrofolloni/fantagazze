<template>
  <section class="summary">
    <div class="row between">
      <h2>Riepilogo<span v-if="live" class="small muted"> · in diretta</span></h2>
      <a v-if="reportUrl" :href="reportUrl" target="_blank" rel="noopener" class="btn btn-yellow btn-small">📄 PDF</a>
    </div>

    <!-- squadra -->
    <div class="card team">
      <div v-if="s.points_for != null" class="totals">
        <div><div class="big-n">{{ s.points_for }}</div><div class="small muted">punti fatti</div></div>
        <div><div class="big-n">{{ s.points_against }}</div><div class="small muted">punti subiti</div></div>
        <div><div class="big-n">{{ errors }}</div><div class="small muted">nostri errori</div></div>
      </div>
      <div v-if="s.how_us.length || s.how_them.length" class="how">
        <div>
          <div class="small muted head">I nostri punti</div>
          <div v-for="h in s.how_us" :key="h.label" class="row between small"><span>{{ h.label }}</span><b>{{ h.count }}</b></div>
        </div>
        <div>
          <div class="small muted head">I loro punti</div>
          <div v-for="h in s.how_them" :key="h.label" class="row between small"><span>{{ h.label }}</span><b>{{ h.count }}</b></div>
        </div>
      </div>
      <div v-if="extra" class="small muted extra">{{ extra }}</div>
    </div>

    <!-- tabellino per fondamentale: tutto insieme (scorre di lato) o un fondamentale alla volta -->
    <div class="tabs cols">
      <button v-for="v in VIEWS" :key="v.key" :class="{ active: view === v.key }" @click="view = v.key">{{ v.label }}</button>
    </div>
    <div class="card">
      <div class="table-wrap">
      <table>
        <thead>
          <tr class="groups">
            <th />
            <th v-for="g in visibleGroups" :key="g.label" :colspan="g.cols.length" :class="{ grp: g.label }">{{ g.label }}</th>
          </tr>
          <tr>
            <th>Giocatore</th>
            <template v-for="g in visibleGroups" :key="g.label">
              <th v-for="(c, i) in g.cols" :key="c.key" class="num" :class="{ calc: CALC.includes(c.key), first: i === 0 && g.label }" :title="c.label">{{ c.short }}</th>
            </template>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in s.players" :key="p.player_id">
            <td>
              {{ p.name }}
              <span v-if="p.yellow_card" title="Cartellino giallo">🟨</span><span v-if="p.red_card" title="Cartellino rosso">🟥</span>
            </td>
            <template v-for="g in visibleGroups" :key="g.label">
              <td v-for="(c, i) in g.cols" :key="c.key" class="num"
                :class="{ calc: CALC.includes(c.key), first: i === 0 && g.label, bad: (BAD.includes(c.key) && p[c.key]) || p.flags?.[c.key] }">
                {{ cell(c.key, p[c.key]) }}
              </td>
            </template>
          </tr>
          <tr class="tot">
            <td>Totale</td>
            <template v-for="g in visibleGroups" :key="g.label">
              <td v-for="(c, i) in g.cols" :key="c.key" class="num" :class="{ first: i === 0 && g.label }">
                {{ c.key === 'sets_played' ? '' : cell(c.key, s.totals[c.key]) }}
              </td>
            </template>
          </tr>
        </tbody>
      </table>
      </div>
    </div>
    <p class="small muted legend">
      Punti = attacchi punto + ace + muri. <b>Tot</b> = somma delle azioni del fondamentale.
      Eff. attacco = (punto − errore − murato) ÷ Tot.
    </p>
    <p class="small muted legend">
      <span class="bad">In rosso</span> gli errori, l'efficienza sotto il {{ eff.min }}% e la % punto in attacco sotto
      {{ Object.entries(eff.kill_min || {}).map(([k, v]) => `${v}% (${k.toLowerCase()})`).join(', ') }}.
      <template v-if="s.scouted && !eff.attack">
        Non sono stati segnati attacchi «in campo»: l'efficienza risulta più alta del vero.
      </template>
    </p>

    <!-- rotazioni: solo se lo scout ha segnato le posizioni -->
    <template v-if="s.rotations?.length">
      <h2>Rotazioni</h2>
      <div class="card">
        <table>
          <thead>
            <tr><th>Palleggiatore in</th><th class="num">Fatti</th><th class="num">Subiti</th><th class="num" title="Punti fatti quando battevano loro">Cambio palla</th></tr>
          </thead>
          <tbody>
            <tr v-for="r in s.rotations" :key="r.pos">
              <td><b>{{ r.pos }}</b></td><td class="num">{{ r.won }}</td><td class="num">{{ r.lost }}</td>
              <td class="num">{{ r.sideout }}/{{ r.receive }}<span v-if="r.sideout_pct != null" class="muted"> · {{ r.sideout_pct }}%</span></td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <!-- direzioni (campetto): attacchi e battute, filtrabili per fondamentale, giocatore ed esito -->
    <template v-if="s.arrows?.length">
      <h2>Direzioni</h2>
      <div class="card">
        <div class="tabs fund">
          <button v-for="f in FUNDS" :key="f.key" :class="{ active: arrowFund === f.key }" :disabled="!countFund(f.key)"
            @click="arrowFund = f.key; arrowPlayer = ''">{{ f.label }} ({{ countFund(f.key) }})</button>
        </div>
        <select v-model="arrowPlayer" class="who">
          <option value="">Tutti ({{ fundArrows.length }})</option>
          <option v-for="p in arrowPlayers" :key="p.id" :value="p.id">{{ p.name }} ({{ p.count }})</option>
        </select>
        <CourtMap :arrows="shownArrows" top-label="Loro" bottom-label="Noi" />
        <div class="legend-row small">
          <button v-for="k in outcomesHere" :key="k" class="out-chip" :class="{ off: hidden.includes(k) }" @click="toggleOutcome(k)">
            <i :style="{ background: COLORS[k] }" />{{ OUTCOME[k] }} {{ fundArrows.filter((a) => a.outcome === k).length }}
          </button>
        </div>
        <p class="small muted">Tocca un esito per nasconderlo o mostrarlo.</p>
      </div>
    </template>

    <!-- avversari: a parte, anche nel PDF -->
    <template v-if="s.opponents">
      <div class="row between">
        <h2>Avversari</h2>
        <a v-if="s.opp_report_url" :href="s.opp_report_url" target="_blank" rel="noopener" class="btn btn-light btn-small">📄 PDF avversari</a>
      </div>
      <div class="card">
        <div v-if="s.opponents.by_number.length" class="small">
          <span class="muted">Punti per numero:</span>
          {{ s.opponents.by_number.map((r) => `n. ${r.number} ${r.points}`).join(' · ') }}
        </div>
        <template v-if="s.opponents.arrows.length">
          <select v-model="oppNumber" class="who">
            <option value="">Tutti ({{ s.opponents.arrows.length }})</option>
            <option v-for="n in oppNumbers" :key="n" :value="n">n. {{ n }}</option>
          </select>
          <CourtMap :arrows="oppArrows" top-label="Noi" bottom-label="Loro" />
        </template>
      </div>
    </template>

    <!-- set per set -->
    <template v-if="s.per_set.length">
      <h2>Set per set</h2>
      <div v-for="set in s.per_set" :key="set.set" class="card set">
        <div class="row between"><b>{{ set.set }}° set</b><b>{{ set.score[0] }}-{{ set.score[1] }}</b></div>
        <div class="small"><span class="muted">Noi:</span> {{ describe(set.us) }}</div>
        <div class="small"><span class="muted">Loro:</span> {{ describe(set.them) }}</div>
      </div>
    </template>
    <p v-if="!s.scouted" class="small muted">Partita refertata a mano: il tabellino c'è tutto; mancano solo il dettaglio set per set e come sono arrivati i punti, che si hanno con lo scout punto per punto.</p>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import CourtMap from './CourtMap.vue'

const props = defineProps({ summary: Object, reportUrl: String, live: Boolean })
const s = computed(() => props.summary)

// vista scelta (tutto o un fondamentale): si ricorda su questo telefono
const KEY = 'fv_summary_view'
const VIEWS = [
  { key: 'all', label: 'Tutto' }, { key: 'Attacco', label: 'Attacco' }, { key: 'Battuta', label: 'Battuta' },
  { key: 'other', label: 'Muro e altro' },
]
function saved() {
  try {
    return localStorage.getItem(KEY) || 'all'
  } catch {
    return 'all'
  }
}
const view = ref(saved())
watch(view, (v) => {
  try {
    localStorage.setItem(KEY, v)
  } catch {
    /* ignora */
  }
})
const BAD = ['serve_errors', 'attack_errors', 'other_errors', 'blocked']
const CALC = ['points', 'attacks', 'serves', 'kill_pct', 'attack_eff']  // calcolate, non segnate
const PERCENT = ['kill_pct', 'attack_eff']
const cell = (key, v) => (v == null ? '–' : PERCENT.includes(key) ? `${String(v).replace('.', ',')}%` : v)
// gruppi dal server: [{label, keys}] + colonne; il primo gruppo (set e punti) si vede sempre
const groups = computed(() => {
  const byKey = Object.fromEntries(s.value.columns.map((c) => [c.key, c]))
  return (s.value.groups || [{ label: '', keys: s.value.columns.map((c) => c.key) }])
    .map((g) => ({ label: g.label, cols: g.keys.map((k) => byKey[k]).filter(Boolean) }))
})
const visibleGroups = computed(() =>
  groups.value.filter((g) => !g.label || view.value === 'all' || g.label === view.value ||
    (view.value === 'other' && ['Muro', 'Altro'].includes(g.label))),
)
const eff = computed(() => s.value.efficiency || {})

const errors = computed(() => {
  const t = s.value.totals
  return (t.serve_errors || 0) + (t.attack_errors || 0) + (t.other_errors || 0)
})
const extra = computed(() => {
  const parts = []
  if (s.value.subs != null) parts.push(`cambi ${s.value.subs}`)
  if (s.value.timeouts != null) parts.push(`timeout nostri ${s.value.timeouts} · loro ${s.value.opp_timeouts}`)
  else if (s.value.coach_timeouts != null) parts.push(`timeout ${s.value.coach_timeouts}`)
  for (const c of s.value.staff_cards) parts.push(`allenatore ${c.name}: ${c.red_card ? '🟥' : '🟨'}`)
  return parts.join(' · ')
})
// colori come nel PDF
const COLORS = { point: '#289646', in_play: '#787878', error: '#c81e1e', blocked: '#e68200' }
const OUTCOME = { point: 'Punto', in_play: 'In campo', error: 'Errore', blocked: 'Murato' }
const FUNDS = [{ key: 'attack', label: 'Attacchi' }, { key: 'serve', label: 'Battute' }]
const countFund = (f) => (s.value.arrows || []).filter((a) => (a.fundamental || 'attack') === f).length
const arrowFund = ref(countFund('attack') ? 'attack' : 'serve')
const arrowPlayer = ref('')
const hidden = ref([])
const toggleOutcome = (k) => (hidden.value = hidden.value.includes(k) ? hidden.value.filter((x) => x !== k) : [...hidden.value, k])
const fundArrows = computed(() => (s.value.arrows || []).filter((a) => (a.fundamental || 'attack') === arrowFund.value))
const outcomesHere = computed(() => Object.keys(OUTCOME).filter((k) => arrowFund.value === 'attack' || k !== 'blocked'))
const arrowPlayers = computed(() => {
  const by = {}
  for (const a of fundArrows.value) (by[a.player_id] ||= { id: a.player_id, name: a.name, count: 0 }).count++
  return Object.values(by).sort((a, b) => b.count - a.count)
})
const shownArrows = computed(() =>
  fundArrows.value.filter((a) => (!arrowPlayer.value || a.player_id === arrowPlayer.value) && !hidden.value.includes(a.outcome))
    .map((a) => ({ ...a, color: COLORS[a.outcome] })),
)
const oppNumber = ref('')
const oppNumbers = computed(() => [...new Set(s.value.opponents.arrows.map((a) => a.number).filter((n) => n != null))].sort((a, b) => a - b))
const oppArrows = computed(() =>
  s.value.opponents.arrows.filter((a) => oppNumber.value === '' || a.number === oppNumber.value)
    .map((a) => ({ ...a, color: '#7a1f2b' })),
)
const describe = (obj) =>
  Object.entries(obj)
    .map(([k, v]) => `${k} ${v}`)
    .join(', ') || '-'
</script>

<style scoped>
.summary h2 { margin: 18px 0 10px; }
.totals { display: grid; grid-template-columns: repeat(3, 1fr); text-align: center; gap: 6px; margin-bottom: 10px; }
.big-n { font-size: 1.6rem; font-weight: 800; font-variant-numeric: tabular-nums; }
.how { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; border-top: 1px solid var(--line); padding-top: 10px; }
.how .head { margin-bottom: 4px; font-weight: 600; }
.how .row { padding: 2px 0; }
.extra { margin-top: 10px; }
.cols { flex-wrap: wrap; }
.cols button { font-size: 0.78rem; padding: 6px 10px; }
.bad { color: var(--red); font-weight: 700; }
.calc { font-weight: 800; background: color-mix(in srgb, var(--line) 45%, transparent); }
.first { border-left: 2px solid var(--line); }
tr.groups th { text-align: left; padding-left: 8px; color: var(--navy-2); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.04em; border-bottom: 0; }
tr.groups th.grp { border-left: 2px solid var(--line); }
.tot td { font-weight: 800; border-top: 2px solid var(--line); }
.legend { margin-top: -4px; }
.set .small { margin-top: 4px; }
.who { margin-bottom: 10px; }
.legend-row { display: flex; flex-wrap: wrap; gap: 12px; justify-content: center; margin-top: 8px; }
.legend-row i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 4px; vertical-align: middle; }
.fund { margin-bottom: 8px; }
.out-chip { background: var(--bg); color: var(--text); border: 1px solid var(--line); border-radius: 999px; padding: 4px 10px; font-size: 0.8rem; display: inline-flex; align-items: center; gap: 6px; }
.out-chip.off { opacity: 0.4; text-decoration: line-through; }
.out-chip i { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
</style>
