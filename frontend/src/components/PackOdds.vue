<template>
  <!-- Quali figurine possono uscire in una bustina e con che probabilità: i numeri veri della squadra -->
  <!-- pop-up fisso sopra tutto (Teleport: fuori dalla pagina, così non scorre e non eredita i colori) -->
  <Teleport to="body">
  <div class="odds-overlay" role="dialog" aria-modal="true" aria-label="Cosa può uscire" @click.self="$emit('close')">
    <div class="odds-sheet">
      <div class="row between head"><h2 class="tight">Cosa può uscire</h2><button class="btn-light btn-small" @click="$emit('close')">Chiudi</button></div>
      <div class="body">
      <p class="small muted">Ogni bustina ha {{ album.pack_size }} {{ album.pack_size === 1 ? 'figurina' : 'figurine' }} di giocatori diversi. Per ognuna:</p>
      <table class="small">
        <thead><tr><th /><th v-for="r in album.rarities" :key="r.key">{{ r.label }}</th></tr></thead>
        <tbody>
          <tr v-for="(o, i) in album.slot_odds" :key="i">
            <td>{{ i + 1 }}ª carta</td>
            <td v-for="(v, j) in o" :key="j" :class="`r${j}`">{{ fmt(v) }}%</td>
          </tr>
          <tr class="avg"><td>In media</td><td v-for="r in album.rarities" :key="r.key">{{ fmt(r.chance) }}%</td></tr>
        </tbody>
      </table>
      <template v-if="album.special_odds?.length">
        <h3>In più, a volte</h3>
        <p class="small muted">Oltre alle carte normali, in ogni bustina può uscire una carta speciale:</p>
        <div v-for="s in album.special_odds" :key="s.name" class="row between small line">
          <span>{{ ICON[s.kind] }} {{ s.name }}</span><b>{{ fmt(s.pct) }}%</b>
        </div>
      </template>
      <p class="small muted note">Le probabilità sono quelle scelte dall'admin della squadra. Per ogni giocatore e rarità la figurina è casuale.</p>
      </div>
      <button class="btn-block" @click="$emit('close')">Ho capito</button>
    </div>
  </div>
  </Teleport>
</template>

<script setup>
import { onMounted, onUnmounted } from 'vue'

defineProps({ album: { type: Object, required: true } })
const emit = defineEmits(['close'])
// la pagina sotto non scorre finché il pop-up è aperto; Esc lo chiude
const onKey = (e) => e.key === 'Escape' && emit('close')
onMounted(() => {
  document.body.classList.add('no-scroll')
  window.addEventListener('keydown', onKey)
})
onUnmounted(() => {
  document.body.classList.remove('no-scroll')
  window.removeEventListener('keydown', onKey)
})
const ICON = { totw: '⭐', edizione: '✨', diamante: '💎', icon: '👑', extra: '✨' }
const fmt = (v) => String(Math.round(v * 100) / 100).replace('.', ',')
</script>

<style scoped>
.odds-overlay {
  position: fixed; inset: 0; z-index: 90; display: flex; align-items: center; justify-content: center; padding: 16px;
  background: rgb(0 0 0 / 0.55); backdrop-filter: blur(3px); -webkit-backdrop-filter: blur(3px); overscroll-behavior: contain;
  animation: fade 0.18s ease-out;
}
.odds-sheet {
  width: 100%; max-width: 460px; max-height: min(82vh, 720px); max-height: min(82dvh, 720px); display: flex; flex-direction: column; gap: 10px;
  background: var(--card); color: var(--text); border-radius: 22px; padding: 18px 16px calc(16px + env(safe-area-inset-bottom));
  box-shadow: 0 20px 50px rgb(0 0 0 / 0.4); animation: pop 0.25s cubic-bezier(0.2, 0.9, 0.3, 1.1);
}
.head { flex: none; }
.body { overflow-y: auto; overscroll-behavior: contain; margin: 0 -4px; padding: 0 4px; }
.tight { margin: 0; }
table { width: 100%; border-collapse: collapse; margin: 8px 0; }
th, td { padding: 6px 4px; text-align: center; border-bottom: 1px solid var(--line); }
td:first-child, th:first-child { text-align: left; }
.avg td { font-weight: 800; }
.r0 { color: #b87333; } .r1 { color: #8b939c; } .r2 { color: #c59200; } .r3 { color: #3d8fb5; }
h3 { margin: 14px 0 4px; }
.line { padding: 5px 0; border-bottom: 1px solid var(--line); }
.note { margin-top: 12px; }
@keyframes pop { from { transform: translateY(16px) scale(0.97); opacity: 0; } }
@keyframes fade { from { opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .odds-overlay, .odds-sheet { animation: none; } }
</style>
