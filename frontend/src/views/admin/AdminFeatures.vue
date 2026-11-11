<template>
  <div class="page">
    <AdminNav />
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="notice" class="success">{{ notice }}</div>
    <p class="small muted">Scegli cosa usa la squadra. Spegnere non cancella niente: se riaccendi, ritrovi tutto com'era.</p>
    <div v-if="!features" class="empty">Caricamento…</div>
    <template v-else>
      <label v-for="f in LIST" :key="f.key" class="card row feature" :class="{ off: f.key === 'court' && !features.scout }">
        <span class="ico" aria-hidden="true">{{ f.icon }}</span>
        <span class="grow">
          <b>{{ f.title }}</b>
          <span class="small muted detail">{{ f.detail }}</span>
        </span>
        <input type="checkbox" class="switch" :checked="features[f.key]" :disabled="saving || (f.key === 'court' && !features.scout)"
          @change="toggle(f.key, $event.target.checked)" />
      </label>
      <p class="small muted">Con scommesse e scout spenti restano la rosa, le partite e le statistiche inserite a mano dal referto.</p>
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
  { key: 'stickers', icon: '🃏', title: 'Figurine',
    detail: 'Album con le figurine di giocatori e allenatore in 4 rarità: una bustina al giorno e una in più per ogni giocata vinta. Le foto si caricano in Giocatori.' },
  { key: 'court', icon: '🏐', title: 'Campetto con le direzioni (dentro lo Scout)',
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

onMounted(async () => {
  try {
    features.value = (await api('/admin/features')).features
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
</style>
