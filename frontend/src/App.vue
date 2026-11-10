<template>
  <header v-if="store.user" class="topbar">
    <button class="menu-btn" aria-label="Apri il menu" @click="menuOpen = true">
      <span /><span /><span />
    </button>
    <router-link to="/" class="brand">
      <img :src="logo" alt="" @error="logo = '/favicon.png'" />
      <span>FantaGazze</span>
    </router-link>
    <router-link to="/profilo" class="balance">{{ formatPoints(store.user.balance) }} pt</router-link>
  </header>

  <div v-if="store.rules?.prova" class="prova">Modalità prova · dati finti</div>
  <SideMenu v-if="store.user" :open="menuOpen" @close="menuOpen = false" />
  <IntroGuide v-if="store.user && store.showIntro" @close="closeIntro" />
  <MultipleSlip v-if="store.user" @placed="onMultiple" />
  <UnlockPopup />
  <div v-if="toast" class="toast">{{ toast }}</div>

  <router-view />

  <nav v-if="store.user" class="bottom-nav">
    <router-link to="/" :class="{ active: $route.path === '/' || $route.path.startsWith('/partite') }">
      <span class="ico">🏐</span>Partite
    </router-link>
    <router-link to="/scommesse"><span class="ico">🎟️</span>Giocate</router-link>
    <router-link to="/classifica"><span class="ico">🏆</span>Classifica</router-link>
    <router-link to="/squadra"><span class="ico">👥</span>Squadra</router-link>
    <router-link to="/profilo"><span class="ico">👤</span>Profilo</router-link>
  </nav>
</template>

<script setup>
import { ref } from 'vue'
import { closeIntro, refreshMe, store, formatPoints } from './api'
import IntroGuide from './components/IntroGuide.vue'
import MultipleSlip from './components/MultipleSlip.vue'
import UnlockPopup from './components/UnlockPopup.vue'
import { checkAchievements } from './achievements'
import SideMenu from './components/SideMenu.vue'

const menuOpen = ref(false)
const toast = ref('')
function onMultiple() {
  toast.value = 'Multipla giocata! La trovi in «Giocate».'
  refreshMe()
  checkAchievements(true)
  setTimeout(() => (toast.value = ''), 3500)
}
const logo = ref('/brand/logo-tondo.png') // stemma della squadra, se c'è
</script>

<style scoped>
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
