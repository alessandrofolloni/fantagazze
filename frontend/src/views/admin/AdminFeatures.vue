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
      </template>
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api, store } from '../../api'
import AdminNav from '../../components/AdminNav.vue'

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
    const packs = await api('/admin/packs')
    packHours.value = packs.hours
    packMin.value = packs.min
  } catch (e) {
    error.value = e.message
  }
})
</script>

<style scoped>
.feature { align-items: center; cursor: pointer; }
.feature.off { opacity: 0.5; }
.ico { font-size: 1.4rem; }
.detail { display: block; }
.switch { width: 46px; height: 26px; flex: none; accent-color: var(--green); }
.feature.sub { margin-left: 18px; border-left: 3px solid var(--line); }
</style>
