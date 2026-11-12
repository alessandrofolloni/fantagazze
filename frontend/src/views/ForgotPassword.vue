<template>
  <div class="auth">
    <h1>Password dimenticata</h1>
    <p class="muted">Scrivi la tua email: ti mandiamo un link per scegliere una nuova password.</p>
    <form v-if="!sent" class="card" @submit.prevent="submit">
      <div v-if="error" class="error">{{ error }}</div>
      <div class="field">
        <label for="email">Email</label>
        <input id="email" v-model="email" type="email" autocomplete="email" required />
      </div>
      <button class="btn-block" :disabled="loading">{{ loading ? 'Invio…' : 'Mandami il link' }}</button>
    </form>
    <div v-else class="card success">{{ message }}</div>
    <p class="center"><router-link to="/login" class="link">Torna ad accedere</router-link></p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '../api'

const email = ref('')
const error = ref('')
const message = ref('')
const sent = ref(false)
const loading = ref(false)

async function submit() {
  error.value = ''
  loading.value = true
  try {
    message.value = (await api('/auth/forgot', { method: 'POST', body: { email: email.value } })).message
    sent.value = true
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth { max-width: 420px; margin: 0 auto; padding: calc(32px + env(safe-area-inset-top)) 16px 40px; text-align: center; }
.auth form, .auth .card { text-align: left; margin-top: 20px; }
.link { color: var(--navy-2); font-weight: 700; }
@media (prefers-color-scheme: dark) { .link { color: var(--yellow); } }
</style>
