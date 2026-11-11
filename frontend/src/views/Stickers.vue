<template>
  <div class="page">
    <h1>Album figurine</h1>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="!album" class="empty">{{ error ? '' : 'Caricamento…' }}</div>

    <template v-else>
      <!-- bustine: si aprono nella pagina apposta -->
      <router-link to="/bustine" class="card packs" :class="{ has: album.packs.length }">
        <div class="pack-ico" aria-hidden="true">🎴</div>
        <div class="grow">
          <b>{{ album.packs.length ? `${album.packs.length} ${album.packs.length === 1 ? 'bustina' : 'bustine'} da aprire` : 'Bustine' }}</b>
          <div class="small muted">{{ album.packs.length ? 'Vai ad aprirle' : 'Una al giorno, più una per ogni giocata vinta' }}</div>
        </div>
        <span class="btn btn-small" :class="album.packs.length ? 'btn-yellow' : 'btn-light'">{{ album.packs.length ? 'Apri' : 'Vedi' }}</span>
      </router-link>

      <!-- avanzamento -->
      <div class="card progress">
        <div class="row between"><b>Album</b><b>{{ album.distinct }}/{{ album.total }}</b></div>
        <div class="bar"><span :style="{ width: `${pct}%` }" /></div>
        <div class="rar small">
          <span v-for="(r, i) in album.rarities" :key="r.key" :class="`r${i}`">
            <i />{{ r.label }} {{ ownedOf(i) }}/{{ album.players.length }} <span class="muted">· circa {{ Math.round(r.chance) }}%</span>
          </span>
        </div>
      </div>

      <div class="tabs">
        <button :class="{ active: view === -1 }" @click="view = -1">Giocatori</button>
        <button v-for="(r, i) in album.rarities" :key="r.key" :class="{ active: view === i }" @click="view = i">{{ r.label }}</button>
      </div>

      <!-- per giocatore: la carta più rara trovata, sotto i 4 pallini -->
      <div v-if="view === -1" class="grid">
        <button v-for="p in album.players" :key="p.id" class="cell" @click="detail = p">
          <StickerCard :player="p" :rarity="best(p.id)" :owned="best(p.id) >= 0" :count="count(p.id, best(p.id))" small />
          <span class="dots"><i v-for="r in 4" :key="r" :class="[`r${r - 1}`, { on: count(p.id, r - 1) }]" /></span>
        </button>
      </div>
      <!-- per rarità -->
      <div v-else class="grid">
        <button v-for="p in album.players" :key="p.id" class="cell" @click="detail = p">
          <StickerCard :player="p" :rarity="view" :owned="count(p.id, view) > 0" :count="count(p.id, view)" small />
        </button>
      </div>
      <p class="small muted">Senza foto il giocatore ha l'avatar grigio finché l'admin non carica la sua figurina. Rarità: bronzo, argento, oro e platino, sempre più difficili da trovare.</p>
      <router-link to="/obiettivi" class="small"><u>Obiettivi della collezione</u></router-link>
    </template>

    <!-- le 4 figurine di un giocatore -->
    <div v-if="detail" class="overlay" @click.self="detail = null">
      <div class="sheet">
        <div class="row between"><h2 class="tight">{{ detail.name }}</h2><button class="btn-light btn-small" @click="detail = null">Chiudi</button></div>
        <div class="four">
          <StickerCard v-for="r in 4" :key="r" :player="detail" :rarity="r - 1" :owned="count(detail.id, r - 1) > 0" :count="count(detail.id, r - 1)" />
        </div>
      </div>
    </div>

  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, store } from '../api'
import StickerCard from '../components/StickerCard.vue'

const album = ref(null)
const error = ref('')
const view = ref(-1)
const detail = ref(null)

const count = (pid, r) => album.value.owned[`${pid}:${r}`] || 0
const best = (pid) => [3, 2, 1, 0].find((r) => count(pid, r) > 0) ?? -1
const ownedOf = (r) => album.value.players.filter((p) => count(p.id, r) > 0).length
const pct = computed(() => (album.value.total ? Math.round((100 * album.value.distinct) / album.value.total) : 0))

function setPacks(n) {
  if (store.user) store.user.packs = n
}
async function load() {
  try {
    album.value = await api('/stickers')
    setPacks(album.value.packs.length)
  } catch (e) {
    error.value = e.message
  }
}
onMounted(load)
</script>

<style scoped>
.packs { display: flex; align-items: center; gap: 12px; color: inherit; }
.packs.has { border: 2px solid var(--yellow); background: linear-gradient(135deg, color-mix(in srgb, var(--yellow) 18%, var(--card)), var(--card)); }
.pack-ico { font-size: 2rem; }
.packs.has .pack-ico { animation: bob 1.4s ease-in-out infinite; }
.bar { height: 10px; background: var(--line); border-radius: 6px; overflow: hidden; margin: 8px 0; }
.bar span { display: block; height: 100%; background: linear-gradient(90deg, var(--navy), var(--yellow)); }
.rar { display: flex; flex-wrap: wrap; gap: 6px 14px; }
.rar i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }
.r0 i, .dots .r0.on { background: #b87333; }
.r1 i, .dots .r1.on { background: #aeb6bf; }
.r2 i, .dots .r2.on { background: #e0a800; }
.r3 i, .dots .r3.on { background: linear-gradient(135deg, #bff0ff, #ffd6f5); box-shadow: 0 0 4px #9fe6ff; }
.tabs { flex-wrap: wrap; }
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
@media (min-width: 560px) { .grid { grid-template-columns: repeat(5, minmax(0, 1fr)); } }
.cell { background: none; border: 0; padding: 0; display: flex; flex-direction: column; gap: 4px; min-width: 0; color: inherit; }
.dots { display: flex; justify-content: center; gap: 4px; }
.dots i { width: 8px; height: 8px; border-radius: 50%; background: var(--line); }
.overlay { position: fixed; inset: 0; z-index: 40; background: rgb(0 0 0 / 0.5); display: flex; align-items: flex-end; justify-content: center; }
.sheet { width: 100%; max-width: 640px; max-height: 90vh; overflow-y: auto; background: var(--card); border-radius: 20px 20px 0 0; padding: 16px 16px calc(16px + env(safe-area-inset-bottom)); }
.tight { margin: 0; }
.four { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 12px; }
@media (min-width: 560px) { .four { grid-template-columns: repeat(4, minmax(0, 1fr)); } .overlay { align-items: center; } .sheet { border-radius: 20px; } }
@keyframes bob { 50% { transform: translateY(-4px) rotate(-6deg); } }
</style>
