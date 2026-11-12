<template>
  <div class="auth">
    <img :src="logo" alt="Gazze Bulls" class="logo" @error="logo = '/icon-192.png'" />
    <h1>FantaGazze</h1>
    <p class="muted">
      Il fanta delle <b>{{ info?.team_name || 'Gazze Bulls' }}</b><template v-if="info"> · {{ info.league_name }}</template>.<br />
      Scommetti punti sui compagni e scala la classifica.
    </p>
    <form class="card" @submit.prevent="submit">
      <div v-if="error" class="error">{{ error }}</div>
      <div class="field">
        <label for="email">Email</label>
        <input id="email" v-model="email" type="email" autocomplete="email" required />
      </div>
      <div class="field">
        <label for="password">Password</label>
        <input id="password" v-model="password" type="password" autocomplete="current-password" required />
      </div>
      <button class="btn-block" :disabled="loading">{{ loading ? 'Accesso…' : 'Accedi' }}</button>
      <p v-if="canReset" class="center small"><router-link to="/password-dimenticata" class="link">Password dimenticata?</router-link></p>
    </form>
    <p class="center small muted"><router-link to="/privacy" class="link">Privacy</router-link></p>
    <p class="center">Non hai un account? <router-link to="/registrati" class="link">Registrati</router-link></p>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, refreshMe, setSession } from '../api'

const logo = ref('/brand/logo-tondo.png') // stemma della squadra, se c'è

const router = useRouter()
const email = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)
const info = ref(null)
// il link per la nuova password compare solo se il server può mandare le email
const canReset = ref(false)

onMounted(async () => {
  api('/auth/privacy').then((f) => (canReset.value = !!f.reset)).catch(() => {})
  try {
    info.value = await api('/rules')
  } catch {
    /* il testo di riserva va bene */
  }
})

async function submit() {
  error.value = ''
  loading.value = true
  try {
    const { token, user } = await api('/auth/login', { method: 'POST', body: { email: email.value, password: password.value } })
    setSession(token, user)
    await refreshMe() // carica le regole e, la prima volta, la guida
    router.replace('/')
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth { max-width: 420px; margin: 0 auto; padding: calc(40px + env(safe-area-inset-top)) 16px 40px; text-align: center; }
.auth form { text-align: left; margin-top: 20px; }
.logo { width: 120px; height: 120px; border-radius: 50%; margin-bottom: 10px; object-fit: cover; }
.link { color: var(--navy-2); font-weight: 700; }
@media (prefers-color-scheme: dark) { .link { color: var(--yellow); } }
</style>
