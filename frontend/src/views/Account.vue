<template>
  <div class="account-page">
    <div class="row between">
      <h1>Il mio account</h1>
      <router-link to="/profilo" class="btn btn-light btn-small">‹ Profilo</router-link>
    </div>
    <p v-if="account" class="muted small">{{ account.name }} · {{ account.email }}</p>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="notice" class="success">{{ notice }}</div>

    <h2>Cambia password</h2>
    <form class="card" @submit.prevent="changePassword">
      <div class="field"><label for="cur">Password attuale</label>
        <input id="cur" v-model="current" type="password" autocomplete="current-password" required /></div>
      <div class="field"><label for="new">Nuova password (almeno 8 caratteri)</label>
        <input id="new" v-model="next" type="password" autocomplete="new-password" minlength="8" required /></div>
      <button class="btn-block">Cambia password</button>
      <p class="small muted">Gli altri telefoni e browser dovranno accedere di nuovo.</p>
    </form>

    <h2>Sicurezza</h2>
    <div class="card row between">
      <span class="small">Esci da tutti i dispositivi, anche da questo.</span>
      <button class="btn-light btn-small" @click="logoutAll">Esci ovunque</button>
    </div>

    <h2>I miei dati</h2>
    <div class="card stack">
      <p class="small">Scarica tutto quello che l'app sa di te, in un file leggibile.</p>
      <button class="btn-light btn-block" @click="exportData">Scarica i miei dati</button>
      <router-link to="/privacy" class="link small">Leggi l'informativa privacy</router-link>
    </div>

    <details class="danger-zone">
      <summary class="small muted">Elimina l'account</summary>
      <form class="card" @submit.prevent="deleteAccount">
        <p class="small">Cancella l'account e tutti i tuoi dati (punti, giocate, figurine). Non si torna indietro.</p>
        <input v-model="password" type="password" placeholder="La tua password" autocomplete="current-password" required />
        <button class="btn-danger btn-block" style="margin-top: 8px">Elimina tutto</button>
      </form>
    </details>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api, logout, setSession, store } from '../api'

const account = ref(null)
const current = ref('')
const next = ref('')
const password = ref('')
const error = ref('')
const notice = ref('')

onMounted(async () => {
  try {
    account.value = (await api('/me')).user
  } catch (e) {
    error.value = e.message
  }
})

async function run(fn, message) {
  error.value = notice.value = ''
  try {
    await fn()
    if (message) notice.value = message
  } catch (e) {
    error.value = e.message
  }
}

const changePassword = () =>
  run(async () => {
    const { token } = await api('/auth/password', { method: 'POST', body: { current: current.value, new: next.value } })
    setSession(token, store.user) // questo dispositivo resta dentro, gli altri no
    current.value = next.value = ''
  }, 'Password cambiata')

const logoutAll = () =>
  run(async () => {
    await api('/auth/logout-all', { method: 'POST' })
    logout()
    window.location.assign('/login')
  })

const exportData = () =>
  run(async () => {
    const data = await api('/auth/export')
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }))
    Object.assign(document.createElement('a'), { href: url, download: 'i-miei-dati.json' }).click()
    URL.revokeObjectURL(url)
  }, 'Dati scaricati')

const deleteAccount = () =>
  run(async () => {
    await api('/auth/account', { method: 'DELETE', body: { password: password.value } })
    logout()
    window.location.assign('/login')
  })
</script>

<style scoped>
.account-page { max-width: 520px; margin: 0 auto; padding: calc(24px + env(safe-area-inset-top)) 16px 40px; }
.link { color: var(--navy-2); font-weight: 700; }
.danger-zone { margin-top: 28px; }
@media (prefers-color-scheme: dark) { .link { color: var(--yellow); } }
</style>
