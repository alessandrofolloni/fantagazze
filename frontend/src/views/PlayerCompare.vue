<template>
  <div class="page">
    <router-link to="/squadra" class="muted small">← Squadra</router-link>
    <h1 style="margin-top: 10px">Confronta</h1>
    <div class="pick">
      <select v-model="a"><option :value="null" disabled>Primo giocatore</option><option v-for="p in roster" :key="p.id" :value="p.id">{{ p.name }}</option></select>
      <span class="vs">vs</span>
      <select v-model="b"><option :value="null" disabled>Secondo giocatore</option><option v-for="p in roster" :key="p.id" :value="p.id">{{ p.name }}</option></select>
    </div>
    <div v-if="error" class="error">{{ error }}</div>

    <div v-if="A && B" class="card">
      <table class="cmp">
        <thead>
          <tr><th class="l">{{ A.player.name }}</th><th class="c" /><th class="r">{{ B.player.name }}</th></tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.label">
            <td class="l" :class="{ best: row.best === 'a' }">{{ row.a }}</td>
            <td class="c small muted">{{ row.label }}</td>
            <td class="r" :class="{ best: row.best === 'b' }">{{ row.b }}</td>
          </tr>
        </tbody>
      </table>
      <p class="small muted">In evidenza il migliore di ogni voce. Le medie a set contano solo i set giocati.</p>
    </div>
    <p v-else class="small muted">Scegli due giocatori.</p>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'

const route = useRoute()
const router = useRouter()
const roster = ref([])
const a = ref(Number(route.query.a) || null)
const b = ref(Number(route.query.b) || null)
const A = ref(null)
const B = ref(null)
const error = ref('')

// [etichetta, funzione che estrae il valore dal riepilogo, più alto è meglio?]
const METRICS = [
  ['Partite', (s) => s.matches, true],
  ['Set giocati', (s) => s.sets, true],
  ['Punti totali', (s) => s.totals.points, true],
  ['Punti a set', (s) => s.per_set.points, true],
  ['Punti a partita', (s) => s.per_match.points, true],
  ['Ace a set', (s) => s.per_set.aces, true],
  ['Muri a set', (s) => s.per_set.blocks, true],
  ['Errori a set', (s) => s.errors_per_set, false],
  ['Punti per errore', (s) => s.points_per_error, true],
  ['% punti squadra', (s) => s.team_share, true],
  ['% set da titolare', (s) => s.starter_share, true],
  ['Miglior partita', (s) => s.best.points, true],
]
const fmt = (v) => (v == null ? '–' : String(v).replace('.', ','))
const rows = computed(() =>
  METRICS.map(([label, get, higher]) => {
    const va = A.value.summary ? get(A.value.summary) : null
    const vb = B.value.summary ? get(B.value.summary) : null
    let best = null
    if (va != null && vb != null && va !== vb) best = (va > vb) === higher ? 'a' : 'b'
    return { label, a: fmt(va), b: fmt(vb), best }
  }),
)

async function load(id, target) {
  if (!id) return
  try {
    target.value = await api(`/players/${id}`)
  } catch (e) {
    error.value = e.message
  }
}
watch(a, (id) => {
  load(id, A)
  router.replace({ query: { a: id, b: b.value } })
})
watch(b, (id) => {
  load(id, B)
  router.replace({ query: { a: a.value, b: id } })
})
onMounted(async () => {
  roster.value = (await api('/players')).players
  load(a.value, A)
  load(b.value, B)
})
</script>

<style scoped>
.pick { display: grid; grid-template-columns: 1fr auto 1fr; gap: 8px; align-items: center; margin-bottom: 12px; }
.vs { font-weight: 800; color: var(--muted); }
.cmp th, .cmp td { padding: 8px 4px; }
.cmp .l { text-align: left; font-weight: 700; }
.cmp .r { text-align: right; font-weight: 700; }
.cmp .c { text-align: center; }
.cmp td.best { color: var(--green); }
.cmp td.best::after { content: ' ●'; font-size: 0.6rem; vertical-align: middle; }
</style>
