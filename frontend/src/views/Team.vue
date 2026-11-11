<template>
  <div class="page">
    <div class="row between">
      <h1>La squadra</h1>
      <router-link to="/squadra/confronta" class="btn btn-light btn-small">⚖️ Confronta</router-link>
    </div>
    <nav class="tabs">
      <button :class="{ active: tab === 'rosa' }" @click="tab = 'rosa'">Rosa</button>
      <button :class="{ active: tab === 'classifiche' }" @click="openRankings">Classifiche</button>
    </nav>
    <p v-if="tab === 'rosa'" class="small muted">Tocca un giocatore per vedere partita per partita, medie e percentuali.</p>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="loading" class="empty">Caricamento…</div>
    <template v-else-if="tab === 'classifiche'">
      <div v-if="!rankings" class="empty">Caricamento…</div>
      <div v-else-if="!rankings.length" class="card empty">Servono partite con il referto.</div>
      <template v-else>
        <div class="seg-mode">
          <button :class="{ on: mode === 'total' }" @click="mode = 'total'">Totale</button>
          <button :class="{ on: mode === 'per_set' }" @click="mode = 'per_set'">A set</button>
        </div>
        <div class="ranks">
          <div v-for="r in shownRankings" :key="r.key" class="card rank">
            <div class="row between head">
              <b>{{ r.title }}{{ !r.percent && mode === 'per_set' ? ' a set' : '' }}</b>
              <span v-if="!r.more_is_better" class="small muted">meno è meglio</span>
            </div>
            <router-link v-for="(it, i) in r[mode]" :key="it.player_id" :to="`/squadra/${it.player_id}`" class="row it">
              <span class="pos" :class="`p${i + 1}`">{{ i + 1 }}</span>
              <span class="grow nm">{{ it.name }}</span>
              <b>{{ fmtValue(it.value, r) }}</b><span v-if="r.unit && !r.percent" class="small muted"> {{ r.unit }}</span>
            </router-link>
          </div>
        </div>
        <p class="small muted">
          «A set» conta chi ha giocato almeno 3 set. Le percentuali d'attacco contano chi ha almeno 20 attacchi.
          Per gli errori vince chi ne fa meno.
        </p>
      </template>
    </template>
    <template v-else>
      <div v-if="!players.length" class="card empty">La rosa non è ancora stata inserita.</div>
      <router-link v-for="p in players" :key="p.id" :to="`/squadra/${p.id}`" class="card row link">
        <div class="num">{{ p.number ?? '–' }}</div>
        <div class="grow">
          <div class="name">{{ p.name }}</div>
          <div class="small muted">{{ ROLES[p.role] }}<span v-if="p.absent" class="absent"> · 🩹 assente</span></div>
        </div>
        <div class="stats small">
          <div><b>{{ p.season.points }}</b> pt</div>
          <div class="muted">{{ p.season.aces }} ace · {{ p.season.blocks }} muri</div>
          <div class="muted">{{ p.season.matches }} partite</div>
        </div>
        <span class="go" aria-hidden="true">›</span>
      </router-link>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, ROLES } from '../api'

const players = ref([])
const tab = ref('rosa')
const rankings = ref(null)
const mode = ref('total')
const shownRankings = computed(() => (rankings.value || []).filter((r) => r[mode.value]?.length))
const fmtValue = (v, r) => (r.percent ? `${String(v).replace('.', ',')}%` : String(v).replace('.', ','))
async function openRankings() {
  tab.value = 'classifiche'
  if (!rankings.value) {
    try {
      rankings.value = (await api('/team/rankings')).rankings
    } catch (e) {
      error.value = e.message
    }
  }
}
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    players.value = (await api('/players')).players
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.num {
  width: 40px; height: 40px; border-radius: 10px;
  background: var(--navy); color: #fff; font-weight: 800;
  display: flex; align-items: center; justify-content: center;
}
.name { font-weight: 700; }
.stats { text-align: right; }
.go { color: var(--muted); font-size: 1.3rem; }
.rank .it { padding: 7px 0; border-bottom: 1px solid var(--line); gap: 10px; }
.rank .it:last-child { border-bottom: 0; }
.pos { width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; background: var(--line); font-weight: 800; font-size: 0.8rem; }
.pos.p1 { background: #f5c518; color: #4a3600; }
.pos.p2 { background: #c9d1dc; }
.pos.p3 { background: #d99a5f; }
.absent { color: var(--red); font-weight: 700; }
.seg-mode { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; background: var(--line); padding: 4px; border-radius: 12px; margin-bottom: 12px; }
.seg-mode button { background: transparent; color: var(--text); padding: 9px; }
.seg-mode button.on { background: var(--card); box-shadow: 0 1px 4px rgb(0 0 0 / 0.12); }
.ranks { display: grid; gap: 10px; }
@media (min-width: 640px) { .ranks { grid-template-columns: 1fr 1fr; } .ranks .rank { margin: 0; } }
.rank .head { margin-bottom: 4px; }
.rank .nm { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
</style>
