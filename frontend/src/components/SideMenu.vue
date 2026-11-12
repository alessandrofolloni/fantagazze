<template>
  <Transition name="fade">
    <div v-if="open" class="backdrop" @click="$emit('close')" />
  </Transition>
  <Transition name="slide">
    <aside v-if="open" class="drawer" aria-label="Menu">
      <div class="who">
        <b>{{ store.user.name }}</b>
        <span v-if="feature('bets')" class="small">{{ formatPoints(store.user.balance) }} pt</span>
      </div>

      <nav @click="onNav">
        <router-link to="/" exact-active-class="active">🏐 Partite</router-link>
        <router-link to="/squadra">👥 Squadra e statistiche</router-link>

        <!-- le due parti "fanta", separate dallo scout -->
        <template v-if="feature('bets')">
          <div class="section">Fantavolley</div>
          <router-link to="/scommesse">🎟️ Le mie giocate</router-link>
          <router-link to="/classifica">🏆 Classifica</router-link>
          <router-link to="/obiettivi">🏅 Obiettivi</router-link>
        </template>
        <template v-if="feature('stickers')">
          <div class="section">Figurine</div>
          <router-link to="/figurine">🃏 Album</router-link>
          <router-link to="/bustine">🎴 Bustine<span v-if="store.user.packs" class="count">{{ store.user.packs }}</span></router-link>
          <router-link to="/scambi">🤝 Scambi<span v-if="store.user.trades" class="count">{{ store.user.trades }}</span></router-link>
          <router-link v-if="!feature('bets')" to="/obiettivi">🏅 Obiettivi</router-link>
        </template>

        <template v-if="store.user.can_scout && feature('scout')">
          <div class="section">Scout</div>
          <router-link to="/scout">📋 Scout partite</router-link>
        </template>

        <template v-if="store.user.is_admin">
          <div class="section">Admin</div>
          <router-link to="/admin/partite">🗓️ Partite e referti</router-link>
          <router-link to="/admin/giocatori">🧍 Giocatori</router-link>
          <router-link to="/admin/avversari">🛡️ Avversari</router-link>
          <router-link to="/admin/utenti">🔑 Utenti e permessi</router-link>
          <router-link v-if="feature('stickers')" to="/admin/espansioni">🌟 Espansioni figurine</router-link>
          <router-link to="/admin/funzioni">⚙️ Funzioni dell'app</router-link>
          <router-link to="/admin/novita">📝 Novità<span v-if="unread" class="dot" /></router-link>
        </template>
      </nav>

      <div class="footer-links" @click="onNav">
        <router-link to="/profilo">👤 Profilo</router-link>
        <a href="#" @click.prevent="store.showIntro = true">❓ Come funziona</a>
        <router-link v-if="store.rules?.feedback" to="/segnala">✉️ Segnala un problema</router-link>
      </div>
      <button class="btn-light logout" @click="doLogout">Esci</button>
    </aside>
  </Transition>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { feature, formatPoints, logout, store } from '../api'
import { hasUnread } from '../changelog'

const props = defineProps({ open: Boolean })
const emit = defineEmits(['close'])
const router = useRouter()
// ricalcolato a ogni apertura del menu: sparisce dopo aver letto le novità
const unread = ref(hasUnread())
watch(() => props.open, () => (unread.value = hasUnread()))

function onNav(e) {
  if (e.target.closest('a')) emit('close')
}

function doLogout() {
  emit('close')
  logout()
  router.push('/login')
}
</script>

<style scoped>
.backdrop { position: fixed; inset: 0; z-index: 30; background: rgb(0 0 0 / 0.45); }
.drawer {
  position: fixed;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 31;
  width: min(300px, 84vw);
  display: flex;
  flex-direction: column;
  background: var(--card);
  padding: calc(16px + env(safe-area-inset-top)) 12px calc(16px + env(safe-area-inset-bottom));
  overflow-y: auto;
  box-shadow: 4px 0 24px rgb(0 0 0 / 0.2);
}
.who { display: flex; flex-direction: column; padding: 4px 10px 14px; border-bottom: 1px solid var(--line); margin-bottom: 8px; }
.who .small { color: var(--muted); }
nav { display: flex; flex-direction: column; gap: 2px; flex: 1; }
nav a { padding: 11px 10px; border-radius: 10px; font-weight: 600; }
nav a.router-link-active:not([href='/']), nav a.active { background: var(--line); }
.section {
  margin: 14px 10px 4px;
  font-size: 0.75rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
}
.logout { margin-top: 12px; }
.footer-links { display: flex; flex-direction: column; gap: 2px; border-top: 1px solid var(--line); padding-top: 8px; margin-top: 8px; }
.footer-links a { padding: 9px 10px; border-radius: 10px; font-weight: 600; font-size: 0.92rem; color: var(--muted); }
.fade-enter-active, .fade-leave-active { transition: opacity 0.2s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
.slide-enter-active, .slide-leave-active { transition: transform 0.22s ease; }
.slide-enter-from, .slide-leave-to { transform: translateX(-100%); }
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: var(--red); margin-left: 6px; vertical-align: middle; }
.count { display: inline-block; min-width: 20px; margin-left: 6px; padding: 0 6px; border-radius: 999px; background: var(--yellow); color: #3a1016; font-size: 0.75rem; font-weight: 800; text-align: center; }
</style>
