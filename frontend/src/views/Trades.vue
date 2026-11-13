<template>
  <div class="page">
    <SectionTabs :items="stickerTabs()" />
    <div class="row between">
      <h1>🤝 Scambi</h1>
      <router-link to="/figurine" class="btn btn-light btn-small">🃏 Album</router-link>
    </div>
    <p class="small muted">Un tuo doppione per un doppione di un compagno, della stessa rarità. Nessuno perde una figurina dall'album.</p>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="notice" class="success">{{ notice }}</div>
    <div v-if="!data" class="empty">{{ error ? '' : 'Caricamento…' }}</div>

    <template v-else>
      <!-- proposte ricevute -->
      <template v-if="data.trades.incoming.length">
        <h2>📬 Proposte per te</h2>
        <div v-for="t in data.trades.incoming" :key="t.id" class="card trade in">
          <div class="who"><b>{{ t.from.name }}</b> ti propone · <span v-if="t.kind === 'totw'" class="rt">🌟 Team of the Week</span><span v-else :class="`rt r${t.rarity}`">{{ RARITY[t.rarity] }}</span></div>
          <div class="swap">
            <div class="side"><StickerCard :player="playerOf(t.give.player_id)" :rarity="t.rarity" small :special="t.give.special" />
              <span class="small">Ricevi</span>
              <span v-if="t.kind === 'totw' ? t.give.have : hasIt(t.give.id, t.rarity)" class="small warn">già ce l'hai</span><span v-else class="small ok">ti manca!</span></div>
            <span class="arrow">⇄</span>
            <div class="side"><StickerCard :player="playerOf(t.want.player_id)" :rarity="t.rarity" small :special="t.want.special" /><span class="small">Dai</span></div>
          </div>
          <div class="actions">
            <button class="btn-yellow" :disabled="busy" @click="act(t, 'accept')">Accetta</button>
            <button class="btn-light" :disabled="busy" @click="act(t, 'decline')">Rifiuta</button>
          </div>
        </div>
      </template>

      <!-- nuova proposta -->
      <h2>Proponi uno scambio</h2>
      <div class="seg">
        <button v-for="(r, i) in RARITY" :key="i" :class="[`r${i}`, { on: !totwMode && rarity === i }]" @click="setRarity(i)">{{ r }}</button>
        <button class="rtotw" :class="{ on: totwMode }" @click="totwMode = true">🌟 TOTW</button>
      </div>
      <TradesTotw v-if="totwMode" :players="album?.players || []" @changed="onTotwChanged" />
      <template v-else>
      <div class="card">
        <b>1 · Tu dai</b>
        <p v-if="!data.market.my_dupes.length" class="small muted">Non hai doppioni {{ RARITY[rarity].toLowerCase() }} da offrire.</p>
        <div v-else class="strip">
          <button v-for="pid in data.market.my_dupes" :key="pid" class="pick" :class="{ on: give === pid, useful: !!data.market.wanted_by[pid] }" @click="give = pid">
            <StickerCard :player="playerOf(pid)" :rarity="rarity" :count="ownedCount(pid)" small />
            <span v-if="data.market.wanted_by[pid]" class="need">♥ {{ data.market.wanted_by[pid].join(', ') }}</span>
          </button>
        </div>
      </div>
      <div class="card">
        <b>2 · Con chi scambi</b>
        <p v-if="!data.market.others.length" class="small muted">Nessun compagno ha doppioni o desideri da mostrarti in questo momento.</p>
        <template v-else>
          <select v-model="mateId" class="mate-select" @change="want = null">
            <option :value="null" disabled>Scegli un compagno…</option>
            <option v-for="o in data.market.others" :key="o.user_id" :value="o.user_id">
              {{ o.name }} · {{ o.useful.length ? `${o.useful.length} ti ${o.useful.length === 1 ? 'manca' : 'mancano'}` : 'niente che ti manca' }}{{ o.useful_for_them.length ? ` · ${o.useful_for_them.length} tuoi gli servono` : '' }}
            </option>
          </select>

          <div v-if="mate" class="mate-panel">
            <!-- cosa ha di doppio: ti manca in evidenza -->
            <div class="small"><b>{{ mate.name }} ha di doppio</b>
              <span class="muted">· {{ mate.useful.length ? `${mate.useful.length} che ti ${mate.useful.length === 1 ? 'manca' : 'mancano'}` : 'nessuna che ti manca' }}</span></div>
            <p v-if="!mate.dupes.length" class="small muted">Non ha doppioni {{ RARITY[rarity].toLowerCase() }}.</p>
            <div v-else class="strip">
              <button v-for="pid in mate.dupes" :key="pid" class="pick" :class="{ on: want && want.player === pid, useful: mate.useful.includes(pid) }"
                @click="want = { user: mate.user_id, player: pid, name: mate.name }">
                <StickerCard :player="playerOf(pid)" :rarity="rarity" small />
                <span v-if="mate.useful.includes(pid)" class="need">ti manca</span>
              </button>
            </div>

            <!-- e a lui cosa manca tra i tuoi doppioni -->
            <div class="line-info small" :class="mate.useful_for_them.length ? 'ok' : 'muted'">
              <template v-if="mate.useful_for_them.length">
                🎁 Tra i tuoi doppioni gli {{ mate.useful_for_them.length === 1 ? 'manca' : 'mancano' }}:
                <b>{{ mate.useful_for_them.map((p) => playerOf(p).name).join(', ') }}</b>
              </template>
              <template v-else>Tra i tuoi doppioni non ce ne sono che gli mancano.</template>
            </div>
            <div v-if="give && mate.has.includes(give)" class="small warn">⚠️ {{ mate.name }} ha già {{ playerOf(give).name }}: difficile che accetti</div>
            <div v-else-if="give" class="small ok">✅ {{ mate.name }} non ha {{ playerOf(give).name }}</div>

            <!-- la sua lista dei desideri -->
            <div class="wishlist">
              <div class="small"><b>♥ Cosa cerca {{ mate.name }}</b></div>
              <p v-if="!mate.wishes_all.length" class="small muted">Non ha segnato figurine che cerca.</p>
              <div v-else class="chips">
                <span v-for="w in mate.wishes_all" :key="`${w.player_id}:${w.rarity}`" class="wchip" :class="[`r${w.rarity}`, { mine: wishIsMine(w) }]">
                  {{ playerOf(w.player_id).name }} · {{ RARITY[w.rarity] }}<template v-if="wishIsMine(w)"> ✓ ce l'hai doppia</template>
                </span>
              </div>
              <p v-if="mate.wishes_all.length" class="small muted">Con ✓ ce l'hai doppia: puoi offrirla in cambio.</p>
            </div>
          </div>
        </template>
      </div>
      <button class="btn-block btn-yellow big" :disabled="!give || !want || busy" @click="propose">
        {{ give && want ? `Proponi a ${want.name}: ${playerOf(give).name} ⇄ ${playerOf(want.player).name}` : 'Scegli cosa dai e cosa chiedi' }}
      </button>
      </template>

      <!-- le mie proposte -->
      <template v-if="data.trades.outgoing.length">
        <h2>📤 In attesa di risposta</h2>
        <div v-for="t in data.trades.outgoing" :key="t.id" class="card row small out">
          <span class="grow">A <b>{{ t.to.name }}</b>: dai {{ t.give.name }}, chiedi {{ t.want.name }} · <span v-if="t.kind === 'totw'" class="rt">🌟 Team of the Week</span><span v-else :class="`rt r${t.rarity}`">{{ RARITY[t.rarity] }}</span></span>
          <button class="btn-light btn-small" :disabled="busy" @click="act(t, 'cancel')">Ritira</button>
        </div>
      </template>

      <template v-if="data.trades.history.length">
        <h2>Storico</h2>
        <div class="card hist small">
          <div v-for="t in data.trades.history" :key="t.id" class="row between">
            <span>{{ t.from.name }} → {{ t.to.name }}: {{ t.give.name }} ⇄ {{ t.want.name }} ({{ t.kind === 'totw' ? 'Team of the Week' : RARITY[t.rarity].toLowerCase() }})</span>
            <span :class="`st ${t.status}`">{{ STATUS[t.status] }}</span>
          </div>
        </div>
      </template>
    </template>
  </div>
</template>

<script setup>
import SectionTabs from '../components/SectionTabs.vue'
import { stickerTabs } from '../sections'
import { computed, onMounted, ref } from 'vue'
import { api, refreshMe } from '../api'
import StickerCard from '../components/StickerCard.vue'
import TradesTotw from '../components/TradesTotw.vue'
import { checkAchievements } from '../achievements'

const RARITY = ['Bronzo', 'Argento', 'Oro', 'Platino']
const STATUS = { accepted: 'fatto', declined: 'rifiutato', cancelled: 'ritirato' }
const data = ref(null)
const album = ref(null)
const error = ref('')
const notice = ref('')
const busy = ref(false)
const rarity = ref(0)
const totwMode = ref(false)
const give = ref(null)
const want = ref(null)
const mateId = ref(null)
const mate = computed(() => data.value?.market.others.find((o) => o.user_id === mateId.value) || null)
// quello che cerca il compagno e che ho doppio io: lo posso offrire
const wishIsMine = (w) => (album.value?.owned[`${w.player_id}:${w.rarity}`] || 0) >= 2

const playerOf = (id) => album.value?.players.find((p) => p.id === id) || { name: '?', number: null }
const hasIt = (pid, r) => (album.value?.owned[`${pid}:${r}`] || 0) > 0
const ownedCount = (pid) => album.value?.owned[`${pid}:${rarity.value}`] || 1

async function load() {
  try {
    const [t, a] = await Promise.all([api(`/stickers/trades?rarity=${rarity.value}`), api('/stickers')])
    data.value = t
    album.value = a
  } catch (e) {
    error.value = e.message
  }
}
async function onTotwChanged(message) {
  notice.value = message || ''
  await load()
  refreshMe().catch(() => {})
}
function setRarity(i) {
  totwMode.value = false
  rarity.value = i
  give.value = want.value = null
  mateId.value = null
  load()
}
async function run(fn, message) {
  error.value = notice.value = ''
  busy.value = true
  try {
    const res = await fn()
    data.value = { trades: res.trades, market: res.market }
    album.value = await api('/stickers')
    if (message) notice.value = message
    refreshMe().catch(() => {})
  } catch (e) {
    error.value = e.message
    await load()
  } finally {
    busy.value = false
  }
}
const propose = () =>
  run(async () => {
    const res = await api('/stickers/trades', { method: 'POST', body: { rarity: rarity.value, give: give.value, want: want.value.player, to_user_id: want.value.user } })
    give.value = want.value = null
    return res
  }, 'Proposta inviata: ti avvisiamo quando risponde')
function act(t, action) {
  const msg = { accept: `Scambio fatto: ${t.give.name} è nel tuo album`, decline: 'Proposta rifiutata', cancel: 'Proposta ritirata' }[action]
  run(async () => {
    const res = await api(`/stickers/trades/${t.id}/${action}?rarity=${rarity.value}`, { method: 'POST' })
    // uno scambio del Team of the Week risponde con il suo mercato: la pagina tiene quello delle figurine normali
    return t.kind === 'totw' ? await api(`/stickers/trades?rarity=${rarity.value}`) : res
  }, msg).then(() => checkAchievements(true))
}
onMounted(load)
</script>

<style scoped>
.warn { color: #b3261e; font-weight: 600; }
.wish { color: #b0204a; font-weight: 600; }
.ok { color: #1b7a3a; font-weight: 600; }
h2 { margin: 18px 0 8px; }
.seg { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; margin-bottom: 10px; }
.seg button { background: var(--line); color: var(--text); padding: 9px 4px; font-size: 0.85rem; }
.seg button.on.r0 { background: #b87333; color: #fff; } .seg button.on.r1 { background: #aeb6bf; color: #1d1d1d; }
.seg button.on.r2 { background: #e0a800; color: #2a1a00; } .seg button.on.r3 { background: linear-gradient(120deg, #bff0ff, #ffd6f5); color: #1d1d1d; }
.seg button.rtotw.on { background: #000; color: #fff; box-shadow: 0 0 0 1px #d9a845 inset; }
.strip { display: flex; gap: 8px; overflow-x: auto; padding: 8px 2px 4px; -webkit-overflow-scrolling: touch; }
.pick { flex: none; width: 96px; background: none; padding: 3px; border-radius: 12px; border: 2px solid transparent; position: relative; color: inherit; }
.pick.on { border-color: var(--yellow); background: color-mix(in srgb, var(--yellow) 18%, transparent); }
.pick.useful { box-shadow: inset 0 0 0 1px var(--green); }
.need { position: absolute; top: -4px; left: 50%; transform: translateX(-50%); background: var(--green); color: #fff; font-size: 0.6rem; font-weight: 800; padding: 1px 6px; border-radius: 999px; white-space: nowrap; z-index: 8; }
.mate-select { width: 100%; margin-top: 8px; }
.mate-panel { margin-top: 12px; }
.line-info { margin-top: 8px; }
.wishlist { margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--line); }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; }
.wchip { background: #ffe3ea; color: #8a1a3b; border-radius: 999px; padding: 3px 10px; font-size: 0.78rem; font-weight: 600; }
.wchip.mine { background: var(--green-bg); color: var(--green); }
.big { padding: 14px; margin-top: 6px; }
.trade .who { margin-bottom: 8px; }
.swap { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 10px; max-width: 320px; margin: 0 auto; }
.side { display: flex; flex-direction: column; align-items: center; gap: 4px; }
.side .small { font-weight: 700; }
.arrow { font-size: 1.6rem; font-weight: 900; color: var(--muted); }
.actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 12px; }
.in { border: 2px solid var(--yellow); }
.out { gap: 8px; }
.rt { font-weight: 800; } .rt.r0 { color: #b87333; } .rt.r1 { color: #8b939c; } .rt.r2 { color: #c59200; } .rt.r3 { color: #6aa8c8; }
.hist > div { padding: 6px 0; border-bottom: 1px solid var(--line); gap: 8px; }
.hist > div:last-child { border-bottom: 0; }
.st { font-weight: 700; white-space: nowrap; } .st.accepted { color: var(--green); } .st.declined, .st.cancelled { color: var(--muted); }
</style>
