<template>
  <!-- Scambi del Team of the Week: un tuo doppione per un doppione di un compagno (carte di settimane e giocatori diversi vanno bene) -->
  <div>
    <p class="small muted">Le carte nere del Team of the Week si scambiano tra loro: un tuo doppione per un doppione di un compagno.</p>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="!market" class="empty">Caricamento…</div>
    <template v-else>
      <div class="card">
        <b>1 · Tu dai</b>
        <p v-if="!market.my_dupes.length" class="small muted">Non hai doppioni del Team of the Week da offrire.</p>
        <div v-else class="strip">
          <button v-for="id in market.my_dupes" :key="id" class="pick" :class="{ on: give === id, useful: !!market.wanted_by[id] }" @click="give = id">
            <StickerCard :player="playerOf(info(id).player_id)" :rarity="3" :count="market.my_counts[id]" small :special="info(id)" />
            <span v-if="market.wanted_by[id]" class="need">♥ {{ market.wanted_by[id].join(', ') }}</span>
            <span class="cap">{{ info(id).match }}</span>
          </button>
        </div>
      </div>

      <div class="card">
        <b>2 · Con chi scambi</b>
        <p v-if="!market.others.length" class="small muted">Nessun compagno ha doppioni o carte cercate del Team of the Week in questo momento.</p>
        <template v-else>
          <select v-model="mateId" class="mate-select" @change="want = null">
            <option :value="null" disabled>Scegli un compagno…</option>
            <option v-for="o in market.others" :key="o.user_id" :value="o.user_id">
              {{ o.name }} · {{ o.useful.length ? `${o.useful.length} ${o.useful.length === 1 ? 'ti manca' : 'ti mancano'}` : 'niente che ti manca' }}{{ o.wants_from_me.length ? ` · cerca ${o.wants_from_me.length} dei tuoi` : '' }}
            </option>
          </select>
          <div v-if="mate" class="mate-panel">
            <div class="small"><b>{{ mate.name }} ha di doppio</b>
              <span class="muted">· {{ mate.useful.length ? `${mate.useful.length} che ti ${mate.useful.length === 1 ? 'manca' : 'mancano'}` : 'nessuna che ti manca' }}</span></div>
            <p v-if="!mate.dupes.length" class="small muted">Non ha doppioni del Team of the Week.</p>
            <div v-else class="strip">
              <button v-for="id in mate.dupes" :key="id" class="pick" :class="{ on: want === id, useful: mate.useful.includes(id) }" @click="want = id">
                <StickerCard :player="playerOf(info(id).player_id)" :rarity="3" small :special="info(id)" />
                <span v-if="market.my_wishes.includes(id)" class="need">♥ la cerchi</span>
                <span v-else-if="mate.useful.includes(id)" class="need">ti manca</span>
                <span class="cap">{{ info(id).match }}</span>
              </button>
            </div>
            <div class="small" :class="mate.useful_for_them.length ? 'ok' : 'muted'">
              <template v-if="mate.useful_for_them.length">
                🎁 Tra i tuoi doppioni gli {{ mate.useful_for_them.length === 1 ? 'manca' : 'mancano' }}:
                <b>{{ mate.useful_for_them.map((id) => label(id)).join(', ') }}</b>
              </template>
              <template v-else>Tra i tuoi doppioni non ce ne sono che gli mancano.</template>
            </div>
            <div class="wishlist">
              <div class="small"><b>♥ Cosa cerca {{ mate.name }}</b></div>
              <p v-if="!mate.wishes.length" class="small muted">Non ha segnato carte del Team of the Week che cerca.</p>
              <div v-else class="chips">
                <span v-for="id in mate.wishes" :key="id" class="wchip" :class="{ mine: market.my_dupes.includes(id) }">
                  {{ label(id) }}<template v-if="market.my_dupes.includes(id)"> ✓ ce l'hai doppia</template>
                </span>
              </div>
            </div>
            <div v-if="give && mate.has.includes(give)" class="small warn">⚠️ {{ mate.name }} ha già {{ label(give) }}: difficile che accetti</div>
            <div v-else-if="give" class="small ok">✅ {{ mate.name }} non ha {{ label(give) }}</div>
          </div>
        </template>
      </div>

      <button class="btn-block btn-yellow big" :disabled="!give || !want || busy" @click="propose">
        {{ give && want ? `Proponi a ${mate.name}: ${label(give)} ⇄ ${label(want)}` : 'Scegli cosa dai e cosa chiedi' }}
      </button>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'
import StickerCard from './StickerCard.vue'

const props = defineProps({ players: { type: Array, default: () => [] } })
const emit = defineEmits(['changed'])
const market = ref(null)
const error = ref('')
const busy = ref(false)
const give = ref(null)
const want = ref(null)
const mateId = ref(null)

const mate = computed(() => market.value?.others.find((o) => o.user_id === mateId.value) || null)
const info = (id) => market.value.cards[id]
const playerOf = (id) => props.players.find((p) => p.id === id) || { name: '?', number: null }
const label = (id) => `${playerOf(info(id).player_id).name} ★${info(id).nth}`

async function load() {
  try {
    market.value = (await api('/stickers/trades?kind=totw')).market
  } catch (e) {
    error.value = e.message
  }
}
async function propose() {
  error.value = ''
  busy.value = true
  try {
    await api('/stickers/trades', { method: 'POST', body: { kind: 'totw', to_user_id: mateId.value, give: give.value, want: want.value } })
    give.value = want.value = null
    await load()
    emit('changed', 'Proposta inviata: ti avvisiamo quando risponde')
  } catch (e) {
    error.value = e.message
    await load()
  } finally {
    busy.value = false
  }
}
onMounted(load)
defineExpose({ load })
</script>

<style scoped>
.strip { display: flex; gap: 8px; overflow-x: auto; padding: 8px 2px 4px; -webkit-overflow-scrolling: touch; }
.pick { flex: none; width: 96px; display: flex; flex-direction: column; align-items: stretch; background: none; padding: 3px; border-radius: 12px; border: 2px solid transparent; position: relative; color: inherit; }
.pick.on { border-color: var(--yellow); background: color-mix(in srgb, var(--yellow) 18%, transparent); }
.pick.useful { box-shadow: inset 0 0 0 1px var(--green); }
.cap { display: block; width: 100%; font-size: 0.62rem; color: var(--muted); text-align: center; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.need { position: absolute; top: -4px; left: 50%; transform: translateX(-50%); background: var(--green); color: #fff; font-size: 0.6rem; font-weight: 800; padding: 1px 6px; border-radius: 999px; white-space: nowrap; }
.mate-select { width: 100%; margin-top: 8px; }
.mate-panel { margin-top: 12px; }
.warn { color: #b3261e; font-weight: 600; }
.wishlist { margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--line); }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; }
.wchip { background: #ffe3ea; color: #8a1a3b; border-radius: 999px; padding: 3px 10px; font-size: 0.78rem; font-weight: 600; }
.wchip.mine { background: var(--green-bg); color: var(--green); }
.ok { color: #1b7a3a; font-weight: 600; }
.big { padding: 14px; margin-top: 6px; }
</style>
