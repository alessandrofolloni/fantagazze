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

      <!-- scambio: 10 doppioni di una rarità = 1 figurina nuova di quella rarità -->
      <div v-if="album.exchange" class="card swap">
        <div class="row between"><b>🔁 Scambia i doppioni</b><span class="small muted">{{ album.exchange_cost }} doppioni = 1 nuova</span></div>
        <div v-for="e in album.exchange" :key="e.rarity" class="swap-row" :class="`r${e.rarity}`">
          <span class="lbl"><i />{{ album.rarities[e.rarity].label }}</span>
          <div class="sbar"><span :style="{ width: `${Math.min(100, (100 * e.dupes) / album.exchange_cost)}%` }" /></div>
          <span class="small cnt">{{ e.missing ? `${Math.min(e.dupes, album.exchange_cost)}/${album.exchange_cost}` : 'completa' }}</span>
          <button class="btn-small" :class="canSwap(e) ? 'btn-yellow' : 'btn-light'" :disabled="!canSwap(e) || swapping" @click="doSwap(e)">Scambia</button>
        </div>
        <p class="small muted">Ti dà una figurina di quella rarità che ancora non hai, a caso. Di ogni giocatore ti resta sempre almeno una copia.</p>
      </div>

      <router-link to="/scambi" class="card trades-link row">
        <span class="ico" aria-hidden="true">🤝</span>
        <span class="grow"><b>Scambia con i compagni</b><br /><span class="small muted">Un tuo doppione per un loro doppione, stessa rarità</span></span>
        <span v-if="store.user?.trades" class="badge-n">{{ store.user.trades }}</span>
        <span aria-hidden="true">›</span>
      </router-link>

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

    <!-- figurina ottenuta con lo scambio -->
    <div v-if="swapped" class="overlay swap-overlay" @click.self="swapped = null">
      <div class="swap-reveal">
        <p class="small">🔁 Scambio riuscito</p>
        <div class="swap-card"><StickerCard :player="playerById(swapped.player_id)" :rarity="swapped.rarity" is-new /></div>
        <button class="btn btn-yellow btn-block" @click="swapped = null">Bella!</button>
      </div>
    </div>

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
import { checkAchievements } from '../achievements'

const album = ref(null)
const error = ref('')
const view = ref(-1)
const detail = ref(null)

const count = (pid, r) => album.value.owned[`${pid}:${r}`] || 0
const swapping = ref(false)
const swapped = ref(null)
const canSwap = (e) => e.missing > 0 && e.dupes >= album.value.exchange_cost
const playerById = (id) => album.value.players.find((p) => p.id === id) || { name: '?' }
async function doSwap(e) {
  swapping.value = true
  error.value = ''
  try {
    const res = await api('/stickers/exchange', { method: 'POST', body: { rarity: e.rarity } })
    album.value = res.album
    swapped.value = res.card
    checkAchievements(true)
  } catch (err) {
    error.value = err.message
  } finally {
    swapping.value = false
  }
}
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
.swap-row { display: grid; grid-template-columns: 92px 1fr 52px auto; align-items: center; gap: 8px; margin-top: 10px; }
.swap-row .lbl { font-weight: 700; font-size: 0.9rem; white-space: nowrap; }
.swap-row .lbl i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; vertical-align: middle; }
.sbar { height: 8px; background: var(--line); border-radius: 5px; overflow: hidden; }
.sbar span { display: block; height: 100%; border-radius: 5px; background: #b87333; }
.swap-row.r1 .sbar span { background: #aeb6bf; } .swap-row.r2 .sbar span { background: #e0a800; }
.swap-row.r3 .sbar span { background: linear-gradient(90deg, #9fe6ff, #ffc6f0); }
.cnt { text-align: right; font-variant-numeric: tabular-nums; }
.swap-overlay { align-items: center; z-index: 60; background: radial-gradient(circle, rgb(60 20 28 / 0.9), rgb(10 6 8 / 0.95)); }
.swap-reveal { width: min(80vw, 300px); text-align: center; color: #fff; animation: popin 0.5s cubic-bezier(0.2, 0.9, 0.3, 1.3); }
.swap-card { margin: 10px 0 16px; }
@keyframes popin { from { transform: scale(0.5) rotate(-6deg); opacity: 0; } }
.trades-link { gap: 12px; align-items: center; color: inherit; }
.trades-link .ico { font-size: 1.8rem; }
.badge-n { background: #e53935; color: #fff; font-weight: 900; font-size: 0.8rem; padding: 2px 8px; border-radius: 999px; }
</style>
