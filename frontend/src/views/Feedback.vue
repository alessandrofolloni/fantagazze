<template>
  <div class="page">
    <h1>Segnala un problema</h1>
    <p class="small muted">Qualcosa non funziona o hai un'idea per migliorare l'app? Scrivilo qui: arriva per email a chi gestisce l'app, che può risponderti.</p>
    <div v-if="sent" class="success">Grazie! Segnalazione inviata.</div>
    <div v-if="error" class="error">{{ error }}</div>
    <form class="card" @submit.prevent="submit">
      <div class="seg">
        <button type="button" :class="{ on: kind === 'bug' }" @click="kind = 'bug'">🐞 Problema</button>
        <button type="button" :class="{ on: kind === 'idea' }" @click="kind = 'idea'">💡 Idea</button>
      </div>
      <div class="field">
        <label for="text">{{ kind === 'bug' ? 'Cosa è successo? Cosa stavi facendo?' : 'Cosa ti piacerebbe?' }}</label>
        <textarea id="text" v-model="text" rows="6" maxlength="2000" required />
      </div>
      <button class="btn-block" :disabled="sending || text.trim().length < 10">{{ sending ? 'Invio…' : 'Invia' }}</button>
    </form>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '../api'

const kind = ref('bug')
const text = ref('')
const error = ref('')
const sent = ref(false)
const sending = ref(false)

async function submit() {
  error.value = ''
  sent.value = false
  sending.value = true
  try {
    // la pagina da cui si arriva aiuta a capire dove è il problema
    const page = window.history.state?.back || ''
    await api('/feedback', { method: 'POST', body: { kind: kind.value, text: text.value, page } })
    sent.value = true
    text.value = ''
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<style scoped>
.seg { display: flex; gap: 6px; margin-bottom: 12px; }
.seg button { flex: 1; background: var(--bg); color: var(--text); border: 2px solid var(--line); padding: 10px 6px; }
.seg button.on { background: var(--navy); color: #fff; border-color: var(--navy); }
textarea { width: 100%; font: inherit; }
</style>
