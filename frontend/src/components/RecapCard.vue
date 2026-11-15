<template>
  <div v-if="r" class="recap">
    <b>📊 La tua giornata</b>
    <div class="nums">
      <div><div class="n" :class="r.me.net > 0 ? 'pos' : r.me.net < 0 ? 'neg' : ''">{{ signed(r.me.net) }}</div><div class="small">punti</div></div>
      <div><div class="n">{{ r.me.won }}/{{ r.me.won + r.me.lost }}</div><div class="small">giocate vinte</div></div>
      <div>
        <div class="n">{{ r.me.rank_after ?? '–' }}°</div>
        <div class="small">{{ move }}</div>
      </div>
    </div>
    <ul class="small facts">
      <li v-if="!r.me.played">Non avevi giocato su questa partita.</li>
      <li v-if="r.me.prediction">Pronostico {{ r.me.prediction }}: {{ r.me.prediction_correct ? 'indovinato! 🔮' : 'non indovinato' }}</li>
      <li v-if="r.best">👑 Re della giornata: <b>{{ r.best.name }}</b> (+{{ r.best.net }} {{ currencyName() }})</li>
      <li v-if="r.lucky">🍀 Colpo più fortunato: <b>{{ r.lucky.name }}</b> con «{{ r.lucky.label }}» a {{ formatOdds(r.lucky.odds) }}</li>
      <li v-if="r.exact.length">🔮 Risultato esatto: {{ r.exact.join(', ') }}</li>
      <li v-if="r.top_scorer">🏐 Miglior marcatore: <b>{{ r.top_scorer.name }}</b> ({{ r.top_scorer.points }} punti)</li>
    </ul>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, formatOdds, currencyName } from '../api'

const props = defineProps({ matchId: Number })
const r = ref(null)
const signed = (n) => (n > 0 ? `+${n}` : String(n))
const move = computed(() => {
  const { rank_before: b, rank_after: a } = r.value.me
  if (!a) return 'in classifica'
  if (!b || a === b) return 'in classifica, stabile'
  return a < b ? `in classifica, ▲ ${b - a}` : `in classifica, ▼ ${a - b}`
})
onMounted(async () => {
  try {
    r.value = await api(`/matches/${props.matchId}/recap`)
  } catch {
    /* il riepilogo è un extra */
  }
})
</script>

<style scoped>
.recap { background: linear-gradient(135deg, var(--navy), var(--navy-2)); color: #fff; border-radius: var(--radius); padding: 14px; margin-bottom: 14px; }
.nums { display: grid; grid-template-columns: repeat(3, 1fr); text-align: center; margin: 10px 0; }
.n { font-size: 1.6rem; font-weight: 800; }
.n.pos { color: #8ef0b4; }
.n.neg { color: #ffb0aa; }
.nums .small { opacity: 0.85; }
.facts { margin: 0; padding-left: 18px; }
.facts li { padding: 2px 0; }
</style>
