<template>
  <div v-if="state && (!compact || (state.support === 'ok' && state.key && !state.on && !dismissed))" class="card notif">
    <div class="row between">
      <b>🔔 Notifiche</b>
      <button v-if="compact" type="button" class="btn-light btn-small" @click="dismiss">Non ora</button>
    </div>
    <p class="small muted">
      Nuova giornata, promemoria prima che chiudano le scommesse se non hai giocato, e com'è andata a fine partita.
    </p>
    <p v-if="state.support === 'ios-install'" class="small">
      Su iPhone le notifiche funzionano solo con l'app aggiunta alla schermata Home: Safari → Condividi →
      <b>Aggiungi alla schermata Home</b>, poi apri l'app da lì e torna qui.
    </p>
    <p v-else-if="state.support === 'unsupported'" class="small">Questo browser non supporta le notifiche.</p>
    <p v-else-if="state.support === 'no-sw'" class="small">L'app non è ancora pronta per le notifiche: chiudila e riaprila, poi torna qui.</p>
    <p v-else-if="!state.key" class="small">Le notifiche non sono ancora attive sul server.</p>
    <template v-else>
      <div v-if="msg" :class="ok ? 'success' : 'error'">{{ msg }}</div>
      <div class="row wrap">
        <button v-if="!state.on" class="btn-yellow" :disabled="busy" @click="turnOn">{{ busy ? 'Attivo…' : 'Attiva le notifiche' }}</button>
        <template v-else>
          <span class="small on">✓ Attive su questo dispositivo</span>
          <button v-if="!compact" class="btn-light btn-small" :disabled="busy" @click="test">Prova</button>
          <button v-if="!compact" class="btn-light btn-small" :disabled="busy" @click="turnOff">Disattiva</button>
        </template>
      </div>
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { disablePush, enablePush, pushStatus } from '../push'

const props = defineProps({ compact: Boolean }) // compact: invito in home, sparisce una volta attive
const state = ref(null)
const busy = ref(false)
const msg = ref('')
const ok = ref(false)
const KEY = 'fv_push_dismissed'
const dismissed = ref(false)
try {
  dismissed.value = localStorage.getItem(KEY) === '1'
} catch {
  /* ignora */
}

async function refresh() {
  try {
    state.value = await pushStatus()
  } catch {
    state.value = null
  }
}
async function run(fn, good) {
  busy.value = true
  msg.value = ''
  try {
    await fn()
    ok.value = true
    msg.value = good
  } catch (e) {
    ok.value = false
    msg.value = e.message
  } finally {
    busy.value = false
    await refresh()
  }
}
const turnOn = () => run(enablePush, 'Notifiche attive!')
const turnOff = () => run(disablePush, 'Notifiche disattivate su questo dispositivo')
const test = () => run(async () => {
  const { sent } = await api('/push/test', { method: 'POST' })
  if (!sent) throw new Error('Non è partita: riprova a disattivarle e riattivarle')
}, 'Inviata: dovrebbe arrivare tra pochi secondi')
function dismiss() {
  dismissed.value = true
  try {
    localStorage.setItem(KEY, '1')
  } catch {
    /* ignora */
  }
}
onMounted(refresh)
</script>

<style scoped>
.notif { border-color: var(--yellow); }
.on { color: var(--green); font-weight: 700; }
</style>
