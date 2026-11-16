<template>
  <div v-if="h && h.matchdays.length" class="card chart">
    <div class="row between">
      <b>📈 Andamento</b>
      <span class="small muted">dopo ogni giornata</span>
    </div>
    <div class="plot">
      <svg :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" role="img" aria-label="Andamento della classifica">
        <line v-for="t in ticks" :key="t" :x1="PAD" :x2="W - 4" :y1="y(t)" :y2="y(t)" class="grid" />
        <polyline v-for="u in lines" :key="u.id" :points="u.points" :class="['line', { me: u.id === meId, faded: focus && focus !== u.id }]"
          :style="{ stroke: u.color }" />
        <g v-for="u in lines" :key="`d${u.id}`">
          <circle v-for="(pt, i) in u.dots" :key="i" :cx="pt[0]" :cy="pt[1]" :r="u.id === meId ? 3.2 : 2.2"
            :style="{ fill: u.color }" :class="{ faded: focus && focus !== u.id }" />
        </g>
      </svg>
      <div class="yl" v-for="t in ticks" :key="`l${t}`" :style="{ top: `${(y(t) / H) * 100}%` }">{{ t }}</div>
    </div>
    <div class="xl small muted">
      <span v-for="d in h.matchdays" :key="d.match_id">{{ short(d.label) }}</span>
    </div>
    <div class="legend">
      <button v-for="u in lines" :key="u.id" type="button" :class="{ on: focus === u.id }" @click="focus = focus === u.id ? null : u.id">
        <span class="sw" :style="{ background: u.color }" />{{ u.name }}<template v-if="u.id === meId"> (tu)</template>
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, store } from '../api'

const h = ref(null)
const focus = ref(null)
const meId = computed(() => store.user?.handle)
const W = 320, H = 170, PAD = 30
const COLORS = ['#7a1f2b', '#d9a845', '#2f6fb3', '#2e9a5b', '#9b59b6', '#e67e22', '#16a3a3', '#c0392b', '#7f8c8d', '#8e6c3a']

const values = computed(() => h.value.users.flatMap((u) => u.totals.filter((v) => v != null)))
const lo = computed(() => Math.floor(Math.min(...values.value) / 100) * 100)
const hi = computed(() => Math.ceil(Math.max(...values.value) / 100) * 100 || lo.value + 100)
const y = (v) => 8 + (H - 16) * (1 - (v - lo.value) / Math.max(1, hi.value - lo.value))
const x = (i) => (h.value.matchdays.length === 1 ? (W + PAD) / 2 : PAD + 6 + (i * (W - PAD - 14)) / (h.value.matchdays.length - 1))
const ticks = computed(() => {
  const step = Math.max(100, Math.ceil((hi.value - lo.value) / 3 / 100) * 100)
  const out = []
  for (let v = lo.value; v <= hi.value; v += step) out.push(v)
  return out
})
const lines = computed(() =>
  h.value.users
    .filter((u) => u.totals.some((v) => v != null))
    .map((u, k) => {
      const dots = u.totals.map((v, i) => (v == null ? null : [x(i), y(v)])).filter(Boolean)
      return { id: u.id, name: u.name, color: u.id === meId.value ? 'var(--navy)' : COLORS[(k + 1) % COLORS.length],
        dots, points: dots.map((p) => p.join(',')).join(' ') }
    }),
)
const short = (s) => (s.length > 8 ? `${s.slice(0, 7)}…` : s)

onMounted(async () => {
  try {
    h.value = await api('/leaderboard/history')
  } catch {
    /* il grafico è un extra */
  }
})
</script>

<style scoped>
.plot { position: relative; margin-top: 10px; }
svg { width: 100%; height: 190px; display: block; }
.grid { stroke: var(--line); stroke-width: 1; vector-effect: non-scaling-stroke; }
.line { fill: none; stroke-width: 2; vector-effect: non-scaling-stroke; opacity: 0.9; }
.line.me { stroke-width: 3.5; opacity: 1; }
.faded { opacity: 0.15; }
.yl { position: absolute; left: 0; transform: translateY(-50%); font-size: 0.65rem; color: var(--muted); }
.xl { display: flex; justify-content: space-between; padding-left: 30px; font-size: 0.65rem; }
.legend { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.legend button { background: var(--bg); color: var(--text); font-weight: 500; font-size: 0.78rem; padding: 4px 9px; border-radius: 999px; gap: 5px; }
.legend button.on { outline: 2px solid var(--navy-2); }
.sw { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
</style>
