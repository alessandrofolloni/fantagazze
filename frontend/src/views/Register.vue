<template>
  <div class="auth">
    <img :src="logo" alt="Gazze Bulls" class="logo" @error="logo = '/icon-192.png'" />
    <h1>Crea il tuo account</h1>
    <p class="muted">Parti con 1.000 punti gratuiti. Niente soldi veri, solo gloria.</p>
    <form class="card" @submit.prevent="submit">
      <div v-if="error" class="error">{{ error }}</div>
      <div class="field">
        <label for="name">Nome (come ti vedono gli altri)</label>
        <input id="name" v-model="name" autocomplete="nickname" required maxlength="40" />
      </div>
      <div class="field">
        <label for="email">Email</label>
        <input id="email" v-model="email" type="email" autocomplete="email" required />
      </div>
      <div class="field">
        <label for="password">Password (almeno 8 caratteri)</label>
        <input id="password" v-model="password" type="password" autocomplete="new-password" minlength="8" required />
      </div>
      <div class="field">
        <label for="invite">{{ inviteRequired ? 'Codice squadra (te lo dà chi ti ha invitato)' : "Codice squadra (se te l'hanno dato)" }}</label>
        <input id="invite" v-model="invite" autocomplete="off" autocapitalize="characters" :required="inviteRequired" />
      </div>
      <label class="check small">
        <input v-model="accepted" type="checkbox" required />
        <span>Ho letto l'<router-link to="/privacy" target="_blank" class="link">informativa privacy</router-link> e la accetto.
          Se ho meno di 14 anni, un genitore è d'accordo.</span>
      </label>
      <button class="btn-block" :disabled="loading">{{ loading ? 'Creazione…' : 'Registrati' }}</button>
    </form>
    <!-- codice giusto: prima di creare l'account si conferma la squadra, perché poi non si cambia -->
    <div v-if="confirmTeam" class="overlay" @click.self="confirmTeam = ''">
      <div class="sheet">
        <h2>Entri nella squadra {{ confirmTeam }}</h2>
        <p>Il codice è giusto. L'account resta legato a questa squadra: <b>non si potrà cambiare</b>.</p>
        <p class="small muted">Se giochi anche in un'altra squadra, lì ti serve un altro account con un'altra email.</p>
        <button class="btn-block" :disabled="loading" @click="register">{{ loading ? 'Creazione…' : 'Sì, crea l\'account' }}</button>
        <button class="btn-light btn-block" style="margin-top: 8px" @click="confirmTeam = ''">No, torna indietro</button>
      </div>
    </div>
    <p class="center">Hai già un account? <router-link to="/login" class="link">Accedi</router-link></p>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, refreshMe, setSession } from '../api'

const logo = ref('/brand/logo-tondo.png') // stemma della squadra, se c'è

const inviteRequired = ref(false)
onMounted(async () => {
  try {
    inviteRequired.value = (await api('/rules')).invite_required
  } catch {
    /* il server lo controlla comunque */
  }
})

const router = useRouter()
const name = ref('')
const email = ref('')
const password = ref('')
const invite = ref('')
const error = ref('')
const accepted = ref(false)
const loading = ref(false)
const confirmTeam = ref('')

// Con un codice scritto: prima lo controllo e chiedo conferma della squadra; senza codice si registra subito.
async function submit() {
  error.value = ''
  if (!invite.value.trim()) return register()
  loading.value = true
  try {
    confirmTeam.value = (await api('/auth/check-invite', { method: 'POST', body: { invite_code: invite.value } })).team_name
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function register() {
  error.value = ''
  loading.value = true
  try {
    const { token, user } = await api('/auth/register', {
      method: 'POST',
      body: { name: name.value, email: email.value, password: password.value, invite_code: invite.value, accept_privacy: accepted.value },
    })
    setSession(token, user)
    await refreshMe() // carica le regole e, la prima volta, la guida
    router.replace('/')
  } catch (e) {
    confirmTeam.value = ''
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth { max-width: 420px; margin: 0 auto; padding: calc(32px + env(safe-area-inset-top)) 16px 40px; text-align: center; }
.auth form { text-align: left; margin-top: 20px; }
.logo { width: 72px; height: 72px; border-radius: 18px; margin-bottom: 10px; }
.check { display: flex; gap: 10px; align-items: flex-start; margin: 4px 0 14px; }
.check input { width: 20px; height: 20px; flex: none; margin-top: 2px; }
.link { color: var(--navy-2); font-weight: 700; }
.overlay { position: fixed; inset: 0; z-index: 40; background: rgb(0 0 0 / 0.45); display: flex; align-items: flex-end; justify-content: center; }
.sheet { width: 100%; max-width: 480px; background: var(--card); border-radius: 20px 20px 0 0; padding: 20px 16px calc(16px + env(safe-area-inset-bottom)); text-align: left; }
.sheet h2 { margin-top: 0; }
@media (min-width: 760px) { .overlay { align-items: center; } .sheet { border-radius: 20px; } }
@media (prefers-color-scheme: dark) { .link { color: var(--yellow); } }
</style>
