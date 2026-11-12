<template>
  <template v-if="store.slip.length">
    <button class="slip-bar" @click="open = true">
      <span class="grow">{{ superMulti ? '🚀 Super multipla' : '🧩 Multipla' }} · {{ store.slip.length }} {{ store.slip.length === 1 ? 'scommessa' : 'scommesse' }}</span>
      <b>{{ formatOdds(total) }}</b>
    </button>

    <div v-if="open" class="backdrop" @click.self="open = false">
      <form class="sheet" @submit.prevent="place">
        <div class="row between">
          <b>{{ superMulti ? '🚀 La tua super multipla' : 'La tua multipla' }}</b>
          <button type="button" class="btn-light btn-small" @click="open = false">Chiudi</button>
        </div>
        <p class="small muted">
          Vinci solo se escono tutte. Le quote si moltiplicano (massimo {{ maxOdds }}).
          Da 2 a {{ maxLegs }} scommesse: dalla {{ superFrom }}ª è una <b>super multipla</b>.
        </p>
        <div v-for="o in store.slip" :key="o.id" class="leg row">
          <span class="grow small">{{ o.label }}</span>
          <span class="odds small-odds">{{ formatOdds(o.boost?.odds ?? o.odds) }}</span>
          <button type="button" class="btn-light btn-small" title="Togli" @click="remove(o)">✕</button>
        </div>
        <p v-if="store.slip.length < 2" class="small warn">Aggiungi almeno un'altra scommessa: tocca una scommessa e poi «Aggiungi alla multipla».</p>
        <div v-if="error" class="error">{{ error }}</div>
        <div class="field" style="margin-top: 10px">
          <label for="mstake">Quanti punti punti? (hai {{ formatPoints(balance) }})</label>
          <input id="mstake" v-model.number="stake" type="number" inputmode="numeric" :min="minStake" :max="balance" />
        </div>
        <div class="row between win"><span class="muted">Quota totale {{ formatOdds(total) }} · se vinci</span><strong>{{ formatPoints(potential) }} pt</strong></div>
        <button class="btn-block btn-yellow" :disabled="loading || !valid">{{ loading ? 'Invio…' : `Gioca la ${superMulti ? 'super multipla' : 'multipla'} (${formatPoints(stake || 0)} punti)` }}</button>
        <button type="button" class="btn-block btn-light" style="margin-top: 8px" @click="clear">Svuota</button>
      </form>
    </div>
  </template>
</template>

<script setup>
import { computed, ref } from 'vue'
import { api, formatOdds, formatPoints, isSuper, store } from '../api'

const emit = defineEmits(['placed'])
const open = ref(false)
const stake = ref(50)
const loading = ref(false)
const error = ref('')
const maxOdds = computed(() => store.rules?.multiple_max_odds ?? 500)
const maxLegs = computed(() => store.rules?.multiple_max_legs ?? 10)
const superFrom = computed(() => store.rules?.super_multiple_legs ?? 5)
const superMulti = computed(() => isSuper(store.slip.length))
const balance = computed(() => store.user?.balance ?? 0)
const minStake = computed(() => store.rules?.min_stake ?? 10)
const total = computed(() => Math.min(maxOdds.value, store.slip.reduce((acc, o) => acc * (o.boost?.odds ?? o.odds), 1)))
const valid = computed(() => store.slip.length >= 2 && Number.isInteger(stake.value) && stake.value >= minStake.value && stake.value <= balance.value)
const potential = computed(() => (valid.value ? Math.round(stake.value * total.value) : 0))

function remove(o) {
  store.slip = store.slip.filter((x) => x.id !== o.id)
  if (!store.slip.length) open.value = false
}
function clear() {
  store.slip = []
  open.value = false
}
async function place() {
  error.value = ''
  loading.value = true
  try {
    await api('/multiples', { method: 'POST', body: { option_ids: store.slip.map((o) => o.id), stake: stake.value } })
    store.slip = []
    open.value = false
    emit('placed')
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.slip-bar {
  position: fixed;
  left: 12px;
  right: 12px;
  bottom: calc(var(--nav-h) + 10px + env(safe-area-inset-bottom));
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 10px;
  max-width: 616px;
  margin: 0 auto;
  background: var(--yellow);
  color: var(--navy);
  border-radius: 14px;
  padding: 12px 16px;
  box-shadow: 0 6px 20px rgb(0 0 0 / 0.25);
  text-align: left;
}
.backdrop { position: fixed; inset: 0; z-index: 50; background: rgba(5, 10, 25, 0.55); display: flex; align-items: flex-end; justify-content: center; }
.sheet { width: 100%; max-width: 640px; background: var(--card); border-radius: 20px 20px 0 0; padding: 14px 16px calc(16px + env(safe-area-inset-bottom)); max-height: 90vh; overflow-y: auto; }
.leg { padding: 8px 0; border-bottom: 1px solid var(--line); gap: 8px; }
.small-odds { min-width: 54px; padding: 6px; }
.warn { background: var(--amber-bg); padding: 8px 10px; border-radius: 10px; }
.win { margin: 6px 0 12px; }
</style>
