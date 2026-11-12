<template>
  <header v-if="store.user" class="topbar">
    <!-- nelle pagine interne una freccia per tornare indietro: nell'app installata (iPhone) non c'è il tasto del browser -->
    <button v-if="!isMain" class="back-btn" aria-label="Torna indietro" @click="goBack">‹</button>
    <button v-else class="menu-btn" aria-label="Apri il menu" @click="menuOpen = true">
      <span /><span /><span />
    </button>
    <router-link to="/" class="brand" @click="crestClick">
      <!-- segreto: tenere premuto lo stemma per 3 secondi -->
      <img :src="logo" alt="" draggable="false" @error="logo = '/favicon.png'"
        @pointerdown="crestDown" @pointerup="crestUp" @pointerleave="crestUp" @contextmenu.prevent />
      <span>FantaGazze</span>
    </router-link>
    <router-link v-if="feature('bets')" to="/profilo" class="balance">{{ formatPoints(store.user.balance) }} pt</router-link>
  </header>

  <div v-if="store.rules?.prova" class="prova">Modalità prova · dati finti</div>
  <SideMenu v-if="store.user" :open="menuOpen" @close="menuOpen = false" />
  <IntroGuide v-if="store.user && store.showIntro" @close="closeIntro" />
  <MultipleSlip v-if="store.user" @placed="onMultiple" />
  <UnlockPopup />
  <WhatsNew />
  <div v-if="toast" class="toast">{{ toast }}</div>

  <router-view />

  <!-- barra in basso: le partite, le due parti "fanta" (scommesse, figurine) se accese, la squadra e il profilo.
       Lo scout e l'admin stanno nel menu laterale, a parte. -->
  <nav v-if="store.user" class="bottom-nav">
    <router-link to="/" :class="{ active: $route.path === '/' || $route.path.startsWith('/partite') }" @click="ballTap">
      <span class="ico">🏐</span>Partite
    </router-link>
    <router-link v-if="feature('bets')" to="/scommesse" :class="{ active: inSection(FANTA) }">
      <span class="ico">🎟️</span>Fanta
    </router-link>
    <router-link v-if="feature('stickers')" to="/figurine" :class="{ active: inSection(STICKERS) }">
      <span class="ico">🃏<i v-if="store.user.packs || store.user.trades" class="dot" /></span>Figurine
    </router-link>
    <router-link to="/squadra"><span class="ico">👥</span>Squadra</router-link>
    <router-link to="/profilo"><span class="ico">👤</span>Profilo</router-link>
  </nav>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { foundEgg, romeHour } from './eggs'
import { useRoute, useRouter } from 'vue-router'
import { closeIntro, feature, refreshMe, store, formatPoints } from './api'
import IntroGuide from './components/IntroGuide.vue'
import MultipleSlip from './components/MultipleSlip.vue'
import UnlockPopup from './components/UnlockPopup.vue'
import WhatsNew from './components/WhatsNew.vue'
import { checkAchievements } from './achievements'
import SideMenu from './components/SideMenu.vue'

const menuOpen = ref(false)
const route = useRoute()
const router = useRouter()
// pagine principali (quelle della barra in basso): lì c'è il menu, altrove la freccia indietro
const MAIN = ['/', '/scommesse', '/classifica', '/squadra', '/profilo']
const isMain = computed(() => MAIN.includes(route.path))
// pagina "di sopra" quando non c'è una pagina precedente (link aperto da una notifica o da WhatsApp)
function parentOf(path) {
  if (path.startsWith('/admin/partite/')) return '/admin/partite'
  if (path.startsWith('/admin')) return '/'
  if (path.startsWith('/scout/')) return '/scout'
  if (path.startsWith('/squadra/')) return '/squadra'
  return '/'
}
function goBack() {
  if (window.history.state?.back) router.back()
  else router.replace(parentOf(route.path))
}
const toast = ref('')
const notify = (text) => {
  toast.value = text
  setTimeout(() => (toast.value = ''), 3500)
}
const FANTA = ['/scommesse', '/classifica', '/obiettivi']
const STICKERS = ['/figurine', '/bustine', '/scambi']
const inSection = (paths) => paths.includes(route.path)

// segreti: stemma tenuto premuto 3 secondi, 7 tocchi di fila sul pallone, app aperta tra le 3 e le 4 di notte
let crestTimer = null
let crestFired = false
function crestDown() {
  crestFired = false
  crestTimer = setTimeout(() => {
    crestFired = true
    foundEgg('crest', notify)
  }, 3000)
}
function crestUp() {
  clearTimeout(crestTimer)
}
function crestClick(e) {
  if (crestFired) e.preventDefault() // dopo il segreto non si cambia pagina
}
let taps = []
function ballTap() {
  const now = Date.now()
  taps = [...taps.filter((t) => now - t < 4000), now]
  if (taps.length >= 7) {
    taps = []
    foundEgg('ball', notify)
  }
}
onMounted(() => {
  setTimeout(() => {
    if (store.user && romeHour() === 3) foundEgg('night', notify)
  }, 2000)
})
function onMultiple() {
  toast.value = 'Multipla giocata! La trovi in «Giocate».'
  refreshMe()
  checkAchievements(true)
  setTimeout(() => (toast.value = ''), 3500)
}
const logo = ref('/brand/logo-tondo.png') // stemma della squadra, se c'è
</script>

<style scoped>
.bottom-nav .ico { position: relative; }
.bottom-nav .dot { position: absolute; top: -2px; right: -6px; width: 8px; height: 8px; border-radius: 50%; background: var(--red); }
.brand img { -webkit-touch-callout: none; user-select: none; }
.back-btn {
  width: 40px;
  height: 40px;
  padding: 0;
  font-size: 2rem;
  line-height: 1;
  font-weight: 400;
  background: transparent;
  color: inherit;
  display: flex;
  align-items: center;
  justify-content: center;
}
.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: calc(10px + env(safe-area-inset-top)) 16px 10px;
  background: var(--navy);
  color: #fff;
}
.brand { display: flex; align-items: center; gap: 8px; font-weight: 800; font-size: 1.05rem; flex: 1; }
.brand img { width: 30px; height: 30px; border-radius: 50%; object-fit: cover; }
.balance {
  background: var(--yellow);
  color: var(--navy);
  font-weight: 800;
  padding: 6px 12px;
  border-radius: 999px;
  font-variant-numeric: tabular-nums;
}
.toast {
  position: fixed;
  left: 16px;
  right: 16px;
  bottom: calc(var(--nav-h) + 16px + env(safe-area-inset-bottom));
  z-index: 60;
  max-width: 600px;
  margin: 0 auto;
  background: var(--green);
  color: #fff;
  font-weight: 600;
  padding: 12px 14px;
  border-radius: 12px;
  text-align: center;
}
.prova {
  background: var(--yellow);
  color: var(--navy);
  text-align: center;
  font-size: 0.75rem;
  font-weight: 800;
  padding: 3px;
}
.menu-btn {
  width: 36px;
  height: 36px;
  padding: 8px;
  margin-left: -8px;
  background: transparent;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.menu-btn span { display: block; height: 2px; width: 100%; background: #fff; border-radius: 2px; }
.bottom-nav {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  z-index: 10;
  display: flex;
  background: var(--card);
  border-top: 1px solid var(--line);
  padding-bottom: env(safe-area-inset-bottom);
}
.bottom-nav a {
  flex: 1;
  height: var(--nav-h);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  font-size: 0.7rem;
  font-weight: 600;
  color: var(--muted);
}
.bottom-nav .ico { font-size: 1.3rem; line-height: 1.3; filter: grayscale(1); opacity: 0.7; }
.bottom-nav a.router-link-exact-active, .bottom-nav a.active { color: var(--navy-2); }
.bottom-nav a.router-link-exact-active .ico, .bottom-nav a.active .ico { filter: none; opacity: 1; }
@media (prefers-color-scheme: dark) {
  .bottom-nav a.router-link-exact-active, .bottom-nav a.active { color: var(--yellow); }
}
</style>
