<template>
  <div class="page">
    <router-link to="/classifica" class="muted small">← Classifica</router-link>
    <div v-if="error" class="error" style="margin-top: 10px">{{ error }}</div>
    <div v-if="!data" class="empty">{{ error ? '' : 'Caricamento…' }}</div>

    <template v-else>
      <div class="head">
        <div class="avatar" aria-hidden="true">{{ initials }}</div>
        <div class="grow">
          <h1>{{ data.user.name }}<span v-if="data.is_me" class="small muted"> (tu)</span></h1>
          <div v-if="data.points != null" class="small muted">{{ formatPoints(data.points) }} punti in classifica</div>
        </div>
      </div>

      <template v-if="data.achievements?.length">
        <h2>🏅 Obiettivi ({{ data.achievements.length }})</h2>
        <div class="badges">
          <span v-for="a in data.achievements" :key="a.name" class="ach" :class="a.tier" :title="`${a.name}: ${a.desc}`">
            <span class="ico">{{ a.icon }}</span><span class="small">{{ a.name }}</span>
          </span>
        </div>
      </template>

      <template v-if="data.album">
        <div class="row between">
          <h2>🃏 Album</h2>
          <b class="small">{{ data.album.distinct }}/{{ data.album.total }}</b>
        </div>
        <div class="bar"><span :style="{ width: `${pct}%` }" /></div>
        <div class="tabs">
          <button :class="{ active: view === -1 }" @click="view = -1">Giocatori</button>
          <button v-for="(r, i) in data.album.rarities" :key="r.key" :class="{ active: view === i }" @click="view = i">{{ r.label }}</button>
        </div>
        <div class="grid">
          <div v-for="p in data.album.players" :key="p.id" class="cell">
            <StickerCard :player="p" :rarity="view === -1 ? Math.max(0, best(p.id)) : view"
              :owned="view === -1 ? best(p.id) >= 0 : count(p.id, view) > 0" :count="view === -1 ? 1 : count(p.id, view)" small />
            <span v-if="view === -1" class="dots"><i v-for="r in 4" :key="r" :class="[`r${r - 1}`, { on: count(p.id, r - 1) }]" /></span>
          </div>
        </div>
        <router-link v-if="!data.is_me" to="/scambi" class="btn btn-light btn-block">🤝 Proponi uno scambio</router-link>
      </template>
    </template>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { api, formatPoints } from '../api'
import StickerCard from '../components/StickerCard.vue'

const props = defineProps({ id: String })
const data = ref(null)
const error = ref('')
const view = ref(-1)
const count = (pid, r) => data.value.album.owned[`${pid}:${r}`] || 0
const best = (pid) => [3, 2, 1, 0].find((r) => count(pid, r) > 0) ?? -1
const pct = computed(() => (data.value?.album?.total ? Math.round((100 * data.value.album.distinct) / data.value.album.total) : 0))
const initials = computed(() => (data.value?.user.name || '?').split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase())

async function load() {
  data.value = null
  error.value = ''
  try {
    data.value = await api(`/users/${props.id}/profile`)
  } catch (e) {
    error.value = e.message
  }
}
watch(() => props.id, load, { immediate: true })
</script>

<style scoped>
.head { display: flex; gap: 14px; align-items: center; margin: 12px 0 6px; }
.head h1 { margin: 0; }
.avatar { width: 56px; height: 56px; border-radius: 50%; display: grid; place-items: center; flex: none; font-weight: 900; font-size: 1.3rem;
  background: var(--navy); color: var(--yellow); }
h2 { margin: 18px 0 8px; }
.badges { display: flex; flex-wrap: wrap; gap: 6px; }
.ach { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px; background: var(--card); border: 1px solid var(--line); }
.ach .ico { font-size: 1.1rem; }
.ach.gold { border-color: #e0a800; } .ach.legendary { border-color: #9fe6ff; box-shadow: 0 0 8px rgb(159 230 255 / 0.5); }
.bar { height: 10px; background: var(--line); border-radius: 6px; overflow: hidden; margin-bottom: 10px; }
.bar span { display: block; height: 100%; background: linear-gradient(90deg, var(--navy), var(--yellow)); }
.tabs { flex-wrap: wrap; }
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }
@media (min-width: 560px) { .grid { grid-template-columns: repeat(5, minmax(0, 1fr)); } }
.cell { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.dots { display: flex; justify-content: center; gap: 4px; }
.dots i { width: 8px; height: 8px; border-radius: 50%; background: var(--line); }
.dots .r0.on { background: #b87333; } .dots .r1.on { background: #aeb6bf; } .dots .r2.on { background: #e0a800; }
.dots .r3.on { background: linear-gradient(135deg, #bff0ff, #ffd6f5); }
</style>
