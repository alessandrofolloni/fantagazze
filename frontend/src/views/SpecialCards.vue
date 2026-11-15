<template>
  <!-- Pagina a parte per le carte speciali fisse (Icon, figurine extra, maglie diamante): carte grandi, nome sempre visibile,
       tocco per vederne una a tutto schermo -->
  <div class="page">
    <SectionTabs :items="stickerTabs()" />
    <div class="row between">
      <h1>{{ meta.icon }} {{ meta.title }}</h1>
      <router-link to="/figurine" class="btn btn-light btn-small">‹ Album</router-link>
    </div>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-else-if="!album" class="empty">Caricamento…</div>
    <template v-else>
      <div class="card head" :class="`th-${meta.theme}`">
        <div class="row between">
          <b>{{ found }}/{{ cards.length }} trovate</b>
          <span class="small muted">{{ cards.length - found }} {{ cards.length - found === 1 ? 'manca' : 'mancano' }}</span>
        </div>
        <div class="bar"><i :style="{ width: cards.length ? `${(found / cards.length) * 100}%` : '0%' }" /></div>
        <p class="small muted">{{ meta.text }}</p>
      </div>

      <p v-if="!cards.length" class="empty">Ancora nessuna carta in questa sezione.</p>
      <div v-else class="grid">
        <button v-for="c in cards" :key="c.key" class="item" @click="open = c">
          <StickerCard :player="c.player" :rarity="3" :owned="c.count > 0" :count="c.count" :special="c.special" />
          <span class="small status" :class="{ got: c.count > 0 }">{{ c.count > 0 ? `✓ Trovata${c.count > 1 ? ` · ×${c.count}` : ''}` : 'Non ancora trovata' }}</span>
        </button>
      </div>
    </template>

    <!-- una carta a tutto schermo -->
    <Teleport to="body">
      <div v-if="open" class="viewer" role="dialog" aria-modal="true" @click.self="open = null">
        <div class="big">
          <StickerCard :player="open.player" :rarity="3" :owned="true" :count="1" :special="open.special" />
          <p class="name">{{ open.special.title }}</p>
          <p class="small status">{{ open.count > 0 ? `✓ Ce l'hai${open.count > 1 ? ` · ${open.count} copie` : ''}` : 'Non ancora trovata: così sarà quando la troverai' }}</p>
          <button class="btn-yellow btn-block" @click="open = null">Chiudi</button>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import SectionTabs from '../components/SectionTabs.vue'
import StickerCard from '../components/StickerCard.vue'
import { stickerTabs } from '../sections'
import { jerseyPlayer } from '../themes'

const route = useRoute()
const album = ref(null)
const error = ref('')
const open = ref(null)

const KINDS = {
  icon: { icon: '👑', title: 'Icon', theme: 'icon', text: 'Le leggende: carte rarissime, escono in più nelle bustine normali.' },
  extra: { icon: '✨', title: 'Figurine extra', theme: 'diamante', text: 'Carte speciali fisse: escono in più, ogni tanto, nelle bustine normali.' },
  maglie: { icon: '💎', title: 'Maglie diamante', theme: 'diamante', text: 'Le più rare di tutte: la maglia da gioco, di casa e in trasferta.' },
}
const meta = computed(() => KINDS[route.params.kind] || KINDS.extra)

const cards = computed(() => {
  const a = album.value
  if (!a) return []
  const kind = route.params.kind
  if (kind === 'maglie') return (a.jerseys || []).map((j) => ({ key: `j${j.jersey}`, count: j.count, special: j.special, player: jerseyPlayer(j) }))
  const wanted = kind === 'icon' ? (x) => x.kind === 'icon' : (x) => x.kind !== 'icon'
  return (a.extras || []).filter(wanted).map((x) => ({
    key: `x${x.id}`, count: x.count, special: x.special,
    player: x.player_id ? a.players.find((p) => p.id === x.player_id) || jerseyPlayer(x) : jerseyPlayer(x),
  }))
})
const found = computed(() => cards.value.filter((c) => c.count > 0).length)

const onKey = (e) => e.key === 'Escape' && (open.value = null)
watch(open, (v) => document.body.classList.toggle('no-scroll', !!v))
onMounted(async () => {
  window.addEventListener('keydown', onKey)
  try {
    album.value = await api('/stickers')
  } catch (e) {
    error.value = e.message
  }
})
onUnmounted(() => {
  window.removeEventListener('keydown', onKey)
  document.body.classList.remove('no-scroll')
})
</script>

<style scoped>
.head { margin-bottom: 14px; }
.head.th-icon { border: 2px solid #b98a2a; background: linear-gradient(135deg, color-mix(in srgb, #f3e4b0 32%, var(--card)), var(--card)); }
.head.th-diamante { border: 2px solid #6fc7ec; }
.bar { height: 8px; border-radius: 999px; background: var(--line); margin: 8px 0; overflow: hidden; }
.bar i { display: block; height: 100%; background: linear-gradient(90deg, #c9a227, #ffe58a); }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px 12px; }
@media (min-width: 560px) { .grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
.item { background: none; border: 0; padding: 0; display: flex; flex-direction: column; align-items: stretch; gap: 6px; color: inherit; min-width: 0; text-align: center; }
.status { color: var(--muted); font-weight: 600; }
.status.got { color: var(--green); }
.viewer { position: fixed; inset: 0; z-index: 95; display: grid; place-items: center; padding: 16px; background: rgb(0 0 0 / 0.7); backdrop-filter: blur(3px); overscroll-behavior: contain; }
.big { width: min(78vw, 320px); display: flex; flex-direction: column; gap: 8px; text-align: center; color: #fff; }
.name { margin: 4px 0 0; font-size: 1.25rem; font-weight: 900; }
.big .status { color: rgb(255 255 255 / 0.75); }
</style>
