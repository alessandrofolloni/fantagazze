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
    <router-link v-if="feature('bets')" to="/profilo" class="balance" :class="{ bump }"><Coin />{{ formatPoints(store.user.balance) }} {{ currencyName() }}</router-link>
  </header>

  <div v-if="store.rules?.prova" class="prova">Modalità prova · dati finti</div>
  <SideMenu v-if="store.user" :open="menuOpen" @close="menuOpen = false" />
  <IntroGuide v-if="store.user && store.showIntro" @close="closeIntro" />
  <MultipleSlip v-if="store.user" @placed="onMultiple" />
  <UnlockPopup />
  <WhatsNew />
  <div v-if="toast" class="toast">{{ toast }}</div>

  <!-- le pagine della barra in basso scorrono di lato, nella direzione del tocco -->
  <router-view v-slot="{ Component, route: r }">
    <Transition :name="navDir" mode="out-in" @after-leave="afterLeave">
      <component :is="Component" :key="r.path" />
    </Transition>
  </router-view>

  <!-- barra in basso: Partite, Fanta, Home (al centro, in rilievo), Figurine, Profilo.
       Squadra, classifica e obiettivi si raggiungono dalla Home; lo scout e l'admin dal menu laterale. -->
  <nav v-if="store.user" class="bottom-nav">
    <router-link to="/partite" :class="{ active: route.path === '/partite' || route.path.startsWith('/partite/') }" @click="ballTap">
      <NavIcon name="partite" />Partite
    </router-link>
    <router-link v-if="feature('bets')" to="/scommesse" :class="{ active: inSection(FANTA) }">
      <NavIcon name="fanta" />Fanta
    </router-link>
    <router-link to="/" class="center" :class="{ active: route.path === '/' }">
      <span class="orb"><NavIcon name="home" /></span>Home
    </router-link>
    <router-link v-if="feature('stickers')" to="/figurine" :class="{ active: inSection(STICKERS) }">
      <span class="wrap"><NavIcon name="figurine" /><i v-if="store.user.packs || store.user.trades" class="dot" /></span>Figurine
    </router-link>
    <router-link to="/profilo" :class="{ active: route.path === '/profilo' }"><NavIcon name="profilo" />Profilo</router-link>
  </nav>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { foundEgg, romeHour } from './eggs'
import { useRoute, useRouter } from 'vue-router'
import { pageLeft } from './router'
import { closeIntro, feature, refreshMe, store, formatPoints, currencyName } from './api'
import Coin from './components/Coin.vue'
import IntroGuide from './components/IntroGuide.vue'
import MultipleSlip from './components/MultipleSlip.vue'
import UnlockPopup from './components/UnlockPopup.vue'
import WhatsNew from './components/WhatsNew.vue'
import { checkAchievements } from './achievements'
import SideMenu from './components/SideMenu.vue'
import NavIcon from './components/NavIcon.vue'

const menuOpen = ref(false)
const route = useRoute()
const router = useRouter()
// pagine principali (quelle della barra in basso): lì c'è il menu, altrove la freccia indietro
const MAIN = ['/', '/partite', '/scommesse', '/figurine', '/profilo']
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
// il saldo in testata fa un piccolo rimbalzo quando cambia
const bump = ref(false)
watch(() => store.user?.balance, (n, o) => {
  if (o === undefined || n === o) return
  bump.value = false
  requestAnimationFrame(() => (bump.value = true))
  setTimeout(() => (bump.value = false), 600)
})
const toast = ref('')
const notify = (text) => {
  toast.value = text
  setTimeout(() => (toast.value = ''), 3500)
}
const FANTA = ['/scommesse', '/classifica', '/obiettivi']
// posizione di ogni sezione nella barra: serve a far scorrere la pagina dalla parte giusta
const TAB = { '/partite': 0, '/scommesse': 1, '/classifica': 1, '/obiettivi': 1, '/': 2, '/figurine': 3, '/bustine': 3, '/scambi': 3, '/profilo': 4 }
const navDir = ref('fade')
function afterLeave() {
  pageLeft.resolve?.()
  pageLeft.resolve = null
}
router.beforeEach((to, from) => {
  const a = TAB[from.path]
  const b = TAB[to.path]
  navDir.value = a === undefined || b === undefined || a === b ? 'fade' : b > a ? 'slide-left' : 'slide-right'
})
const STICKERS = ['/figurine', '/bustine', '/scambi']
const inSection = (paths) => paths.includes(route.path) || (paths === STICKERS && route.path.startsWith('/figurine/'))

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
  background: linear-gradient(135deg, color-mix(in srgb, var(--navy) 92%, black), var(--navy-2));
  color: #fff;
  box-shadow: 0 8px 24px -12px color-mix(in srgb, var(--navy) 70%, black);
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
  background: linear-gradient(180deg, color-mix(in srgb, var(--yellow) 65%, white), var(--yellow));
  box-shadow: 0 1px 0 rgb(255 255 255 / 0.55) inset, 0 4px 10px -4px rgb(0 0 0 / 0.45);
  transition: transform 0.2s var(--spring);
}
.balance.bump { animation: pop 0.5s var(--spring); }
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
  background: color-mix(in srgb, var(--card) 82%, transparent);
  -webkit-backdrop-filter: saturate(1.6) blur(16px);
  backdrop-filter: saturate(1.6) blur(16px);
  border-top: 1px solid color-mix(in srgb, var(--line) 70%, transparent);
  box-shadow: 0 -10px 30px -18px rgb(60 20 25 / 0.35);
  padding-bottom: env(safe-area-inset-bottom);
}
.bottom-nav a {
  flex: 1;
  height: var(--nav-h);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  font-size: 0.7rem;
  font-weight: 600;
  color: var(--muted);
  transition: color 0.2s;
}
.bottom-nav .nav-icon { transition: transform 0.25s cubic-bezier(0.3, 1.6, 0.5, 1); }
.bottom-nav a.active { color: var(--navy-2); }
.bottom-nav a.active .nav-icon { transform: translateY(-3px) scale(1.15); }
.bottom-nav .wrap { position: relative; display: block; }
.bottom-nav .wrap .dot { top: -2px; right: -6px; }
/* Home: tondo in rilievo al centro, che rimbalza quando ci si arriva */
.bottom-nav a.center { flex: 1.15; position: relative; overflow: visible; }
.bottom-nav .orb {
  display: grid; place-items: center; width: 54px; height: 54px; margin-top: -26px; border-radius: 50%; color: #fff;
  background: radial-gradient(circle at 30% 25%, #c9503f, #7a1f2b 70%); border: 3px solid var(--yellow);
  box-shadow: 0 6px 14px rgb(122 31 43 / 0.45); transition: transform 0.3s cubic-bezier(0.3, 1.8, 0.5, 1);
}
.bottom-nav a.center .nav-icon { transform: none; }
.bottom-nav a.center.active .orb { animation: orb-pop 0.45s cubic-bezier(0.3, 1.8, 0.5, 1); }
.bottom-nav a.center.active { color: var(--navy-2); }
@keyframes orb-pop { 0% { transform: scale(0.8); } 60% { transform: scale(1.18); } 100% { transform: scale(1); } }
@media (prefers-color-scheme: dark) {
  .bottom-nav a.active { color: var(--yellow); }
}
/* cambio pagina: la vecchia sfuma in un lampo, poi la nuova entra scivolando (dal lato del tocco, o dal basso) */
.slide-left-leave-active, .slide-right-leave-active, .fade-leave-active {
  transition: opacity 0.09s linear; pointer-events: none;
}
.slide-left-enter-active, .slide-right-enter-active, .fade-enter-active {
  transition: transform 0.26s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.2s ease-out;
}
.slide-left-leave-to, .slide-right-leave-to, .fade-leave-to { opacity: 0; }
.slide-left-enter-from { transform: translate3d(22px, 0, 0); opacity: 0; }
.slide-right-enter-from { transform: translate3d(-22px, 0, 0); opacity: 0; }
.fade-enter-from { transform: translate3d(0, 8px, 0); opacity: 0; }
@media (prefers-reduced-motion: reduce) {
  .slide-left-enter-active, .slide-left-leave-active, .slide-right-enter-active, .slide-right-leave-active, .fade-enter-active, .fade-leave-active, .bottom-nav .orb { transition: none; animation: none; }
}
</style>
