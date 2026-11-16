<template>
  <div class="page">
    <SectionTabs :items="fantaTabs()" />
    <h1>Classifica</h1>
    <PrizesCard :rows="rows" :prize="prize" />
    <p class="small muted">Conta il saldo più i punti ancora in gioco su partite non concluse. Tocca un nome per vedere obiettivi e album.</p>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="loading" class="empty">Caricamento…</div>
    <div v-else class="card list">
      <router-link v-for="r in rows" :key="r.id" :to="`/utenti/${r.id}`" class="item" :class="{ me: r.id === store.user?.handle }">
        <div class="rank" :class="`r${r.rank}`">{{ r.rank }}</div>
        <div class="grow">
          <div class="name">
            {{ r.name }}<span v-if="r.id === store.user?.handle" class="small muted"> (tu)</span>
            <span v-for="b in (badges[r.id] || []).slice(0, 4)" :key="b.name" :title="`${b.name}: ${b.detail}`" class="b">{{ b.icon }}</span>
            <span v-if="(badges[r.id] || []).length > 4" class="small muted"> +{{ badges[r.id].length - 4 }}</span>
            <span v-if="rows.length > 1 && r.eligible && r.rank === dinnerRank" title="Per ora vince la cena"> 🍽️</span>
            <span v-else-if="rows.length > 1 && r.rank === rows.at(-1).rank" title="Per ora porta le paste"> 🥐</span>
          </div>
          <div class="small muted">
            {{ r.won }} vinte · {{ r.lost }} perse<template v-if="r.in_play"> · {{ formatPoints(r.in_play) }} in gioco</template>
          </div>
          <div v-if="prize && r.eligible === false" class="small out">
            Fuori corsa per la cena: {{ Math.min(r.prize_bets, prize.min_bets) }}/{{ prize.min_bets }} giocate<template v-if="prize.min_matches"> · {{ Math.min(r.prize_matches, prize.min_matches) }}/{{ prize.min_matches }} giornate</template>
          </div>
        </div>
        <div class="pts">{{ formatPoints(r.total) }}</div>
        <span class="chev" aria-hidden="true">›</span>
      </router-link>
    </div>

    <LeaderboardChart v-if="!loading" />

    <template v-if="records.length || Object.keys(badges).length">
      <h2>Record</h2>
      <div class="records">
        <div v-for="r in records" :key="r.title" class="card rec">
          <div class="small muted">{{ r.title }}</div>
          <div class="v">{{ r.value }}</div>
          <div class="small"><b>{{ r.who }}</b> <span class="muted">{{ r.detail }}</span></div>
        </div>
      </div>
      <p class="small muted">Accanto ai nomi gli obiettivi più rari sbloccati. <router-link to="/obiettivi"><u>Vedi tutti gli obiettivi</u></router-link></p>
    </template>
  </div>
</template>

<script setup>
import SectionTabs from '../components/SectionTabs.vue'
import { fantaTabs } from '../sections'
import { computed, onMounted, ref } from 'vue'
import { api, formatPoints, store } from '../api'
import LeaderboardChart from '../components/LeaderboardChart.vue'
import PrizesCard from '../components/PrizesCard.vue'

const rows = ref([])
const prize = ref(null)
// la cena va al primo tra chi ha i requisiti (giocate e giornate minime)
const dinnerRank = computed(() => rows.value.find((r) => r.eligible)?.rank)
const records = ref([])
const badges = ref({})
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    const board = await api('/leaderboard')
    rows.value = board.leaderboard
    prize.value = board.prize || null
    api('/records').then((r) => {
      records.value = r.records
      badges.value = r.badges
    }).catch(() => {})
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.list { padding: 4px 14px; }
.item { display: flex; align-items: center; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--line); }
.item:last-child { border-bottom: 0; }
.item.me .name { color: var(--navy-2); }
@media (prefers-color-scheme: dark) { .item.me .name { color: var(--yellow); } }
.rank {
  width: 32px; height: 32px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-weight: 800; background: var(--line);
}
.rank.r1 { background: #f5c518; color: #4a3600; }
.rank.r2 { background: #c9d1dc; color: #2c3440; }
.rank.r3 { background: #d99a5f; color: #3d2209; }
.name { font-weight: 700; }
.out { color: var(--muted); font-style: italic; }
.b { margin-left: 3px; font-size: 0.9rem; }
.records { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; }
.rec { margin: 0; }
.rec .v { font-size: 1.3rem; font-weight: 800; margin: 2px 0; }
.pts { font-weight: 800; font-size: 1.1rem; font-variant-numeric: tabular-nums; }
.item { color: inherit; }
.chev { color: var(--muted); font-size: 1.2rem; }
</style>
