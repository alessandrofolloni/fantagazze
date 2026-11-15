<template>
  <div class="page home">
    <!-- vetrina: la tua carta in mostra (scelta da te, o la più preziosa), grande -->
    <section v-if="feature('stickers') && (best || bestLoaded)" class="showcase">
      <span class="hi">Ciao {{ firstName }}!</span>
      <router-link v-if="best" :to="bestTo" class="show-card" aria-label="Apri l'album">
        <StickerCard :player="bestPlayer" :rarity="best.rarity ?? 3" :special="best.special" :count="1" />
      </router-link>
      <router-link v-else to="/figurine" class="show-card empty-card"><span>🎴</span><b>Apri la tua prima bustina</b></router-link>
      <div v-if="best" class="show-actions">
        <b>{{ best.chosen ? 'La tua carta in mostra' : 'La tua carta più preziosa' }}</b>
        <button type="button" class="btn-light btn-small" @click="openPicker">⭐ Scegli quale mostrare</button>
      </div>
    </section>

    <Teleport to="body">
      <div v-if="picker" class="picker" role="dialog" aria-modal="true" @click.self="picker = null">
        <div class="picker-box">
          <div class="row between">
            <b>Quale carta metti in mostra?</b>
            <button type="button" class="btn-light btn-small" @click="picker = null">Chiudi</button>
          </div>
          <p class="small muted">Tocca una delle tue carte: resta in alto nella Home finché non la cambi.</p>
          <div class="pick-grid">
            <button v-for="c in picker.cards" :key="c.key" type="button" class="pick" :class="{ on: c.key === best?.key }" @click="choose(c.key)">
              <StickerCard :player="playerFor(c)" :rarity="c.rarity ?? 3" :special="c.special" :count="1" small />
            </button>
          </div>
          <button v-if="best?.chosen" type="button" class="btn-light btn-block" @click="choose(null)">↺ Torna alla più preziosa</button>
        </div>
      </div>
    </Teleport>

    <!-- la prossima partita: grande, con il pulsante per giocare -->
    <router-link v-if="next" :to="next.status === 'draft' ? '/partite' : `/partite/${next.id}`" class="hero">
      <span class="shine" aria-hidden="true" />
      <NavIcon name="partite" class="hero-bg" />
      <div class="when">{{ next.status === 'locked' ? 'In corso' : 'Prossima partita' }} · {{ when }}<template v-if="next.venue"> · 📍 {{ next.venue }}</template></div>
      <div class="vs">{{ store.rules?.team_name }} <small>vs</small> {{ next.opponent.name }}</div>
      <span class="go">{{ next.status === 'locked' ? 'Guarda la partita' : next.status === 'draft' ? 'Dettagli' : feature('bets') ? 'Gioca ora' : 'Apri' }} ›</span>
    </router-link>
    <router-link v-else-if="!loading" to="/partite" class="hero calm">
      <NavIcon name="partite" class="hero-bg" />
      <div class="when">Nessuna partita in programma</div>
      <div class="vs">Quando l'admin carica la prossima, la trovi qui</div>
    </router-link>

    <div class="tiles">
      <router-link v-for="(t, i) in tiles" :key="t.to" :to="t.to" class="tile" :class="t.cls" :style="{ '--i': i }">
        <NavIcon :name="t.icon" class="tile-bg" />
        <NavIcon :name="t.icon" class="tile-ico" />
        <span v-if="t.badge" class="badge-n">{{ t.badge }}</span>
        <b>{{ t.title }}</b>
        <span class="sub">{{ t.sub }}</span>
      </router-link>
    </div>

    <InstallHint />
    <NotificationsCard compact />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, currencyName, feature, formatPoints, store } from '../api'
import NavIcon from '../components/NavIcon.vue'
import StickerCard from '../components/StickerCard.vue'
import { jerseyPlayer } from '../themes'
import InstallHint from '../components/InstallHint.vue'
import NotificationsCard from '../components/NotificationsCard.vue'

const matches = ref([])
const best = ref(null)
const bestPlayerData = ref(null)
const bestLoaded = ref(false)
const firstName = computed(() => (store.user?.name || '').split(' ')[0])
const bestPlayer = computed(() => bestPlayerData.value || jerseyPlayer(best.value || {}))
const picker = ref(null)
async function openPicker() {
  try {
    picker.value = await api('/stickers/showcase')
  } catch {
    /* senza rete non si sceglie */
  }
}
const playerFor = (c) => (c.player_id && picker.value?.players[c.player_id]) || jerseyPlayer(c)
async function choose(key) {
  try {
    const r = await api('/stickers/showcase', { method: 'PUT', body: { key } })
    best.value = r.card
    bestPlayerData.value = r.player
    picker.value = null
  } catch {
    /* resta com'era */
  }
}
const bestTo = computed(() => (best.value && ['icon', 'extra', 'maglie'].includes(best.value.section) ? `/figurine/speciali/${best.value.section}` : '/figurine'))
const loading = ref(true)

const byDate = (a, b) => new Date(a.starts_at) - new Date(b.starts_at)
// prima quella in corso, poi la più vicina tra le aperte
const next = computed(
  () =>
    matches.value.filter((m) => m.status === 'locked').sort(byDate)[0] ||
    matches.value.filter((m) => m.status === 'open').sort(byDate)[0] ||
    matches.value.filter((m) => m.status === 'draft' && new Date(m.starts_at) > new Date()).sort(byDate)[0], // in calendario, senza quote
)
const openCount = computed(() => matches.value.filter((m) => m.status === 'open').length)
const when = computed(() =>
  next.value
    ? new Date(next.value.starts_at).toLocaleString('it-IT', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
    : '',
)

const tiles = computed(() => {
  const u = store.user || {}
  const list = [{ to: '/partite', icon: 'partite', cls: 'matches', title: 'Partite', sub: openCount.value ? `${openCount.value} da giocare` : 'Calendario e risultati' }]
  if (feature('bets')) list.push({ to: '/scommesse', icon: 'fanta', cls: 'fanta', title: 'Fanta', sub: `${formatPoints(u.balance || 0)} ${currencyName()} da giocare` })
  if (feature('stickers')) list.push({ to: '/figurine', icon: 'figurine', cls: 'cards', title: 'Figurine', sub: u.packs ? `${u.packs} ${u.packs === 1 ? 'bustina' : 'bustine'} da aprire` : 'Album e scambi', badge: (u.packs || 0) + (u.trades || 0) })
  list.push({ to: '/squadra', icon: 'squadra', cls: 'team', title: 'Squadra', sub: 'Rosa e statistiche' })
  if (feature('bets')) list.push({ to: '/classifica', icon: 'classifica', cls: 'rank', title: 'Classifica', sub: 'Dove sei tra i compagni' })
  list.push({ to: '/obiettivi', icon: 'obiettivi', cls: 'goals', title: 'Obiettivi', sub: 'Medaglie da sbloccare' })
  if (u.can_scout && feature('scout')) list.push({ to: '/scout', icon: 'scout', cls: 'scout', title: 'Scout', sub: 'Segna la partita' })
  return list
})

onMounted(async () => {
  if (feature('stickers')) {
    api('/stickers/best')
      .then((r) => ((best.value = r.card), (bestPlayerData.value = r.player)))
      .catch(() => {})
      .finally(() => (bestLoaded.value = true))
  }
  try {
    matches.value = (await api('/matches')).matches
  } catch {
    /* la home funziona anche senza */
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.home { display: flex; flex-direction: column; gap: 10px; }
.showcase { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 6px 0 2px; animation: rise 0.5s both; }
.showcase .hi { font-size: 0.85rem; color: var(--muted); align-self: flex-start; }
.show-card { display: block; width: min(62vw, 250px); filter: drop-shadow(0 14px 22px rgb(0 0 0 / 0.28)); transition: transform 0.2s; }
.show-card:active { transform: scale(0.97); }
.empty-card { aspect-ratio: 3 / 4; border-radius: 16px; border: 2px dashed var(--line); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; text-align: center; padding: 12px; color: var(--text); filter: none; }
.empty-card span { font-size: 2.6rem; }
.show-actions { display: flex; flex-direction: column; align-items: center; gap: 6px; }
.picker { position: fixed; inset: 0; z-index: 95; display: flex; align-items: flex-end; justify-content: center; background: rgb(0 0 0 / 0.6); overscroll-behavior: contain; }
.picker-box { width: min(100%, 560px); max-height: 85vh; overflow-y: auto; background: var(--card); border-radius: 20px 20px 0 0; padding: 14px 14px calc(18px + env(safe-area-inset-bottom)); display: flex; flex-direction: column; gap: 10px; }
.pick-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.pick { background: none; border: 2px solid transparent; border-radius: 12px; padding: 3px; }
.pick.on { border-color: var(--yellow); background: color-mix(in srgb, var(--yellow) 18%, transparent); }
.hero {
  position: relative; overflow: hidden; display: block; color: #fff; border-radius: 20px; padding: 12px 16px 12px;
  background: radial-gradient(circle at 85% 10%, #c9503f 0, transparent 45%), linear-gradient(135deg, #5a121d, #962a39 60%, #b8454f);
  box-shadow: 0 10px 26px rgb(122 31 43 / 0.35); animation: rise 0.5s both;
}
.hero.calm { background: linear-gradient(135deg, #4a3a3d, #7a6569); box-shadow: none; }
.hero-bg { position: absolute; right: -28px; bottom: -34px; width: 150px; height: 150px; opacity: 0.16; animation: spin 40s linear infinite; }
.shine { position: absolute; inset: 0; background: linear-gradient(105deg, transparent 35%, rgb(255 255 255 / 0.22) 50%, transparent 65%); transform: translateX(-120%); animation: shine 4.5s 1s infinite; }
.when { font-size: 0.8rem; opacity: 0.85; text-transform: capitalize; position: relative; }
.vs { position: relative; font-size: 1.15rem; font-weight: 800; line-height: 1.2; margin: 3px 0 9px; max-width: 85%; }
.vs small { font-weight: 500; opacity: 0.75; font-size: 0.9rem; margin: 0 2px; }
.go { position: relative; display: inline-block; background: linear-gradient(110deg, #c9a227, #ffe58a 50%, #d9a845); color: #3a2200; font-weight: 800; padding: 6px 16px; border-radius: 999px; font-size: 0.9rem; box-shadow: 0 4px 12px rgb(0 0 0 / 0.25); animation: pulse 2.4s ease-in-out infinite; }
.calm .vs { font-size: 1rem; font-weight: 600; }
.tiles { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.tile {
  position: relative; overflow: hidden; display: flex; flex-direction: column; justify-content: flex-end; gap: 1px; min-height: 84px;
  padding: 10px 12px; border-radius: 18px; color: #fff; box-shadow: 0 6px 16px rgb(0 0 0 / 0.18);
  animation: rise 0.5s calc(var(--i) * 70ms + 120ms) both; transition: transform 0.15s;
}
.tile:last-child:nth-child(odd) { grid-column: span 2; min-height: 64px; }
.tile:active { transform: scale(0.96); }
.tile b { position: relative; font-size: 1rem; }
.tile .sub { position: relative; font-size: 0.72rem; opacity: 0.88; line-height: 1.2; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tile-ico { position: relative; width: 1.6rem; height: 1.6rem; margin-bottom: auto; animation: float 3.6s calc(var(--i) * 0.4s) ease-in-out infinite; }
.tile-bg { position: absolute; right: -18px; top: -18px; width: 110px; height: 110px; opacity: 0.16; transform: rotate(-12deg); }
.badge-n { position: absolute; top: 10px; right: 10px; background: #e53935; color: #fff; font-weight: 800; font-size: 0.75rem; min-width: 22px; height: 22px; padding: 0 6px; border-radius: 999px; display: grid; place-items: center; animation: pulse 1.8s infinite; }
.matches { background: linear-gradient(145deg, #1f6f5b, #2fa07f); }
.fanta { background: linear-gradient(145deg, #7a1f2b, #c04a58); }
.cards { background: linear-gradient(145deg, #243a63, #4a6fb0); }
.team { background: linear-gradient(145deg, #3b6d4a, #6aa56f); }
.rank { background: linear-gradient(145deg, #8a6a1f, #d9a845); }
.goals { background: linear-gradient(145deg, #5b3a7a, #9a6cc0); }
.scout { background: linear-gradient(145deg, #34444f, #61798a); }
@keyframes rise { from { opacity: 0; transform: translateY(18px) scale(0.97); } }
@keyframes shine { 0%, 60% { transform: translateX(-120%); } 100% { transform: translateX(120%); } }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes float { 50% { transform: translateY(-4px); } }
@keyframes pulse { 50% { transform: scale(1.05); } }
@media (prefers-reduced-motion: reduce) { .hero, .tile, .tile-ico, .hero-bg, .shine, .go, .badge-n { animation: none; } }
</style>
