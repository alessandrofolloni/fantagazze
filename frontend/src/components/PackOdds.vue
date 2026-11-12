<template>
  <!-- Quali figurine possono uscire in una bustina e con che probabilità: i numeri veri della squadra -->
  <div class="overlay" @click.self="$emit('close')">
    <div class="sheet odds-sheet">
      <div class="row between"><h2 class="tight">Cosa può uscire</h2><button class="btn-light btn-small" @click="$emit('close')">Chiudi</button></div>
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
  </div>
</template>

<script setup>
defineProps({ album: { type: Object, required: true } })
defineEmits(['close'])
const ICON = { totw: '⭐', edizione: '✨', diamante: '💎' }
const fmt = (v) => String(Math.round(v * 100) / 100).replace('.', ',')
</script>

<style scoped>
.tight { margin: 0; }
table { width: 100%; border-collapse: collapse; margin: 8px 0; }
th, td { padding: 6px 4px; text-align: center; border-bottom: 1px solid var(--line); }
td:first-child, th:first-child { text-align: left; }
.avg td { font-weight: 800; }
h3 { margin: 14px 0 4px; }
.line { padding: 5px 0; border-bottom: 1px solid var(--line); }
.note { margin-top: 12px; }
.odds-sheet { max-height: 85vh; overflow-y: auto; }
</style>
