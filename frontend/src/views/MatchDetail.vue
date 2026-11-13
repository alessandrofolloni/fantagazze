<template>
  <div class="page">
    <div class="row between">
      <router-link to="/" class="muted small">← Partite</router-link>
      <div v-if="data" class="row shortcuts">
        <router-link v-if="store.user?.can_scout && feature('scout') && m.status === 'locked'" :to="`/scout/${m.id}`" class="btn btn-small">📋 Scout</router-link>
        <router-link v-if="store.user?.is_admin" :to="`/admin/partite/${m.id}`" class="btn btn-light btn-small">Gestisci</router-link>
      </div>
    </div>
    <div v-if="error" class="error" style="margin-top: 10px">{{ error }}</div>
    <div v-if="!data" class="empty">Caricamento…</div>
    <template v-else>
      <div class="head">
        <h1>{{ m.home ? 'vs' : '@' }} {{ m.opponent.name }}</h1>
        <div class="row wrap small muted">
          <span>{{ formatDate(m.starts_at) }}</span>
          <span class="badge" :class="m.status">{{ STATUS_LABEL[m.status] }}</span>
          <span v-if="m.status === 'settled'" class="badge" :class="m.sets_won === 3 ? 'won' : 'lost'">
            {{ m.sets_won === 3 ? 'Vinta' : 'Persa' }} {{ m.sets_won }}-{{ m.sets_lost }}
          </span>
          <span v-else-if="m.status === 'locked' && m.sets_won != null" class="badge pending">
            Live: set {{ m.sets_won }}-{{ m.sets_lost }}
          </span>
        </div>
        <div v-if="m.set_scores?.length" class="sets-line">
          <span v-for="(set, i) in m.set_scores" :key="i" class="badge"
            :class="i < m.sets_won + m.sets_lost ? (set[0] > set[1] ? 'won' : 'lost') : 'pending'">
            {{ i + 1 }}° {{ set[0] }}-{{ set[1] }}
          </span>
        </div>
      </div>

      <p v-if="!feature('bets')" class="small muted">Qui trovi risultato e statistiche della partita.</p>
      <p v-else-if="data.accepting_bets" class="small muted">
        Tocca una scommessa per giocarla. Le puntate si chiudono all'inizio della partita.
      </p>
      <p v-else-if="m.status === 'locked'" class="small muted">
        Scommesse chiuse: ora vedi anche cosa hanno giocato gli altri.
      </p>

      <!-- statistiche della partita: il riepilogo è in fondo, sotto le scommesse, qui le scorciatoie -->
      <div v-if="data.summary" class="card stats-card row">
        <div class="grow">
          <b>📊 Statistiche della partita</b>
          <div class="small muted">{{ isLive ? 'In diretta dallo scout · il PDF è parziale' : 'Tabellino, efficienza e set per set' }}</div>
        </div>
        <a v-if="data.report_url" :href="data.report_url" target="_blank" rel="noopener" class="btn btn-yellow btn-small">📄 PDF</a>
        <button class="btn-light btn-small" @click="toSummary">Vedi ↓</button>
      </div>

      <template v-if="feature('bets')">
      <RecapCard v-if="m.status === 'settled'" :match-id="m.id" />
      <div v-if="notice" class="success">{{ notice }}</div>
      <PredictionCard v-if="data.prediction && (data.accepting_bets || data.prediction.mine || data.prediction.all?.length)"
        :key="m.id" :match-id="m.id" :prediction="data.prediction" :open="data.accepting_bets" />
      <ProposeBox v-if="data.accepting_bets && store.rules?.proposals" :match-id="m.id" @published="onProposed" />

      <!-- con 30 scommesse e più, i filtri aiutano a trovare quella che interessa -->
      <div class="bets">
      <nav v-if="groups.length > 1" class="tabs filters">
        <button :class="{ active: filter === 'all' }" @click="filter = 'all'">Tutte {{ data.options.length }}</button>
        <button v-for="g in groups" :key="g.key" :class="{ active: filter === g.key }" @click="filter = g.key">
          {{ g.title }} {{ g.options.length }}
        </button>
      </nav>

      <template v-for="g in visibleGroups" :key="g.key">
      <h2 v-if="groups.length > 1" class="group-title">{{ g.title }}</h2>
      <div class="options">
        <button
          v-for="o in g.options"
          :key="o.id"
          class="option card"
          :class="[o.outcome, { mine: o.my_bet, inmulti: o.in_multiple }]"
          :disabled="!data.accepting_bets || !!o.my_bet || o.in_multiple"
          @click="selected = o"
        >
          <div class="grow">
            <div class="label">{{ o.label }}</div>
            <div v-if="o.in_multiple" class="small mine-line">🧩 È in una tua multipla: da sola non si gioca</div>
            <div v-if="o.proposed_by" class="small muted">💡 proposta da {{ o.proposed_by }}</div>
            <div v-if="store.slip.some((x) => x.id === o.id)" class="small in-slip">🧩 nella tua multipla</div>
            <div v-if="o.my_bet" class="small mine-line">
              Hai puntato {{ formatPoints(o.my_bet.stake) }} →
              <template v-if="o.my_bet.status === 'won'">vinti {{ formatPoints(o.my_bet.payout) }}</template>
              <template v-else-if="o.my_bet.status === 'void'">rimborsati</template>
              <template v-else-if="o.my_bet.status === 'lost'">persi</template>
              <template v-else>potenziale {{ formatPoints(o.my_bet.potential_win) }}</template>
            </div>
            <div v-if="o.bettors?.length" class="small muted">
              {{ o.bettors.map((b) => `${b.name} (${b.stake})`).join(', ') }}
            </div>
            <div v-else-if="o.bets_count && !o.bettors" class="small muted">{{ o.bets_count }} {{ o.bets_count === 1 ? 'giocata' : 'giocate' }}</div>
          </div>
          <div class="right">
            <span v-if="o.outcome !== 'pending'" class="badge" :class="o.outcome">{{ OUTCOME_LABEL[o.outcome] }}</span>
            <div class="odds" :class="{ taken: o.my_bet, boosted: o.boost && !o.my_bet }">{{ formatOdds(o.my_bet ? o.my_bet.odds : o.boost?.odds ?? o.odds) }}</div>
            <div v-if="o.boost && !o.my_bet" class="boost-tag" title="Bonus della tua figurina">🃏 +{{ o.boost.pct }}%</div>
          </div>
        </button>
      </div>
      </template>
      <router-link v-if="data.accepting_bets && data.options.some((o) => o.my_bet)" to="/scommesse" class="small edit-link">
        ✏️ Vuoi cambiare puntata o ripensarci? Modifica o cancella le giocate fino all'inizio della partita
      </router-link>
      </div>
      </template>

      <MatchSummary v-if="data.summary" id="riepilogo" :summary="data.summary" :report-url="data.report_url" :live="isLive" />
    </template>

    <BetSheet v-if="selected" :option="selected" @close="selected = null" @placed="onPlaced" />
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api, feature, formatDate, formatOdds, formatPoints, OUTCOME_LABEL, STATUS_LABEL, store } from '../api'
import BetSheet from '../components/BetSheet.vue'
import MatchSummary from '../components/MatchSummary.vue'
import PredictionCard from '../components/PredictionCard.vue'
import RecapCard from '../components/RecapCard.vue'
import ProposeBox from '../components/ProposeBox.vue'

const props = defineProps({ id: String })
const data = ref(null)
const error = ref('')
const selected = ref(null)
const m = computed(() => data.value?.match)
const isLive = computed(() => m.value?.status === 'locked' && m.value.sets_won !== 3 && m.value.sets_lost !== 3)
const toSummary = () => document.getElementById('riepilogo')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
const filter = ref('all')
const notice = ref('')

const RESULT = ['win', 'win_3_0', 'win_3_1', 'win_3_2', 'tie_break', 'set_min_1', 'win_set_1', 'deuce_set']
function groupOf(o) {
  if (o.proposed_by) return 'proposte'
  if (RESULT.includes(o.template)) return 'risultato'
  if (o.template.startsWith('coach_') || o.label.startsWith('Il coach')) return 'allenatore'
  if (o.template.startsWith('team_') || o.template === 'opp_points_max') return 'squadra'
  if (o.template === 'custom') return 'speciali'
  return 'giocatori'
}
const TITLES = { proposte: 'Proposte dai compagni', risultato: 'Risultato', squadra: 'Squadra', giocatori: 'Giocatori',
  allenatore: 'Allenatore', speciali: 'Speciali' }
const groups = computed(() =>
  Object.entries(TITLES)
    .map(([key, title]) => ({ key, title, options: (data.value?.options || []).filter((o) => groupOf(o) === key) }))
    .filter((g) => g.options.length),
)
const visibleGroups = computed(() => (filter.value === 'all' ? groups.value : groups.value.filter((g) => g.key === filter.value)))

async function load() {
  try {
    data.value = await api(`/matches/${props.id}`)
  } catch (e) {
    error.value = e.message
  }
}

async function onProposed(label) {
  notice.value = `Pubblicata: «${label}». Ora la vedono tutti.`
  filter.value = 'all'
  await load()
}

function onPlaced() {
  selected.value = null
  load()
}

// partita in corso: il tabellino live si aggiorna da solo
let timer
onMounted(async () => {
  await load()
  if (location.hash === '#riepilogo') setTimeout(toSummary, 100)  // arrivo dal pulsante "Riepilogo" dell'admin
  timer = setInterval(() => {
    if (m.value?.status === 'locked' && document.visibilityState === 'visible' && !selected.value) load()
  }, 20000)
})
onUnmounted(() => clearInterval(timer))
</script>

<style scoped>
.head { margin: 10px 0 12px; }
.shortcuts { gap: 6px; }
.head h1 { margin-bottom: 6px; }
.filters { position: sticky; top: calc(56px + env(safe-area-inset-top)); z-index: 4; background: var(--bg); padding: 6px 0; margin: 0 0 4px; }
.filters button { flex: none; }
.group-title { margin: 14px 0 8px; font-size: 1rem; }
.options .option { margin-bottom: 10px; }
.sets-line { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.option {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 12px;
  text-align: left;
  color: var(--text);
  font-weight: 400;
  padding: 12px 14px;
}
.option:disabled { opacity: 1; cursor: default; }
.option.mine { border-color: var(--yellow); }
.option.inmulti { opacity: 0.6; }
.option.won { border-color: var(--green); }
.option.lost { opacity: 0.65; }
.label { font-weight: 600; }
.in-slip { color: var(--navy-2); font-weight: 600; }
.mine-line { color: var(--navy-2); font-weight: 600; margin-top: 2px; }
@media (prefers-color-scheme: dark) { .mine-line { color: var(--yellow); } }
.right { display: flex; flex-direction: column; align-items: flex-end; gap: 6px; }
.edit-link { display: block; margin: 4px 2px 14px; color: var(--navy-2); font-weight: 600; text-decoration: underline; }
.stats-card { gap: 8px; align-items: center; border-color: var(--yellow); }
.odds.boosted { background: linear-gradient(110deg, #c9a227, #ffe58a 45%, #d9a845); color: #2a1a00; }
.boost-tag { font-size: 0.68rem; font-weight: 800; color: #a37a00; text-align: center; margin-top: 2px; }
</style>
