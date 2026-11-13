<template>
  <!-- Bustine: a tutto schermo, la bustina al centro e sotto il pulsante per aprirla
       o, se non ce ne sono, il conto alla rovescia per quella del giorno dopo. -->
  <div ref="root" class="packs-page" :style="{ '--avail': avail }">
    <div class="rays" aria-hidden="true" />
    <router-link to="/figurine" class="to-album">🃏 Album</router-link>

    <div v-if="error" class="error msg">{{ error }}</div>
    <div v-else-if="!album" class="loading">Caricamento…</div>

    <template v-else>
      <div class="count" :class="{ zero: !available }">
        <b>{{ available }}</b> {{ available === 1 ? 'bustina da aprire' : 'bustine da aprire' }}
      </div>
      <!-- la bustina prende lo spazio che resta: la pagina non scorre mai -->
      <div class="pack-zone">
        <div class="pack" :class="{ off: !available }" @click="available && open()">
          <PackArt :subtitle="nextTheme ? 'Edizione limitata' : `${album.pack_size} figurine`" :theme="nextTheme" :idle="!!available" />
          <span v-if="available > 1" class="stack-n">×{{ available }}</span>
        </div>
      </div>
      <button class="info-btn" @click="oddsOpen = true">ℹ️ Probabilità</button>
      <p v-if="album.pending_cap && available >= album.pending_cap" class="why cap">
        ⏸️ Hai {{ available }} bustine in attesa (il massimo è {{ album.pending_cap }}): aprine una per ricevere le prossime.
      </p>
      <p v-if="available" class="why">{{ { win: '🏆 ', gift: '🎁 ', exp: '✨ ' }[album.packs[0].reason] || '📅 ' }}{{ album.packs[0].note }}</p>

      <button v-if="available" class="open-btn" @click="open">Apri</button>
      <div v-else class="wait">
        <span>Prossima bustina tra</span>
        <b>{{ countdown }}</b>
        <small>Una bustina ogni giorno, più una per ogni giocata vinta. Se ne accumulano al massimo {{ album.pending_cap }}.</small>
        <small>In ogni bustina {{ album.pack_size }} {{ album.pack_size === 1 ? 'figurina' : 'figurine' }} di giocatori diversi: le prime quasi sempre bronzo o argento, le ultime con più possibilità di oro e platino.</small>
      </div>
    </template>

    <PackOdds v-if="oddsOpen && album" :album="album" @close="oddsOpen = false" />
    <PackOpener v-if="opening" :key="opening.id" :pack="opening" :players="album.players" :size="album.pack_size"
      :more="available" :theme="themeOf(opening)" @opened="onOpened" @again="open" @close="opening = null" />
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { api, store } from '../api'
import { checkAchievements } from '../achievements'
import PackArt from '../components/PackArt.vue'
import PackOdds from '../components/PackOdds.vue'
import PackOpener from '../components/PackOpener.vue'

const album = ref(null)
const error = ref('')
const opening = ref(null)
const oddsOpen = ref(false)
const now = ref(Date.now())
const available = computed(() => album.value?.packs.length || 0)
// bustine speciali delle espansioni: grafica a tema
const themeOf = (pack) => (pack?.expansion_id ? album.value?.expansions?.find((e) => e.id === pack.expansion_id)?.theme || 'speciale' : '')
const nextTheme = computed(() => themeOf(album.value?.packs[0]))

const countdown = computed(() => {
  const ms = Math.max(0, new Date(album.value?.next_daily_at || 0) - now.value)
  const h = Math.floor(ms / 3600e3)
  const m = Math.floor((ms % 3600e3) / 60e3)
  const s = Math.floor((ms % 60e3) / 1000)
  return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
})

async function load() {
  try {
    album.value = await api('/stickers')
    if (store.user) store.user.packs = album.value.packs.length
  } catch (e) {
    error.value = e.message
  }
}
function open() {
  opening.value = album.value.packs[0] || null
}
function onOpened(next) {
  album.value = next
  if (store.user) store.user.packs = next.packs.length
  checkAchievements(true)
}

let timer
onMounted(() => {
  load()
  // allo scoccare della mezzanotte arriva la bustina nuova: si ricarica da sola
  timer = setInterval(() => {
    now.value = Date.now()
    if (album.value && !available.value && new Date(album.value.next_daily_at) <= now.value) load()
  }, 1000)
})
onUnmounted(() => clearInterval(timer))

// pagina ferma: alta esattamente quanto lo spazio tra la barra in alto e quella in basso, mai di più
const root = ref(null)
const avail = ref('')
function lock() {
  document.body.classList.add('no-scroll')
  window.scrollTo(0, 0)
}
function measure() {
  const nav = document.querySelector('.bottom-nav')
  if (!root.value || !nav) return
  const top = root.value.getBoundingClientRect().top + window.scrollY
  avail.value = `${Math.max(300, Math.floor(nav.getBoundingClientRect().top - top))}px`
}
onMounted(() => {
  lock()
  measure()
  setTimeout(measure, 300)
  window.addEventListener('resize', measure)
  window.addEventListener('orientationchange', measure)
  window.visualViewport?.addEventListener('resize', measure)
})
onUnmounted(() => {
  document.body.classList.remove('no-scroll')
  window.removeEventListener('resize', measure)
  window.removeEventListener('orientationchange', measure)
  window.visualViewport?.removeEventListener('resize', measure)
})
// apertura e probabilità tolgono il blocco quando si chiudono: lo rimetto
watch([opening, oddsOpen], () => setTimeout(lock, 0))
</script>

<style scoped>
.packs-page {
  position: relative; height: calc(100dvh - 190px); height: var(--avail, calc(100dvh - 190px)); overflow: hidden; touch-action: none;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: clamp(6px, 1.5dvh, 14px);
  padding: 44px 16px 8px; color: #fff;
  background: linear-gradient(150deg, #f4f1ec 0 30%, #e6e1da 30% 31%, #f4f1ec 31% 62%, #e6e1da 62% 63%, #f4f1ec 63%);
}
@media (prefers-color-scheme: dark) {
  .packs-page { background: linear-gradient(150deg, #1d1416 0 30%, #2a1d20 30% 31%, #1d1416 31% 62%, #2a1d20 62% 63%, #1d1416 63%); }
}
.rays { position: absolute; left: 50%; top: 44%; width: 160vmax; height: 160vmax; margin: -80vmax 0 0 -80vmax; pointer-events: none;
  background: repeating-conic-gradient(rgb(217 168 69 / 0.14) 0 6deg, transparent 6deg 18deg);
  mask: radial-gradient(circle, #000 0, transparent 45%); -webkit-mask: radial-gradient(circle, #000 0, transparent 45%);
  animation: spin 30s linear infinite; }
.to-album { position: absolute; top: 12px; right: 14px; z-index: 2; background: var(--card); color: var(--text); border-radius: 999px; padding: 6px 12px; font-weight: 700; font-size: 0.85rem; box-shadow: 0 2px 8px rgb(0 0 0 / 0.15); }
.loading, .msg { position: relative; color: var(--muted); }
.count { position: relative; color: var(--text); font-size: 1rem; font-weight: 600; }
.count b { font-size: 1.6rem; color: var(--navy); margin-right: 2px; }
@media (prefers-color-scheme: dark) { .count b { color: var(--yellow); } }
.count.zero b { color: var(--muted); }
.pack-zone { flex: 1 1 0; min-height: 0; width: 100%; display: flex; align-items: center; justify-content: center; container-type: size; }
.pack { position: relative; width: min(56vw, 280px, 32dvh); width: min(62vw, 280px, calc(100cqh * 5 / 7)); cursor: pointer; }
.pack.off { filter: grayscale(0.85) brightness(0.9); opacity: 0.6; cursor: default; }
.stack-n { position: absolute; top: 4%; right: -2%; background: #e53935; color: #fff; font-weight: 900; padding: 4px 10px; border-radius: 999px; box-shadow: 0 3px 10px rgb(0 0 0 / 0.3); }
.info-btn { position: relative; background: var(--card); color: var(--text); border: 1px solid var(--line); border-radius: 999px; padding: 6px 14px; font-weight: 700; font-size: 0.85rem; }
.why.cap { color: var(--amber-text, #b26a00); font-weight: 700; }
.why { position: relative; margin: 0; color: var(--muted); font-size: 0.85rem; text-align: center; max-width: 320px; }
.open-btn {
  position: relative; width: min(80vw, 320px); padding: 16px; border-radius: 16px; font-size: 1.25rem; font-weight: 900;
  letter-spacing: 0.06em; text-transform: uppercase; color: #2a1a00; border: 0;
  background: linear-gradient(110deg, #c9a227, #ffe58a 45%, #d9a845 60%, #f5d672); background-size: 200% 100%;
  box-shadow: 0 6px 18px rgb(201 162 39 / 0.45); animation: pulse 1.6s ease-in-out infinite, slide 3s linear infinite;
}
.wait { position: relative; display: flex; flex-direction: column; align-items: center; gap: 2px; color: var(--text); }
.wait b { font-size: clamp(1.6rem, 5dvh, 2.2rem); font-weight: 900; font-variant-numeric: tabular-nums; letter-spacing: 0.04em; }
.wait small { color: var(--muted); }
@media (max-height: 720px) { .wait small:last-child { display: none; } }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes pulse { 50% { transform: scale(1.04); } }
@keyframes slide { to { background-position: -200% 0; } }
@media (prefers-reduced-motion: reduce) { .rays, .open-btn { animation: none !important; } }
</style>
