<template>
  <div class="page">
    <AdminNav />
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="notice" class="success">{{ notice }}</div>
    <p class="small muted">Scegli cosa usa la squadra. Spegnere non cancella niente: se riaccendi, ritrovi tutto com'era.</p>
    <div v-if="!features" class="empty">Caricamento…</div>
    <template v-else>
      <label v-for="f in LIST" :key="f.key" class="card row feature" :class="{ off: f.sub && !features.scout, sub: f.sub }">
        <span class="ico" aria-hidden="true">{{ f.icon }}</span>
        <span class="grow">
          <b>{{ f.title }}</b>
          <span class="small muted detail">{{ f.detail }}</span>
        </span>
        <input type="checkbox" class="switch" :checked="features[f.key]" :disabled="saving || (f.sub && !features.scout)"
          @change="toggle(f.key, $event.target.checked)" />
      </label>
      <p class="small muted">Con scommesse e scout spenti restano la rosa, le partite e le statistiche inserite a mano dal referto.</p>

      <h2>Nome dei punti e moneta</h2>
      <form class="card" @submit.prevent="saveCurrency">
        <label for="cur">Come si chiamano i punti (solo per la squadra)</label>
        <div class="row">
          <input id="cur" v-model="currency.name" maxlength="12" placeholder="pt" class="grow" />
          <button class="btn-small" :disabled="saving">Salva</button>
        </div>
        <div class="row coinrow">
          <Coin v-if="currency.coin_url" class="bigcoin" />
          <span v-else class="small muted">Nessuna immagine: resta il solito.</span>
          <label class="btn btn-light btn-small file">{{ currency.coin_url ? 'Cambia' : '🪙 Immagine nella moneta' }}
            <input type="file" accept="image/*" @change="coinPick($event)" />
          </label>
          <button v-if="currency.coin_url" type="button" class="btn-light btn-small" @click="coinRemove">Togli</button>
        </div>
        <p class="small muted">Per esempio «Bullini», con dentro la prima figurina azzurra. L'immagine si ritaglia quadrata al centro e compare accanto ai punti.</p>
      </form>

      <template v-if="features.stickers">
        <h2>Bustine in regalo</h2>
        <form class="card" @submit.prevent="savePacks">
          <label for="hours">Una bustina ogni quante ore</label>
          <div class="row">
            <input id="hours" v-model.number="packHours" type="number" :min="packMin" max="168" class="grow" required />
            <button class="btn-small" :disabled="saving">Salva</button>
          </div>
          <p class="small muted">24 = una al giorno, dalla mezzanotte. Minimo {{ packMin }} ore. Le bustine per le giocate vinte non cambiano.</p>
        </form>

        <h2>Contenuto delle bustine</h2>
        <form class="card" @submit.prevent="savePackConfig">
          <label for="cards">Carte per bustina</label>
          <input id="cards" v-model.number="cfg.cards" type="number" min="1" :max="cfg.max" required @change="resize" />
          <p class="small muted">Per ogni carta, la probabilità (in %) di ogni rarità: le quattro devono fare 100.</p>
          <table class="small cfg">
            <thead><tr><th /><th v-for="r in cfg.rarities" :key="r">{{ r }}</th><th>Totale</th></tr></thead>
            <tbody>
              <tr v-for="(o, i) in cfg.odds" :key="i">
                <td>{{ i + 1 }}ª</td>
                <td v-for="(v, j) in o" :key="j"><input v-model.number="o[j]" type="number" min="0" max="100" step="0.1" /></td>
                <td :class="{ bad: Math.abs(sum(o) - 100) > 0.01 }">{{ Math.round(sum(o) * 100) / 100 }}</td>
              </tr>
            </tbody>
          </table>
          <label for="jersey">Maglia diamante: probabilità per bustina (%)</label>
        <input id="jersey" v-model.number="cfg.jersey_pct" type="number" min="0" :max="cfg.jersey_max" step="0.01" required />
        <p class="small muted">Si aggiunge alle carte normali, solo se hai caricato la foto della maglia. Di base {{ String(cfg.jersey_default).replace('.', ',') }}% (circa 1 bustina su 150); 0 la spegne.</p>
        <div class="row">
            <button class="btn-small" :disabled="saving">Salva</button>
            <button type="button" class="btn-light btn-small" @click="resetPackConfig">Valori di base</button>
          </div>
          <p class="small muted">Chi apre una bustina può vedere queste probabilità con «ℹ️ Probabilità». Le carte speciali (Team of the Week,
            edizioni, maglie diamante) hanno la loro percentuale nelle Espansioni.</p>
        </form>
      </template>
    </template>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api, store } from '../../api'
import AdminNav from '../../components/AdminNav.vue'
import Coin from '../../components/Coin.vue'
import { readImage } from '../../imageFile'

const LIST = [
  { key: 'bets', icon: '🎟️', title: 'Scommesse',
    detail: 'Scommesse a punti, multiple, pronostici, classifica e obiettivi.' },
  { key: 'scout', icon: '📋', title: 'Scout',
    detail: 'Punto per punto durante la partita: punteggio, tabellino e posizioni in campo.' },
  { key: 'scout_positions', sub: true, icon: '🔄', title: 'Posizioni e rotazioni',
    detail: 'A inizio set si dice dove parte il palleggiatore: l\'app segue rotazioni e battuta, propone chi batte e conta i punti per rotazione.' },
  { key: 'scout_rally', sub: true, icon: '🏐', title: 'Azioni in campo',
    detail: 'Pulsante «Attacco in campo» (e «Battuta in campo» se non si seguono le posizioni): servono per i totali e l\'efficienza.' },
  { key: 'scout_quality', sub: true, icon: '✨', title: 'Qualità di attacchi e battute',
    detail: 'Per gli attacchi in campo +, − o murato ma coperto; per la battuta ++ (torna), + o −, nella barra di inizio scambio.' },
  { key: 'scout_rec', sub: true, icon: '📥', title: 'Ricezione',
    detail: 'Quando battono loro, la riga Ricezione con ++, +, − ed errore (ace loro) per chi riceve: un tocco.' },
  { key: 'scout_def', sub: true, icon: '🛡', title: 'Difesa',
    detail: 'Pulsante «Difesa» con ++, +, − per giocatore e, tra i punti loro, «Difesa mancata».' },
  { key: 'scout_opp', sub: true, icon: '🔢', title: 'Formazione avversari',
    detail: 'I numeri di maglia degli avversari in campo (con le posizioni anche da P1 a P6: l\'app segue la loro rotazione e dice chi batte). Spenta, il riquadro non compare.' },
  { key: 'stickers', icon: '🃏', title: 'Figurine',
    detail: 'Album con le figurine di giocatori e allenatore in 4 rarità: una bustina al giorno e una in più per ogni giocata vinta. Le foto si caricano in Giocatori.' },
  { key: 'court', sub: true, icon: '🏐', title: 'Campetto con le direzioni (dentro lo Scout)',
    detail: 'Si usa nella schermata dello Scout: dopo ogni attacco o battuta si trascina col dito la freccia, da dove parte a dove arriva la palla. Vale anche per gli attacchi loro, con il numero di chi attacca. Le frecce si vedono nel riepilogo della partita, filtrabili per giocatore e fondamentale, e nel PDF. Serve lo Scout acceso.' },
]
const currency = reactive({ name: '', coin_url: null })
function applyCurrency(c) {
  currency.name = c.name === 'pt' ? '' : c.name
  currency.coin_url = c.coin_url
  if (store.rules) store.rules.currency = c // il resto dell'app si aggiorna subito
}
async function saveCurrency() {
  error.value = notice.value = ''
  try {
    applyCurrency((await api('/admin/currency', { method: 'PUT', body: { name: currency.name } })).currency)
    notice.value = 'Nome dei punti salvato'
  } catch (e) {
    error.value = e.message
  }
}
async function coinPick(event) {
  error.value = notice.value = ''
  try {
    const image = await readImage(event.target.files[0], { max: 400, png: true })
    applyCurrency((await api('/admin/currency/image', { method: 'POST', body: { image } })).currency)
    notice.value = 'Moneta aggiornata'
  } catch (e) {
    error.value = e.message
  } finally {
    event.target.value = ''
  }
}
async function coinRemove() {
  applyCurrency((await api('/admin/currency/image', { method: 'DELETE' })).currency)
}
const features = ref(null)
const error = ref('')
const notice = ref('')
const saving = ref(false)

async function toggle(key, value) {
  error.value = ''
  notice.value = ''
  saving.value = true
  try {
    features.value = (await api('/admin/features', { method: 'PUT', body: { [key]: value } })).features
    if (store.rules) store.rules.features = features.value // menu e pagine si aggiornano subito
    notice.value = 'Salvato'
  } catch (e) {
    error.value = e.message
  } finally {
    saving.value = false
  }
}

const cfg = reactive({ cards: 3, max: 6, odds: [], rarities: [], default: [], jersey_pct: 0.67, jersey_default: 0.67, jersey_max: 20 })
const sum = (o) => o.reduce((a, b) => a + (Number(b) || 0), 0)
function resize() {
  const n = Math.min(cfg.max, Math.max(1, Number(cfg.cards) || 1))
  cfg.cards = n
  while (cfg.odds.length < n) cfg.odds.push([...(cfg.default[cfg.odds.length] || cfg.default[cfg.default.length - 1])])
  cfg.odds.length = n
}
async function loadPackConfig() {
  Object.assign(cfg, await api('/admin/pack-config'))
}
async function savePackConfig() {
  error.value = notice.value = ''
  try {
    Object.assign(cfg, await api('/admin/pack-config', { method: 'PUT', body: { cards: cfg.cards, odds: cfg.odds, jersey_pct: cfg.jersey_pct } }))
    notice.value = 'Contenuto delle bustine salvato'
  } catch (e) {
    error.value = e.message
  }
}
async function resetPackConfig() {
  try {
    Object.assign(cfg, await api('/admin/pack-config', { method: 'PUT', body: { reset: true } }))
    notice.value = 'Valori di base ripristinati'
  } catch (e) {
    error.value = e.message
  }
}
const packHours = ref(24)
const packMin = ref(6)
async function savePacks() {
  error.value = ''
  notice.value = ''
  try {
    packHours.value = (await api('/admin/packs', { method: 'PUT', body: { hours: packHours.value } })).hours
    notice.value = 'Salvato'
  } catch (e) {
    error.value = e.message
  }
}

onMounted(async () => {
  try {
    features.value = (await api('/admin/features')).features
    applyCurrency((await api('/admin/currency')).currency)
    const packs = await api('/admin/packs')
    packHours.value = packs.hours
    packMin.value = packs.min
    await loadPackConfig()
  } catch (e) {
    error.value = e.message
  }
})
</script>

<style scoped>
.cfg { width: 100%; border-collapse: collapse; margin: 8px 0; }
.cfg th, .cfg td { padding: 3px; text-align: center; }
.cfg input { width: 100%; min-width: 48px; padding: 6px 4px; text-align: center; }
.cfg .bad { color: var(--red); font-weight: 800; }
.feature { align-items: center; cursor: pointer; }
.feature.off { opacity: 0.5; }
.ico { font-size: 1.4rem; }
.detail { display: block; }
.switch { width: 46px; height: 26px; flex: none; accent-color: var(--green); }
.feature.sub { margin-left: 18px; border-left: 3px solid var(--line); }
.coinrow { margin-top: 10px; align-items: center; flex-wrap: wrap; }
.bigcoin :deep(.coin), .bigcoin { width: 2.4rem; height: 2.4rem; }
.file input { display: none; }
</style>
