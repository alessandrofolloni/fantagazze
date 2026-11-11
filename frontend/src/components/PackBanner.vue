<template>
  <!-- In cima alla home: bustina pronta (con Apri) o, se non ce ne sono, quanto manca alla prossima. -->
  <router-link v-if="feature('stickers') && store.user" :to="n ? '/bustine' : '/figurine'" class="pack-banner" :class="{ ready: n }">
    <div class="mini" aria-hidden="true">
      <PackArt :idle="!!n" title="" subtitle="" />
      <span v-if="n > 1" class="badge-n">{{ n }}</span>
    </div>
    <div class="txt">
      <b>{{ n ? (n === 1 ? 'Bustina pronta!' : `${n} bustine pronte!`) : 'Bustine di figurine' }}</b>
      <span v-if="n">Aprila e trova le figurine dei compagni</span>
      <span v-else>Prossima tra <b class="time">{{ countdown }}</b></span>
    </div>
    <span class="go" :class="{ open: n }">{{ n ? 'Apri' : 'Album' }}</span>
  </router-link>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { feature, refreshMe, store } from '../api'
import PackArt from './PackArt.vue'

const n = computed(() => store.user?.packs || 0)
const now = ref(Date.now())
const countdown = computed(() => {
  const ms = Math.max(0, new Date(store.user?.next_pack_at || 0) - now.value)
  const h = Math.floor(ms / 3600e3)
  const m = Math.floor((ms % 3600e3) / 60e3)
  return h ? `${h} h ${String(m).padStart(2, '0')} min` : `${m} min`
})
let timer
onMounted(() => {
  refreshMe().catch(() => {}) // conta aggiornata (e bustina del giorno creata) a ogni ritorno sulla home
  timer = setInterval(() => {
    now.value = Date.now()
    if (!n.value && store.user?.next_pack_at && new Date(store.user.next_pack_at) <= now.value) refreshMe().catch(() => {})
  }, 30000)
})
onUnmounted(() => clearInterval(timer))
</script>

<style scoped>
.pack-banner { display: flex; align-items: center; gap: 12px; padding: 10px 14px; margin-bottom: 12px; border-radius: var(--radius);
  background: var(--card); border: 1px solid var(--line); color: var(--text); }
.pack-banner.ready { border: 2px solid #d9a845; color: #fff;
  background: radial-gradient(circle at 15% 50%, rgb(255 220 120 / 0.35), transparent 45%), linear-gradient(120deg, #7a1f2b, #4a1018); }
.mini { position: relative; width: 44px; flex: none; }
.pack-banner:not(.ready) .mini { filter: grayscale(0.7); opacity: 0.6; }
.badge-n { position: absolute; top: -6px; right: -8px; background: #e53935; color: #fff; font-size: 0.7rem; font-weight: 900; padding: 1px 6px; border-radius: 999px; }
.txt { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.txt > b { font-size: 1.05rem; }
.txt span { font-size: 0.82rem; opacity: 0.85; }
.time { font-variant-numeric: tabular-nums; }
.go { flex: none; padding: 8px 14px; border-radius: 10px; font-weight: 800; background: var(--line); color: var(--text); }
.go.open { background: linear-gradient(110deg, #c9a227, #ffe58a 45%, #d9a845); color: #2a1a00; animation: pulse 1.6s ease-in-out infinite; }
@keyframes pulse { 50% { transform: scale(1.06); } }
@media (prefers-reduced-motion: reduce) { .go.open { animation: none; } }
</style>
