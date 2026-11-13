<template>
  <div class="page">
    <SectionTabs :items="stickerTabs()" />
    <h1>Album figurine</h1>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="!album" class="empty">{{ error ? '' : 'Caricamento…' }}</div>

    <template v-else>
      <!-- bustine: si aprono nella pagina apposta -->
      <router-link to="/bustine" class="card packs" :class="{ has: album.packs.length }">
        <div class="pack-ico" aria-hidden="true">🎴</div>
        <div class="grow">
          <b>{{ album.packs.length ? `${album.packs.length} ${album.packs.length === 1 ? 'bustina' : 'bustine'} da aprire` : 'Bustine' }}</b>
          <div class="small muted">{{ album.packs.length ? 'Vai ad aprirle' : 'Una a ogni giro di ore, più una per ogni giocata vinta' }}</div>
        </div>
        <span class="btn btn-small" :class="album.packs.length ? 'btn-yellow' : 'btn-light'">{{ album.packs.length ? 'Apri' : 'Vedi' }}</span>
      </router-link>

      <!-- avanzamento -->
      <div class="card progress">
        <div class="row between"><b>Album</b><b>{{ album.distinct }}/{{ album.total }}</b></div>
        <div class="bar"><span :style="{ width: `${pct}%` }" /></div>
        <div class="rar small">
          <span v-for="(r, i) in album.rarities" :key="r.key" :class="`r${i}`">
            <i />{{ r.label }} {{ ownedOf(i) }}/{{ album.players.length }} <span class="muted">· circa {{ Math.round(r.chance) }}%</span>
          </span>
        </div>
      </div>

      <!-- doppioni pronti per lo scambio: ben visibile, senza cercarlo in fondo -->
      <div v-if="swappable.length" class="card swap-now">
        <b>🔁 Hai doppioni da scambiare!</b>
        <div v-for="e in swappable" :key="e.rarity" class="row between swap-line" :class="`r${e.rarity}`">
          <span class="small">{{ e.dupes }} doppioni {{ album.rarities[e.rarity].label.toLowerCase() }} → una figurina nuova</span>
          <button class="btn-yellow btn-small" :disabled="swapping" @click="doSwap(e)">Scambia {{ album.exchange_cost }}</button>
        </div>
        <span class="small muted">Oppure proponili a un compagno in <router-link to="/scambi" class="link">Scambi</router-link>.</span>
      </div>

      <!-- Team of the Week: subito sotto i progressi, per non cercarlo in fondo -->
      <details v-if="album.totw" class="card exp fold th-totw" :open="album.totw.open.length > 0 || album.totw.found > 0">
        <summary class="row between">
          <b>🌟 Team of the Week</b>
          <span class="small">{{ album.totw.found }}/{{ album.totw.total }}</span>
        </summary>
        <div class="small exp-when">{{ album.totw.open.length
          ? `Questa settimana: ${album.totw.open.map((id) => playerById(id).name).join(' e ')}, nelle bustine normali (${album.totw.drop_pct}% a bustina)${album.totw.until_label ? ` fino all'inizio della partita ${album.totw.until_label}` : ''}.`
          : 'I migliori di ogni partita. Ogni settimana nuove carte nelle bustine normali, fino alla partita dopo.' }}</div>
        <div class="grid exp-grid">
          <div v-for="c in album.totw.cards" :key="c.id" class="cell">
            <StickerCard :player="playerById(c.player_id)" :rarity="3" :owned="c.count > 0" :count="c.count" small
              :special="{ theme: 'totw', name: c.name, title: c.title, image_url: c.image_url, nth: c.nth }" />
            <span class="totw-cap"><b>{{ c.match }}</b><span>{{ fmtShort(c.match_at) }} · {{ c.nth === 1 ? '1ª volta' : `${c.nth}ª volta` }}</span></span>
            <!-- le carte che mi mancano si possono segnare come cercate: i compagni lo vedono negli scambi -->
            <button v-if="!c.count" class="heart" :class="{ on: c.wished }" @click="toggleCardWish(c)">{{ c.wished ? '♥ La cerco' : '♡ Cerco' }}</button>
            <span v-if="!c.count && !c.open" class="small muted center">solo scambiando</span>
          </div>
        </div>
      </details>

      <div class="tabs">
        <button :class="{ active: view === -1 }" @click="view = -1">Giocatori</button>
        <button v-for="(r, i) in album.rarities" :key="r.key" :class="{ active: view === i }" @click="view = i">{{ r.label }}</button>
      </div>

      <!-- per giocatore: la carta più rara trovata, sotto i 4 pallini -->
      <div v-if="view === -1" class="grid">
        <button v-for="p in album.players" :key="p.id" class="cell" @click="detail = p">
          <StickerCard :player="p" :rarity="best(p.id)" :owned="best(p.id) >= 0" :count="count(p.id, best(p.id))" small />
          <span class="dots"><i v-for="r in 4" :key="r" :class="[`r${r - 1}`, { on: count(p.id, r - 1) }]" /></span>
        </button>
      </div>
      <!-- per rarità -->
      <div v-else class="grid">
        <button v-for="p in album.players" :key="p.id" class="cell" @click="detail = p">
          <StickerCard :player="p" :rarity="view" :owned="count(p.id, view) > 0" :count="count(p.id, view)" small />
        </button>
      </div>
      <h2 class="more">Altro</h2>
      <router-link to="/scambi" class="card trades-link row">
        <span class="ico" aria-hidden="true">🤝</span>
        <span class="grow"><b>Scambia con i compagni</b><br /><span class="small muted">Un tuo doppione per un loro doppione, stessa rarità</span></span>
        <span v-if="store.user?.trades" class="badge-n">{{ store.user.trades }}</span>
        <span aria-hidden="true">›</span>
      </router-link>

      <!-- scambio: 10 doppioni di una rarità = 1 figurina nuova di quella rarità -->
      <details v-if="album.exchange" class="card swap fold">
        <summary class="row between"><b>🔁 Scambia i doppioni</b><span class="small muted">{{ album.exchange_cost }} doppioni = 1 nuova</span></summary>
        <div v-for="e in album.exchange" :key="e.rarity" class="swap-row" :class="`r${e.rarity}`">
          <span class="lbl"><i />{{ album.rarities[e.rarity].label }}</span>
          <div class="sbar"><span :style="{ width: `${Math.min(100, (100 * e.dupes) / album.exchange_cost)}%` }" /></div>
          <span class="small cnt">{{ e.missing ? `${Math.min(e.dupes, album.exchange_cost)}/${album.exchange_cost}` : 'completa' }}</span>
          <button class="btn-small" :class="canSwap(e) ? 'btn-yellow' : 'btn-light'" :disabled="!canSwap(e) || swapping" @click="doSwap(e)">Scambia</button>
        </div>
        <p class="small muted">Ti dà una figurina di quella rarità che ancora non hai, a caso. Di ogni giocatore ti resta sempre almeno una copia.</p>
      </details>

      <!-- bonus: le figurine maggiorano la quota delle scommesse sul giocatore -->
      <details class="card bonus small fold">
        <summary><b>🎯 Bonus sulle scommesse</b></summary>
        <div>Se hai la figurina di un giocatore, le scommesse su di lui hanno la quota maggiorata (conta la più rara):</div>
        <div class="bonus-row"><span class="r0">Bronzo +5%</span><span class="r1">Argento +10%</span><span class="r2">Oro +15%</span><span class="r3">Platino +25%</span></div>
      </details>

      <!-- maglie diamante: rarissime, solo se l'admin ha caricato la foto della maglia -->
      <details v-if="album.jerseys?.length" class="card exp th-diamante fold">
        <summary class="row between">
          <b>💎 Maglie diamante</b>
          <span class="small">{{ album.jerseys.filter((j) => j.count).length }}/{{ album.jerseys.length }}</span>
        </summary>
        <div class="small exp-when">Le più rare di tutte: circa una bustina su 150 ne contiene una.</div>
        <div class="grid exp-grid">
          <div v-for="j in album.jerseys" :key="j.jersey" class="cell">
            <StickerCard :player="jerseyPlayer(j)" :rarity="3" :owned="j.count > 0" :count="j.count" small :special="j.special" />
          </div>
        </div>
      </details>

      <!-- figurine extra create dall'admin, al pari delle maglie -->
      <details v-if="iconCards.length" class="card exp th-icon fold">
        <summary class="row between">
          <b>👑 Icon</b>
          <span class="small">{{ iconCards.filter((x) => x.count).length }}/{{ iconCards.length }}</span>
        </summary>
        <div class="small exp-when">Le leggende: carte rarissime, escono in più nelle bustine normali.</div>
        <div class="grid exp-grid">
          <div v-for="x in iconCards" :key="x.id" class="cell">
            <StickerCard :player="jerseyPlayer(x)" :rarity="3" :owned="x.count > 0" :count="x.count" small :special="x.special" />
          </div>
        </div>
      </details>

      <details v-if="extraCards.length" class="card exp th-diamante fold">
        <summary class="row between">
          <b>✨ Figurine extra</b>
          <span class="small">{{ extraCards.filter((x) => x.count).length }}/{{ extraCards.length }}</span>
        </summary>
        <div class="small exp-when">Rare: escono in più, ogni tanto, nelle bustine normali.</div>
        <div class="grid exp-grid">
          <div v-for="x in extraCards" :key="x.id" class="cell">
            <StickerCard :player="x.player_id ? playerById(x.player_id) : jerseyPlayer(x)" :rarity="3" :owned="x.count > 0" :count="x.count" small :special="x.special" />
          </div>
        </div>
      </details>

      <!-- Team of the Week: un solo raccoglitore con le carte di tutte le settimane -->

      <!-- espansioni a tempo limitato -->
      <template v-for="e in album.expansions || []" :key="e.id">
        <details class="card exp fold" :class="`th-${e.theme}`" :open="e.status === 'in_corso'">
          <summary class="row between">
            <b>{{ THEME_ICON[e.theme] || '✨' }} {{ e.name }}</b>
            <span class="small">{{ e.cards.filter((c) => c.count).length }}/{{ e.cards.length }}</span>
          </summary>
          <div class="small exp-when">{{ e.status === 'in_corso' ? expWhen(e) : `Conclusa il ${fmtDay(e.ends_on)}: queste carte non si trovano più` }}</div>
          <div class="grid exp-grid">
            <div v-for="c in e.cards" :key="c.id" class="cell">
              <StickerCard :player="playerById(c.player_id)" :rarity="3" :owned="c.count > 0" :count="c.count" small
                :special="{ theme: e.theme, name: e.name, title: c.title, image_url: c.image_url, nth: c.nth }" />
            </div>
          </div>
        </details>
      </template>

      <p class="small muted">Senza foto il giocatore ha l'avatar grigio finché l'admin non carica la sua figurina. Rarità: bronzo, argento, oro e platino, sempre più difficili da trovare.</p>
      <router-link to="/obiettivi" class="small"><u>Obiettivi della collezione</u></router-link>
    </template>

    <!-- figurina ottenuta con lo scambio -->
    <div v-if="swapped" class="overlay swap-overlay" @click.self="swapped = null">
      <div class="swap-reveal">
        <p class="small">🔁 Scambio riuscito</p>
        <div class="swap-card"><StickerCard :player="playerById(swapped.player_id)" :rarity="swapped.rarity" is-new /></div>
        <button class="btn btn-yellow btn-block" @click="swapped = null">Bella!</button>
      </div>
    </div>

    <!-- le 4 figurine di un giocatore -->
    <div v-if="detail" class="overlay" @click.self="detail = null">
      <div class="sheet">
        <div class="row between"><h2 class="tight">{{ detail.name }}</h2><button class="btn-light btn-small" @click="detail = null">Chiudi</button></div>
        <div class="four">
          <div v-for="r in 4" :key="r" class="four-cell">
            <StickerCard :player="detail" :rarity="r - 1" :owned="count(detail.id, r - 1) > 0" :count="count(detail.id, r - 1)" />
            <button v-if="!count(detail.id, r - 1)" class="heart" :class="{ on: wished(detail.id, r - 1) }" @click="toggleWish(detail.id, r - 1)">
              {{ wished(detail.id, r - 1) ? '♥ La cerco' : '♡ Cerco' }}
            </button>
          </div>
        </div>
        <p class="small muted">Con ♥ segni le figurine che cerchi: i compagni lo vedono negli scambi (al massimo 12).</p>
      </div>
    </div>

  </div>
</template>

<script setup>
import SectionTabs from '../components/SectionTabs.vue'
import { stickerTabs } from '../sections'
import { THEME_ICON, jerseyPlayer } from '../themes'
import { computed, onMounted, ref } from 'vue'
import { api, store } from '../api'
import StickerCard from '../components/StickerCard.vue'
import { checkAchievements } from '../achievements'

const album = ref(null)
const error = ref('')
const view = ref(-1)
const detail = ref(null)
const iconCards = computed(() => (album.value?.extras || []).filter((x) => x.kind === 'icon'))
const extraCards = computed(() => (album.value?.extras || []).filter((x) => x.kind !== 'icon'))
const swappable = computed(() => (album.value?.exchange || []).filter((e) => canSwap(e)))
const wished = (pid, r) => !!album.value?.wishes?.some((w) => w.player_id === pid && w.rarity === r)
async function toggleCardWish(c) {
  error.value = ''
  try {
    const res = await api('/stickers/wishes', { method: 'POST', body: { card_id: c.id } })
    c.wished = res.on
    album.value.card_wishes = res.card_wishes
  } catch (e) {
    error.value = e.message
  }
}
async function toggleWish(pid, r) {
  error.value = ''
  try {
    album.value.wishes = (await api('/stickers/wishes', { method: 'POST', body: { player_id: pid, rarity: r } })).wishes
  } catch (e) {
    error.value = e.message
  }
}

const count = (pid, r) => album.value.owned[`${pid}:${r}`] || 0
const fmtDay = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString('it-IT', { day: 'numeric', month: 'long' })
const fmtShort = (iso) => (iso ? new Date(iso).toLocaleDateString('it-IT', { day: 'numeric', month: 'short' }) : '')
function expWhen(e) {
  const parts = []
  if (e.packs_per_day) parts.push(e.packs_per_day === 1 ? 'una bustina speciale al giorno' : `${e.packs_per_day} bustine speciali al giorno`)
  if (e.drop_pct) parts.push(`il ${e.drop_pct}% nelle bustine normali`)
  return `Edizione limitata: ${parts.join(' e ') || 'in arrivo'} fino al ${fmtDay(e.ends_on)}`
}
const swapping = ref(false)
const swapped = ref(null)
const canSwap = (e) => e.missing > 0 && e.dupes >= album.value.exchange_cost
const playerById = (id) => album.value.players.find((p) => p.id === id) || { name: '?' }
async function doSwap(e) {
  swapping.value = true
  error.value = ''
  try {
    const res = await api('/stickers/exchange', { method: 'POST', body: { rarity: e.rarity } })
    album.value = res.album
    swapped.value = res.card
    checkAchievements(true)
  } catch (err) {
    error.value = err.message
  } finally {
    swapping.value = false
  }
}
const best = (pid) => [3, 2, 1, 0].find((r) => count(pid, r) > 0) ?? -1
const ownedOf = (r) => album.value.players.filter((p) => count(p.id, r) > 0).length
const pct = computed(() => (album.value.total ? Math.round((100 * album.value.distinct) / album.value.total) : 0))

function setPacks(n) {
  if (store.user) store.user.packs = n
}
async function load() {
  try {
    album.value = await api('/stickers')
    setPacks(album.value.packs.length)
  } catch (e) {
    error.value = e.message
  }
}
onMounted(load)
</script>

<style scoped>
.fold > summary { cursor: pointer; list-style: none; }
.fold > summary::-webkit-details-marker { display: none; }
.fold > summary::after { content: '▾'; margin-left: 8px; opacity: 0.6; }
.fold[open] > summary::after { content: '▴'; }
.fold[open] > summary { margin-bottom: 8px; }
.more { margin-top: 18px; }
.packs { display: flex; align-items: center; gap: 12px; color: inherit; }
.packs.has { border: 2px solid var(--yellow); background: linear-gradient(135deg, color-mix(in srgb, var(--yellow) 18%, var(--card)), var(--card)); }
.pack-ico { font-size: 2rem; }
.packs.has .pack-ico { animation: bob 1.4s ease-in-out infinite; }
.bar { height: 10px; background: var(--line); border-radius: 6px; overflow: hidden; margin: 8px 0; }
.bar span { display: block; height: 100%; background: linear-gradient(90deg, var(--navy), var(--yellow)); }
.rar { display: flex; flex-wrap: wrap; gap: 6px 14px; }
.rar i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }
.r0 i, .dots .r0.on { background: #b87333; }
.r1 i, .dots .r1.on { background: #aeb6bf; }
.r2 i, .dots .r2.on { background: #e0a800; }
.r3 i, .dots .r3.on { background: linear-gradient(135deg, #bff0ff, #ffd6f5); box-shadow: 0 0 4px #9fe6ff; }
.tabs { flex-wrap: wrap; }
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
@media (min-width: 560px) { .grid { grid-template-columns: repeat(5, minmax(0, 1fr)); } }
.cell { background: none; border: 0; padding: 0; display: flex; flex-direction: column; gap: 4px; min-width: 0; color: inherit; }
.dots { display: flex; justify-content: center; gap: 4px; }
.dots i { width: 8px; height: 8px; border-radius: 50%; background: var(--line); }
.overlay { position: fixed; inset: 0; z-index: 40; background: rgb(0 0 0 / 0.5); display: flex; align-items: flex-end; justify-content: center; }
.sheet { width: 100%; max-width: 640px; max-height: 90vh; overflow-y: auto; background: var(--card); border-radius: 20px 20px 0 0; padding: 16px 16px calc(16px + env(safe-area-inset-bottom)); }
.tight { margin: 0; }
.swap-now { border: 2px solid var(--yellow); }
.swap-line { margin-top: 6px; gap: 8px; }
.four-cell { display: flex; flex-direction: column; gap: 6px; }
.heart { border: 1px solid var(--line); background: var(--card); color: var(--text); border-radius: 999px; padding: 5px 8px; font-weight: 700; font-size: 0.8rem; }
.heart.on { background: #ffe3ea; border-color: #e0557a; color: #b0204a; }
.four { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 12px; }
@media (min-width: 560px) { .four { grid-template-columns: repeat(4, minmax(0, 1fr)); } .overlay { align-items: center; } .sheet { border-radius: 20px; } }
@keyframes bob { 50% { transform: translateY(-4px) rotate(-6deg); } }
.swap-row { display: grid; grid-template-columns: 92px 1fr 52px auto; align-items: center; gap: 8px; margin-top: 10px; }
.swap-row .lbl { font-weight: 700; font-size: 0.9rem; white-space: nowrap; }
.swap-row .lbl i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; vertical-align: middle; }
.sbar { height: 8px; background: var(--line); border-radius: 5px; overflow: hidden; }
.sbar span { display: block; height: 100%; border-radius: 5px; background: #b87333; }
.swap-row.r1 .sbar span { background: #aeb6bf; } .swap-row.r2 .sbar span { background: #e0a800; }
.swap-row.r3 .sbar span { background: linear-gradient(90deg, #9fe6ff, #ffc6f0); }
.cnt { text-align: right; font-variant-numeric: tabular-nums; }
.swap-overlay { align-items: center; z-index: 60; background: radial-gradient(circle, rgb(60 20 28 / 0.9), rgb(10 6 8 / 0.95)); }
.swap-reveal { width: min(80vw, 300px); text-align: center; color: #fff; animation: popin 0.5s cubic-bezier(0.2, 0.9, 0.3, 1.3); }
.swap-card { margin: 10px 0 16px; }
@keyframes popin { from { transform: scale(0.5) rotate(-6deg); opacity: 0; } }
.trades-link { gap: 12px; align-items: center; color: inherit; }
.trades-link .ico { font-size: 1.8rem; }
.badge-n { background: #e53935; color: #fff; font-weight: 900; font-size: 0.8rem; padding: 2px 8px; border-radius: 999px; }
.bonus .bonus-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
.bonus-row span { font-weight: 800; padding: 2px 9px; border-radius: 999px; background: var(--bg); }
.bonus-row .r0 { color: #b87333; } .bonus-row .r1 { color: #8b939c; } .bonus-row .r2 { color: #c59200; } .bonus-row .r3 { color: #5aa0c0; }
.exp { border: 2px solid var(--yellow); }
.exp.th-natale { border-color: #c0182f; background: linear-gradient(135deg, color-mix(in srgb, #1f7a3d 14%, var(--card)), var(--card)); }
.exp.th-halloween { border-color: #ff7a00; } .exp.th-pasqua { border-color: #ffb6dc; } .exp.th-estate { border-color: #2bb3d9; } .exp.th-playoff { border-color: #d9a845; }
.exp.th-totw { border-color: #000; background: linear-gradient(135deg, color-mix(in srgb, #000 12%, var(--card)), var(--card)); }
.exp.th-icon { border-color: #b98a2a; background: linear-gradient(135deg, color-mix(in srgb, #f3e4b0 32%, var(--card)), var(--card)); }
.exp.th-carnevale { border-color: #ff4fa3; } .exp.th-tots { border-color: #2f8bff; }
.exp-when { margin: 4px 0 8px; color: var(--muted); }
.exp-grid { margin-bottom: 0; }
.totw-cap { display: flex; flex-direction: column; align-items: center; text-align: center; line-height: 1.15; font-size: 0.72rem; min-width: 0; }
.totw-cap b { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.totw-cap span { color: var(--muted); font-size: 0.66rem; }
</style>
