<template>
  <!-- Novità per tutti: la prima volta che si rientra dopo un aggiornamento, cosa c'è di nuovo (in breve). -->
  <div v-if="releases.length" class="overlay" @click.self="close">
    <div class="sheet">
      <div class="head">
        <span class="spark" aria-hidden="true">✨</span>
        <div>
          <h2>Novità nell'app</h2>
          <div class="small muted">Versione {{ LATEST }}</div>
        </div>
      </div>
      <div class="list">
        <section v-for="r in releases" :key="r.version">
          <h3 v-if="releases.length > 1">{{ r.title }}</h3>
          <div v-for="(it, i) in r.items" :key="i" class="item">
            <span class="ico" aria-hidden="true">{{ it.icon }}</span>
            <div><b>{{ it.title }}</b><p class="small">{{ it.text }}</p></div>
          </div>
        </section>
      </div>
      <button class="btn-block btn-yellow" @click="close">Ho capito</button>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { store } from '../api'
import { LATEST, unseenForUsers, markSeenForUsers } from '../changelog'

// solo dopo la guida iniziale: a chi si è appena registrato non serve
const dismissed = ref(false)
const releases = computed(() =>
  !store.user || store.showIntro || dismissed.value ? [] : unseenForUsers(store.user.is_admin),
)
function close() {
  markSeenForUsers()
  dismissed.value = true
}
</script>

<style scoped>
.overlay { position: fixed; inset: 0; z-index: 75; background: rgb(0 0 0 / 0.5); display: flex; align-items: flex-end; justify-content: center; }
.sheet { width: 100%; max-width: 560px; max-height: 86vh; display: flex; flex-direction: column; background: var(--card);
  border-radius: 22px 22px 0 0; padding: 18px 16px calc(16px + env(safe-area-inset-bottom)); animation: up 0.35s cubic-bezier(0.2, 0.9, 0.3, 1.1); }
@media (min-width: 640px) { .overlay { align-items: center; } .sheet { border-radius: 22px; } }
.head { display: flex; gap: 12px; align-items: center; margin-bottom: 8px; }
.head h2 { margin: 0; }
.spark { font-size: 2rem; }
.list { overflow-y: auto; margin: 4px -4px 14px; padding: 0 4px; }
h3 { margin: 12px 0 4px; font-size: 0.95rem; color: var(--navy-2); }
.item { display: flex; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--line); }
.item:last-child { border-bottom: 0; }
.ico { font-size: 1.5rem; flex: none; width: 32px; text-align: center; }
.item p { margin: 2px 0 0; color: var(--muted); }
@keyframes up { from { transform: translateY(40px); opacity: 0; } }
</style>
