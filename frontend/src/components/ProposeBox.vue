<template>
  <div class="card propose">
    <button v-if="!open" type="button" class="opener" @click="open = true">
      <span class="ico" aria-hidden="true">💡</span>
      <span class="grow">
        <b>Proponi una giocata</b>
        <span class="small muted detail">Scrivila come ti viene: l'AI la controlla, le dà una quota e la pubblichi per tutti</span>
      </span>
      <span aria-hidden="true">›</span>
    </button>

    <template v-else>
      <div class="row between">
        <b>💡 Proponi una giocata</b>
        <button type="button" class="btn-light btn-small" @click="reset(true)">Chiudi</button>
      </div>

      <!-- 1. scrivi -->
      <form v-if="!result" @submit.prevent="evaluate">
        <textarea v-model="text" rows="3" maxlength="300" :disabled="loading"
          placeholder="Es. «Rossi fa almeno 2 ace», «il coach chiama un timeout nel primo set», «vinciamo il secondo set ai vantaggi»" />
        <div class="row between small muted">
          <span>Deve riguardare questa partita e si deve poter verificare a fine gara.</span>
          <span>{{ text.length }}/300</span>
        </div>
        <div v-if="error" class="error" style="margin-top: 8px">{{ error }}</div>
        <button class="btn-block" :disabled="loading || text.trim().length < 5" style="margin-top: 10px">
          {{ loading ? "L'AI la sta valutando…" : 'Valuta con l\'AI' }}
        </button>
      </form>

      <!-- 2a. accettata: anteprima e conferma -->
      <div v-else-if="result.accepted" class="preview">
        <div class="small muted">Diventa così:</div>
        <div class="row between">
          <div class="label grow">{{ result.label }}</div>
          <div class="odds">{{ formatOdds(result.odds) }}</div>
        </div>
        <p class="small muted">
          {{ result.automatic ? "L'esito si calcola da solo a fine partita." : "L'esito lo decide l'admin a fine partita." }}
          <template v-if="result.reason"> {{ result.reason }}</template>
        </p>
        <div v-if="error" class="error">{{ error }}</div>
        <div class="row">
          <button class="grow btn-yellow" :disabled="loading" @click="publish">{{ loading ? 'Pubblico…' : 'Pubblica per tutti' }}</button>
          <button class="btn-light" :disabled="loading" @click="reset(false)">Riscrivi</button>
        </div>
      </div>

      <!-- 2b. rifiutata -->
      <div v-else class="preview">
        <p class="rejected">{{ result.reason }}</p>
        <button class="btn-light btn-block" @click="reset(false)">Prova a riscriverla</button>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { api, formatOdds } from '../api'

const props = defineProps({ matchId: Number })
const emit = defineEmits(['published'])
const open = ref(false)
const text = ref('')
const result = ref(null)
const loading = ref(false)
const error = ref('')

async function evaluate() {
  error.value = ''
  loading.value = true
  try {
    result.value = (await api(`/matches/${props.matchId}/proposals`, { method: 'POST', body: { text: text.value } })).proposal
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function publish() {
  error.value = ''
  loading.value = true
  try {
    await api(`/proposals/${result.value.id}/publish`, { method: 'POST' })
    emit('published', result.value.label)
    reset(true)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function reset(close) {
  result.value = null
  error.value = ''
  if (close) {
    open.value = false
    text.value = ''
  }
}
</script>

<style scoped>
.propose { border-color: var(--yellow); }
.opener { width: 100%; display: flex; align-items: center; gap: 10px; background: none; color: var(--text); padding: 0; text-align: left; font-weight: 400; }
.ico { font-size: 1.4rem; }
.detail { display: block; }
textarea { margin: 10px 0 6px; resize: vertical; }
.preview { margin-top: 10px; }
.preview .label { font-weight: 700; font-size: 1.05rem; }
.preview p { margin: 8px 0 10px; }
.rejected { background: var(--amber-bg); padding: 10px 12px; border-radius: 10px; }
</style>
