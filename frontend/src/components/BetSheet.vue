<template>
  <div class="backdrop" @click.self="$emit('close')">
    <form class="sheet" @submit.prevent="place">
      <div class="grab" />
      <div class="row between">
        <div class="grow">
          <div class="small muted">La tua giocata</div>
          <div class="label">{{ option.label }}</div>
        </div>
        <div class="odds" :class="{ boosted: option.boost }">{{ formatOdds(odds) }}</div>
      </div>
      <div v-if="option.boost" class="boost small" :class="`r${option.boost.rarity}`">
        🃏 Hai la figurina {{ option.boost.special ? `speciale (${RARITY[option.boost.rarity].toLowerCase()} + 5%)` : RARITY[option.boost.rarity].toLowerCase() }} del giocatore: quota {{ formatOdds(option.odds) }} → <b>{{ formatOdds(option.boost.odds) }}</b> (+{{ option.boost.pct }}%)
      </div>

      <div v-if="error" class="error" style="margin-top: 12px">{{ error }}</div>

      <div class="field" style="margin-top: 14px">
        <label for="stake">Quanti punti vuoi puntare? (hai {{ formatPoints(balance) }})</label>
        <input id="stake" v-model.number="stake" type="number" inputmode="numeric" :min="minStake" :max="balance" step="1" />
      </div>
      <div class="quick">
        <button v-for="q in quick" :key="q.label" type="button" class="btn-light btn-small" @click="stake = q.value">
          {{ q.label }}
        </button>
      </div>

      <div class="row between win">
        <span class="muted">Se vinci ricevi</span>
        <strong>{{ formatPoints(potential) }} {{ currencyName() }}</strong>
      </div>

      <p v-if="inSlip" class="small muted" style="margin: 8px 0">🧩 Questa scommessa è nella multipla che stai preparando: non si gioca anche da sola.
        Toglila dalla multipla se vuoi puntarla singola.</p>
      <button class="btn-block btn-yellow" :disabled="loading || !valid || inSlip">
        {{ loading ? 'Invio…' : `Punta ${formatPoints(stake || 0)} punti` }}
      </button>
      <button type="button" class="btn-block btn-light" style="margin-top: 8px" :disabled="!!slipBlock" :title="slipBlock" @click="addToSlip">
        🧩 {{ slipBlock || 'Aggiungi alla multipla' }}
      </button>
      <button type="button" class="btn-block btn-light" style="margin-top: 8px" @click="$emit('close')">Annulla</button>
    </form>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { api, slipProblem, store, formatOdds, formatPoints, currencyName } from '../api'
import { checkAchievements } from '../achievements'

const props = defineProps({ option: Object })
const emit = defineEmits(['close', 'placed'])

const balance = computed(() => store.user?.balance ?? 0)
const minStake = computed(() => store.rules?.min_stake ?? 10)
const stake = ref(Math.min(50, balance.value))
const error = ref('')
const loading = ref(false)

const quick = computed(() =>
  [
    { label: '50', value: 50 },
    { label: '100', value: 100 },
    { label: '250', value: 250 },
    { label: 'Metà', value: Math.floor(balance.value / 2) },
    { label: 'Tutto', value: balance.value },
  ].filter((q) => q.value >= minStake.value && q.value <= balance.value),
)
const valid = computed(() => Number.isInteger(stake.value) && stake.value >= minStake.value && stake.value <= balance.value)
// con la figurina del giocatore la quota è maggiorata (la decide comunque il server)
const odds = computed(() => props.option.boost?.odds ?? props.option.odds)
const RARITY = ['di bronzo', "d'argento", "d'oro", 'di platino']
const potential = computed(() => (valid.value ? Math.round(stake.value * odds.value) : 0))

const slipBlock = computed(() => slipProblem(props.option))
const inSlip = computed(() => store.slip.some((o) => o.id === props.option.id))
function addToSlip() {
  const o = props.option
  store.slip.push({ id: o.id, label: o.label, odds: o.odds, match_id: o.match_id, template: o.template, player_id: o.player_id })
  emit('close')
}

async function place() {
  if (inSlip.value) return
  error.value = ''
  loading.value = true
  try {
    await api('/bets', { method: 'POST', body: { option_id: props.option.id, stake: stake.value } })
    emit('placed')
    checkAchievements(true)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 50;
  background: rgba(5, 10, 25, 0.55);
  display: flex;
  align-items: flex-end;
  justify-content: center;
}
.sheet {
  width: 100%;
  max-width: 640px;
  background: var(--card);
  border-radius: 20px 20px 0 0;
  padding: 10px 16px calc(16px + env(safe-area-inset-bottom));
  animation: up 0.18s ease-out;
}
@keyframes up { from { transform: translateY(40px); opacity: 0; } }
.grab { width: 40px; height: 4px; border-radius: 4px; background: var(--line); margin: 0 auto 12px; }
.label { font-weight: 700; font-size: 1.05rem; }
.quick { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 14px; }
.win { margin-bottom: 14px; font-size: 1.05rem; }
.odds.boosted { background: linear-gradient(110deg, #c9a227, #ffe58a 45%, #d9a845); color: #2a1a00; }
.boost { margin-top: 10px; padding: 8px 10px; border-radius: 10px; background: var(--amber-bg); }
.boost.r3 { background: linear-gradient(120deg, #e8f7ff, #ffe8f7); color: #1d1d1d; }
</style>
