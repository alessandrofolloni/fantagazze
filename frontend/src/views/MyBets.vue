<template>
  <div class="page">
    <SectionTabs :items="fantaTabs()" />
    <h1>Le mie giocate</h1>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="loading" class="empty">Caricamento…</div>
    <template v-else>
      <div class="card summary">
        <div><div class="big">{{ pending.length }}</div><div class="small muted">in attesa</div></div>
        <div><div class="big">{{ count('won') }}</div><div class="small muted">vinte</div></div>
        <div><div class="big">{{ count('lost') }}</div><div class="small muted">perse</div></div>
        <div><div class="big" :class="net >= 0 ? 'pos' : 'neg'">{{ net >= 0 ? '+' : '' }}{{ formatPoints(net) }}</div><div class="small muted">bilancio giocate</div></div>
      </div>
      <template v-if="multiples.length">
        <h2>Multiple</h2>
        <div v-for="m in multiples" :key="m.id" class="card multi">
          <div class="row between">
            <b>{{ isSuper(m.legs.length) ? '🚀 Super multipla' : '🧩 Multipla' }} da {{ m.legs.length }}</b>
            <span class="badge" :class="m.status">{{ OUTCOME_LABEL[m.status] }}</span>
          </div>
          <div v-for="leg in m.legs" :key="leg.option_id" class="leg small row">
            <span class="dot" :class="leg.status" />
            <router-link :to="`/partite/${leg.match.id}`" class="grow">{{ leg.label }}</router-link>
            <span class="muted">{{ formatOdds(leg.odds) }}</span>
          </div>
          <div class="row between small" style="margin-top: 8px">
            <span>Puntati <b>{{ formatPoints(m.stake) }}</b> a {{ formatOdds(m.odds) }}</span>
            <span v-if="m.status === 'won'" class="pos"><b>+{{ formatPoints(m.payout) }}</b></span>
            <span v-else-if="m.status === 'pending'" class="muted">vincita {{ formatPoints(m.potential_win) }}</span>
            <span v-else-if="m.status === 'void'" class="muted">rimborsati</span>
          </div>
          <div v-if="m.editable" class="edit row">
            <span class="small muted grow">Si cancella fino all'inizio della prima partita</span>
            <button class="btn-light btn-small" :class="{ 'btn-danger': armed === `m${m.id}` }" :disabled="busy" @click="cancelMultiple(m)">
              {{ armed === `m${m.id}` ? 'Sicuro? Tocca ancora' : 'Cancella' }}
            </button>
          </div>
        </div>
        <h2>Singole</h2>
      </template>
      <div v-if="!bets.length && !multiples.length" class="card empty">
        Non hai ancora giocato niente.<br /><router-link to="/" class="btn btn-small" style="margin-top: 10px">Vai alle partite</router-link>
      </div>
      <div v-for="b in bets" :key="b.id" class="card">
        <div class="row between">
          <router-link :to="`/partite/${b.match.id}`" class="grow">
            <div class="label">{{ b.option.label }}</div>
            <div class="small muted">{{ b.match.home ? 'vs' : '@' }} {{ b.match.opponent.name }} · {{ formatDate(b.match.starts_at) }}</div>
          </router-link>
          <span class="badge" :class="b.status">{{ OUTCOME_LABEL[b.status] }}</span>
        </div>
        <div class="row between small" style="margin-top: 8px">
          <span>Puntati <b>{{ formatPoints(b.stake) }}</b> a {{ formatOdds(b.odds) }}<span v-if="b.boost != null" class="boost-note" title="Quota maggiorata dalla tua figurina"> 🃏 +{{ b.boost_pct }}%</span></span>
          <span v-if="b.status === 'won'" class="pos"><b>+{{ formatPoints(b.payout) }}</b></span>
          <span v-else-if="b.status === 'pending'" class="muted">vincita {{ formatPoints(b.potential_win) }}</span>
          <span v-else-if="b.status === 'void'" class="muted">rimborsati</span>
        </div>
        <!-- prima dell'inizio della partita: si cambia la puntata o si cancella -->
        <form v-if="editing === b.id" class="edit row wrap" @submit.prevent="saveBet(b)">
          <label class="small row grow" style="margin: 0">Nuova puntata
            <input v-model.number="newStake" type="number" :min="store.rules?.min_stake || 10" step="1" style="width: 96px" required />
          </label>
          <button class="btn btn-small" :disabled="busy">Salva</button>
          <button type="button" class="btn-light btn-small" @click="editing = null">Annulla</button>
          <div v-if="b.option.odds !== b.odds" class="small muted" style="width: 100%">
            La quota ora è {{ formatOdds(b.option.odds) }}: salvando vale la quota nuova.
          </div>
        </form>
        <div v-else-if="b.editable" class="edit row">
          <span class="small muted grow">Modificabile fino all'inizio</span>
          <button class="btn-light btn-small" :disabled="busy" @click="editing = b.id; newStake = b.stake; armed = ''">Modifica</button>
          <button class="btn-light btn-small" :class="{ 'btn-danger': armed === `b${b.id}` }" :disabled="busy" @click="cancelBet(b)">
            {{ armed === `b${b.id}` ? 'Sicuro?' : 'Cancella' }}
          </button>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import SectionTabs from '../components/SectionTabs.vue'
import { fantaTabs } from '../sections'
import { computed, onMounted, ref } from 'vue'
import { api, formatDate, formatOdds, formatPoints, OUTCOME_LABEL, isSuper, store } from '../api'

const bets = ref([])
const multiples = ref([])
const loading = ref(true)
const error = ref('')
const editing = ref(null)
const newStake = ref(null)
const armed = ref('')
const busy = ref(false)

async function act(fn) {
  error.value = ''
  busy.value = true
  try {
    const res = await fn()
    if (res?.balance != null && store.user) store.user.balance = res.balance
    await load()
  } catch (e) {
    error.value = e.message
    await load()
  } finally {
    busy.value = false
  }
}
function confirmTwice(key) {
  if (armed.value === key) return true
  armed.value = key
  setTimeout(() => (armed.value === key ? (armed.value = '') : null), 4000)
  return false
}
const saveBet = (b) =>
  act(async () => {
    const res = await api(`/bets/${b.id}`, { method: 'PUT', body: { stake: newStake.value } })
    editing.value = null
    return res
  })
function cancelBet(b) {
  if (!confirmTwice(`b${b.id}`)) return
  act(() => api(`/bets/${b.id}`, { method: 'DELETE' }))
}
function cancelMultiple(m) {
  if (!confirmTwice(`m${m.id}`)) return
  act(() => api(`/multiples/${m.id}`, { method: 'DELETE' }))
}

const all = computed(() => [...bets.value, ...multiples.value])
const pending = computed(() => all.value.filter((b) => b.status === 'pending'))
const count = (s) => all.value.filter((b) => b.status === s).length
const net = computed(() =>
  all.value
    .filter((b) => b.status === 'won' || b.status === 'lost')
    .reduce((acc, b) => acc + (b.status === 'won' ? b.payout - b.stake : -b.stake), 0),
)

async function load() {
  const data = await api('/bets/mine')
  bets.value = data.bets
  multiples.value = data.multiples || []
}

onMounted(async () => {
  try {
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.summary { display: grid; grid-template-columns: repeat(4, 1fr); text-align: center; gap: 4px; }
.summary .big { font-size: 1.3rem; }
.label { font-weight: 600; }
.edit { gap: 8px; margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--line); }
.leg { padding: 5px 0; border-bottom: 1px solid var(--line); gap: 8px; }
.dot { width: 9px; height: 9px; border-radius: 50%; background: var(--line); flex: none; }
.dot.won { background: var(--green); }
.dot.lost { background: var(--red); }
.dot.void { background: var(--muted); }
.pos { color: var(--green); }
.neg { color: var(--red); }
</style>
