<template>
  <div class="auth">
    <h1>Nuova password</h1>
    <form v-if="!done" class="card" @submit.prevent="submit">
      <div v-if="error" class="error">{{ error }}</div>
      <div class="field">
        <label for="password">Nuova password (almeno 8 caratteri)</label>
        <input id="password" v-model="password" type="password" autocomplete="new-password" minlength="8" required />
      </div>
      <button class="btn-block" :disabled="loading">{{ loading ? 'Salvo…' : 'Salva la password' }}</button>
    </form>
    <div v-else class="card success">Fatto: la password è cambiata. Ora puoi accedere.</div>
    <p class="center"><router-link :to="done ? '/login' : '/password-dimenticata'" class="link">{{ done ? 'Accedi' : 'Chiedi un nuovo link' }}</router-link></p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'

const route = useRoute()
const password = ref('')
const error = ref('')
const done = ref(false)
const loading = ref(false)

async function submit() {
  error.value = ''
  loading.value = true
  try {
    await api('/auth/reset', { method: 'POST', body: { token: String(route.query.token || ''), password: password.value } })
    done.value = true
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
