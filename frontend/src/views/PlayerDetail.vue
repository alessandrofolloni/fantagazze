<template>
  <div class="page">
    <router-link to="/squadra" class="muted small">← Squadra</router-link>
    <div v-if="error" class="error" style="margin-top: 10px">{{ error }}</div>
    <div v-if="!data" class="empty">{{ error ? '' : 'Caricamento…' }}</div>

    <template v-else>
      <div class="head row">
        <div class="shirt">{{ data.player.number ?? '–' }}</div>
        <div>
          <h1>{{ data.player.name }}</h1>
          <div class="small muted">{{ ROLES[data.player.role] }}</div>
          <div v-if="s" class="small muted">
            {{ s.matches }} {{ s.matches === 1 ? 'partita' : 'partite' }} · {{ s.sets }} set · {{ s.wins }} vinte
          </div>
        </div>
      </div>

      <div v-if="!s" class="card empty">Non ha ancora giocato partite con il referto.</div>

      <template v-else>
        <!-- numeri principali -->
        <div class="kpis">
          <div class="card kpi"><div class="n">{{ fmt(s.per_set.points) }}</div><div class="small muted">punti a set</div></div>
          <div class="card kpi"><div class="n">{{ fmt(s.per_match.points) }}</div><div class="small muted">punti a partita</div></div>
          <div class="card kpi"><div class="n">{{ s.totals.points }}</div><div class="small muted">punti totali</div></div>
          <div class="card kpi"><div class="n bad">{{ fmt(s.errors_per_set) }}</div><div class="small muted">errori a set</div></div>
        </div>

        <div class="card">
          <b>Percentuali</b>
          <div v-for="r in percentages" :key="r.label" class="bar-row">
            <div class="row between small"><span>{{ r.label }}</span><b>{{ r.value == null ? '–' : `${r.value}%` }}</b></div>
            <div class="bar"><span :style="{ width: `${r.value || 0}%` }" :class="r.tone" /></div>
          </div>
          <p class="small muted note">{{ percentNote }}</p>
        </div>

        <div class="card">
          <b>Medie</b>
          <div class="table-wrap">
          <table class="small avg">
            <thead><tr><th /><th class="num">Totale</th><th class="num">A partita</th><th class="num">A set</th></tr></thead>
            <tbody>
              <tr v-for="r in AVG_ROWS" :key="r.key" :class="{ errors: r.key.endsWith('errors') }">
                <td>{{ r.label }}</td>
                <td class="num">{{ s.totals[r.key] }}</td>
                <td class="num">{{ fmt(s.per_match[r.key]) }}</td>
                <td class="num">{{ fmt(s.per_set[r.key]) }}</td>
              </tr>
            </tbody>
          </table>
          </div>
          <div class="facts small">
            <div><span class="muted">Punti per ogni errore</span> <b>{{ fmt(s.points_per_error) }}</b></div>
            <div><span class="muted">Saldo medio (punti − errori) a partita</span> <b :class="{ bad: s.net_per_match < 0 }">{{ signed(s.net_per_match) }}</b></div>
            <div><span class="muted">Miglior partita</span> <b>{{ s.best.points }} punti</b> <span class="muted">vs {{ s.best.opponent }}</span></div>
            <div v-if="s.cards"><span class="muted">Partite con cartellino</span> <b>{{ s.cards }}</b></div>
          </div>
        </div>

        <!-- andamento -->
        <h2>Punti partita per partita</h2>
        <div class="card trend">
          <div v-for="m in chrono" :key="m.match_id" class="col" :title="`${m.points} punti vs ${m.opponent}`">
            <span class="v">{{ m.points }}</span>
            <span class="b" :style="{ height: `${(m.points / maxPoints) * 100}%` }" />
            <span class="lbl">{{ day(m.date) }}</span>
          </div>
        </div>

        <!-- partita per partita -->
        <h2>Partite</h2>
        <router-link v-for="m in data.matches" :key="m.match_id" :to="`/partite/${m.match_id}`" class="card link match">
          <div class="row between">
            <div class="grow">
              <b>{{ m.home ? 'vs' : '@' }} {{ m.opponent }}</b>
              <div class="small muted">
                {{ day(m.date) }}<template v-if="m.result"> · {{ m.live ? 'in corso' : m.won ? 'vinta' : 'persa' }} {{ m.result }}</template>
                <template v-if="m.sets_played"> · {{ m.sets_played }} set{{ m.sets_started ? `, ${m.sets_started} da titolare` : '' }}</template>
              </div>
            </div>
            <div class="pts">{{ m.points }}<span class="small muted"> pt</span></div>
          </div>
          <div class="chips small">
            <span>Att {{ m.attack }}</span><span>Ace {{ m.aces }}</span><span>Muri {{ m.blocks }}</span>
            <span :class="{ bad: m.serve_errors }">Err. batt. {{ m.serve_errors }}</span>
            <span :class="{ bad: m.attack_errors }">Err. att. {{ m.attack_errors }}</span>
            <span :class="{ bad: m.other_errors }">Altri err. {{ m.other_errors }}</span>
            <span v-if="m.yellow_card">🟨</span><span v-if="m.red_card">🟥</span>
          </div>
        </router-link>
      </template>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, ROLES } from '../api'

const props = defineProps({ id: String })
const data = ref(null)
const error = ref('')
const s = computed(() => data.value?.summary)

const AVG_ROWS = [
  { key: 'points', label: 'Punti' }, { key: 'attack', label: 'Punti in attacco' }, { key: 'aces', label: 'Ace' },
  { key: 'blocks', label: 'Muri punto' }, { key: 'serve_errors', label: 'Errori in battuta' },
  { key: 'attack_errors', label: 'Errori in attacco' }, { key: 'other_errors', label: 'Altri errori' },
]
const percentages = computed(() => [
  { label: 'Punti della squadra fatti da lui', value: s.value.team_share },
  // senza formazioni dallo scout non si sa chi è partito titolare: la riga non compare
  ...(s.value.starter_share == null ? [] : [{ label: 'Set giocati da titolare', value: s.value.starter_share }]),
  { label: 'Dei suoi punti: in attacco', value: s.value.points_mix.attack },
  { label: 'Dei suoi punti: ace', value: s.value.points_mix.aces },
  { label: 'Dei suoi punti: muri', value: s.value.points_mix.blocks },
])
const percentNote = 'Le percentuali su titolarità ed errori in attacco contano solo le partite fatte con lo scout.'
const chrono = computed(() => [...(data.value?.matches || [])].reverse())
const maxPoints = computed(() => Math.max(1, ...chrono.value.map((m) => m.points)))

const fmt = (v) => (v == null ? '–' : String(v).replace('.', ','))
const signed = (v) => (v == null ? '–' : `${v > 0 ? '+' : ''}${fmt(v)}`)
const day = (iso) => new Date(iso).toLocaleDateString('it-IT', { day: 'numeric', month: 'short' })

onMounted(async () => {
  try {
    data.value = await api(`/players/${props.id}`)
  } catch (e) {
    error.value = e.message
  }
})
</script>

<style scoped>
.head { gap: 14px; margin: 12px 0 14px; }
.head h1 { margin: 0 0 2px; }
.shirt {
  width: 52px; height: 52px; border-radius: 14px; flex: none;
  display: grid; place-items: center;
  background: var(--navy); color: var(--yellow); font-weight: 800; font-size: 1.4rem;
}
.kpis { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin-bottom: 12px; }
@media (min-width: 560px) { .kpis { grid-template-columns: repeat(4, 1fr); } }
.kpi { margin: 0; text-align: center; padding: 12px 8px; }
.kpi .n { font-size: 1.6rem; font-weight: 800; font-variant-numeric: tabular-nums; }
.bad { color: var(--red); }
.bar-row { margin-top: 10px; }
.bar { height: 8px; background: var(--line); border-radius: 4px; overflow: hidden; margin-top: 4px; }
.bar span { display: block; height: 100%; background: var(--navy-2); border-radius: 4px; }
.note { margin: 10px 0 0; }
.avg { margin-top: 8px; }
.avg td, .avg th { padding: 6px 4px; }
.avg tr.errors td:first-child { color: var(--red); }
.facts { margin-top: 10px; display: grid; gap: 6px; }
.trend { display: flex; align-items: flex-end; gap: 8px; height: 170px; overflow-x: auto; padding-bottom: 8px; }
.col { flex: 0 0 44px; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; gap: 3px; }
.col .b { width: 26px; min-height: 3px; background: linear-gradient(var(--navy-2), var(--navy)); border-radius: 6px 6px 2px 2px; }
.col .v { font-size: 0.75rem; font-weight: 700; }
.col .lbl { font-size: 0.65rem; color: var(--muted); white-space: nowrap; }
.match .pts { font-size: 1.4rem; font-weight: 800; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.chips span { background: var(--bg); border-radius: 999px; padding: 2px 8px; }
.chips span.bad { background: var(--red-bg); }
</style>
