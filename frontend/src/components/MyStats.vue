<template>
  <!-- Le mie statistiche: la scheda del giocatore collegato all'account dall'admin. Senza collegamento non compare. -->
  <section v-if="data && s" class="my-stats card">
    <div class="head row">
      <div class="shirt">{{ data.player.number ?? '–' }}</div>
      <div class="grow">
        <h2 class="tight">Le mie statistiche</h2>
        <div class="small muted">
          {{ data.player.name }} · {{ s.matches }} {{ s.matches === 1 ? 'partita' : 'partite' }}<template v-if="s.wins != null"> · {{ s.wins }} vinte</template>
        </div>
      </div>
    </div>

    <div v-if="data.football" class="kpis">
      <div class="kpi"><div class="n">{{ s.goals }}</div><div class="small muted">gol</div></div>
      <div class="kpi"><div class="n">{{ s.assists }}</div><div class="small muted">assist</div></div>
      <div class="kpi"><div class="n">{{ s.yellows }}</div><div class="small muted">gialli</div></div>
      <div class="kpi"><div class="n">{{ s.reds }}</div><div class="small muted">rossi</div></div>
    </div>
    <div v-else class="kpis">
      <div class="kpi"><div class="n">{{ s.totals.points }}</div><div class="small muted">punti totali</div></div>
      <div class="kpi"><div class="n">{{ fmt(s.per_match.points) }}</div><div class="small muted">a partita</div></div>
      <div class="kpi"><div class="n">{{ fmt(s.per_set.points) }}</div><div class="small muted">a set</div></div>
      <div class="kpi"><div class="n bad">{{ fmt(s.errors_per_set) }}</div><div class="small muted">errori a set</div></div>
    </div>

    <div v-if="last.length" class="last">
      <div class="small muted">Ultime partite</div>
      <div v-for="m in last" :key="m.match_id" class="row between line small">
        <span>{{ m.home ? 'vs' : '@' }} {{ m.opponent }} <span class="muted">· {{ day(m.date) }}</span></span>
        <b>{{ data.football ? `${m.goals} gol` : `${m.points} pt` }}</b>
      </div>
    </div>
    <router-link :to="`/squadra/${playerId}`" class="btn btn-light btn-block">Scheda completa</router-link>
  </section>
  <section v-else-if="data" class="card small muted">
    {{ data.player.name }}: non hai ancora giocato partite con il referto, appena ce ne sono qui compaiono le tue statistiche.
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'

const props = defineProps({ playerId: { type: Number, required: true } })
const data = ref(null)
const s = computed(() => data.value?.summary)
const last = computed(() => (data.value?.matches || []).slice(0, 3))
const fmt = (v) => (v == null ? '–' : String(v).replace('.', ','))
const day = (iso) => new Date(iso).toLocaleDateString('it-IT', { day: 'numeric', month: 'short' })

onMounted(async () => {
  try {
    data.value = await api(`/players/${props.playerId}`)
  } catch {
    data.value = null // il collegamento può essere appena stato tolto: la sezione sparisce
  }
})
</script>

<style scoped>
.my-stats { border: 2px solid var(--navy-2); }
.head { gap: 12px; margin-bottom: 12px; }
.shirt { width: 48px; height: 48px; border-radius: 14px; flex: none; display: grid; place-items: center; background: var(--navy); color: var(--yellow); font-weight: 800; font-size: 1.3rem; }
.tight { margin: 0; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 12px; }
.kpi { background: var(--bg); border-radius: 12px; padding: 8px 4px; text-align: center; }
.kpi .n { font-size: 1.35rem; font-weight: 800; font-variant-numeric: tabular-nums; }
.bad { color: var(--red); }
.last { margin-bottom: 12px; }
.line { padding: 4px 0; border-bottom: 1px solid var(--line); }
</style>
