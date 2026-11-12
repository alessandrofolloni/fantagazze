<template>
  <div class="page">
    <SectionTabs :items="feature('bets') ? fantaTabs() : stickerTabs()" />
    <h1>🏅 Obiettivi</h1>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="!data" class="empty">{{ error ? '' : 'Caricamento…' }}</div>
    <template v-else>
      <div class="card head">
        <div class="big-n">{{ data.unlocked }}<span>/{{ data.achievements.length }}</span></div>
        <div class="grow">
          <b>{{ title }}</b>
          <div class="bar"><span :style="{ width: `${(data.unlocked / data.achievements.length) * 100}%` }" /></div>
        </div>
      </div>

      <nav class="tabs">
        <button :class="{ active: show === 'all' }" @click="show = 'all'">Tutti</button>
        <button :class="{ active: show === 'todo' }" @click="show = 'todo'">Da sbloccare {{ data.achievements.length - data.unlocked }}</button>
      </nav>

      <!-- quattro livelli di difficoltà, ognuno con il suo colore -->
      <section v-for="lvl in levels" :key="lvl.tier">
        <div class="level-head" :class="lvl.tier">
          <span>{{ lvl.emoji }} {{ lvl.title }}</span>
          <span class="small">{{ lvl.done }}/{{ lvl.items.length }}</span>
        </div>
        <p class="small muted level-desc">{{ lvl.desc }}</p>
        <div class="grid">
          <div v-for="a in lvl.shown" :key="a.key" class="ach" :class="[a.tier, { on: a.unlocked }]">
            <div class="ico">{{ a.unlocked ? a.icon : '🔒' }}</div>
            <b>{{ a.name }}</b>
            <div class="small muted">{{ a.desc }}</div>
            <template v-if="!a.unlocked && a.target > 1">
              <div class="bar small-bar"><span :style="{ width: `${(a.progress / a.target) * 100}%` }" /></div>
              <div class="small muted">{{ fmt(a.progress) }} / {{ fmt(a.target) }}</div>
            </template>
            <div class="small rar">
              {{ a.unlocked ? '✓ Sbloccato · ' : '' }}{{ a.unlocked_by }} su {{ data.players }} {{ a.unlocked_by === 1 ? 'ce l\'ha' : 'ce l\'hanno' }}
            </div>
          </div>
          <p v-if="!lvl.shown.length" class="small muted">Tutti sbloccati 🎉</p>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import SectionTabs from '../components/SectionTabs.vue'
import { fantaTabs, stickerTabs } from '../sections'
import { computed, onMounted, ref } from 'vue'
import { api, feature, formatPoints } from '../api'

const LEVELS = [
  { tier: 'bronze', emoji: '🥉', title: 'Facili', desc: 'Si sbloccano giocando le prime giornate.' },
  { tier: 'silver', emoji: '🥈', title: 'Medi', desc: 'Serve un po\' di fiuto, o di fortuna.' },
  { tier: 'gold', emoji: '🥇', title: 'Difficili', desc: 'Per chi gioca tutta la stagione e gioca bene.' },
  { tier: 'legendary', emoji: '💎', title: 'Leggendari', desc: 'Quasi impossibili: chi ce la fa entra nella storia.' },
]
const data = ref(null)
const error = ref('')
const show = ref('all')
const fmt = (n) => formatPoints(n)
const levels = computed(() =>
  LEVELS.map((l) => {
    const items = data.value.achievements.filter((a) => a.tier === l.tier)
    const sorted = [...items.filter((a) => a.unlocked), ...items.filter((a) => !a.unlocked)]
    return { ...l, items, done: items.filter((a) => a.unlocked).length,
      shown: show.value === 'todo' ? sorted.filter((a) => !a.unlocked) : sorted }
  }),
)
const title = computed(() => {
  const n = data.value.unlocked
  if (n === 0) return 'Inizia a giocare per sbloccarli'
  if (n < 5) return 'Hai iniziato bene'
  if (n < 10) return 'Ci stai prendendo la mano'
  if (n < 20) return 'Sei un veterano'
  return 'Leggenda: li hai tutti!'
})

onMounted(async () => {
  try {
    data.value = await api('/achievements')
  } catch (e) {
    error.value = e.message
  }
})
</script>

<style scoped>
.head { display: flex; align-items: center; gap: 14px; }
.big-n { font-size: 2rem; font-weight: 800; }
.big-n span { font-size: 1rem; color: var(--muted); }
.bar { height: 8px; background: var(--line); border-radius: 4px; overflow: hidden; margin-top: 6px; }
.bar span { display: block; height: 100%; background: var(--yellow); }
.level-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: 18px 0 2px;
  padding: 8px 12px;
  border-radius: 12px;
  font-weight: 800;
  color: #fff;
}
.level-head.bronze { background: linear-gradient(90deg, #8a4b22, #cd7f32); }
.level-head.silver { background: linear-gradient(90deg, #5d6673, #a9b4c2); }
.level-head.gold { background: linear-gradient(90deg, #7a1f2b, #d9a845); }
.level-head.legendary { background: linear-gradient(90deg, #3a1c71, #d76d77, #ffaf7b); }
.level-desc { margin: 4px 2px 8px; }
.grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
@media (min-width: 560px) { .grid { grid-template-columns: repeat(3, 1fr); } }
.ach {
  position: relative;
  overflow: hidden;
  border-radius: var(--radius);
  padding: 14px 10px 12px;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 3px;
  background: var(--card);
  border: 2px dashed var(--line);
  color: var(--text);
}
.ach .muted { color: var(--muted); }
.ach .ico { font-size: 2.2rem; margin: 2px 0; }
/* sbloccati: colori della rarità e un riflesso che scorre */
.ach.on { border: 0; color: #fff; box-shadow: 0 6px 18px rgb(0 0 0 / 0.18); }
.ach.on .muted, .ach.on .rar { color: inherit; opacity: 0.9; }
.ach.on.bronze { background: linear-gradient(145deg, #8a4b22, #cd7f32 55%, #e8a76a); }
.ach.on.silver { background: linear-gradient(145deg, #5d6673, #a9b4c2 55%, #e3e8ef); color: #1e2530; }
.ach.on.gold { background: linear-gradient(145deg, #7a1f2b, #b8862b 50%, #f5c518); }
.ach.on.legendary { background: linear-gradient(145deg, #3a1c71, #d76d77 50%, #ffaf7b); }
.ach.on::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(110deg, transparent 35%, rgb(255 255 255 / 0.35) 50%, transparent 65%);
  transform: translateX(-120%);
  animation: shine 3.5s ease-in-out infinite;
}
@keyframes shine { 60%, 100% { transform: translateX(120%); } }
.small-bar { height: 5px; }
.rar { margin-top: auto; padding-top: 6px; color: var(--muted); }
.ach.on .rar { font-weight: 700; }
</style>
