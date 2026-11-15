<template>
  <div class="card prediction">
    <b>🔮 Pronostico del risultato</b> <span class="small prize">· +{{ p.prize }} {{ currencyName() }} se indovini</span>

    <template v-if="open">
      <p class="small muted">Scegli come finisce in set: puoi cambiarlo fino all'inizio della partita. È gratis.</p>
      <div class="scores">
        <button v-for="s in SCORES" :key="s" type="button" :class="{ on: p.mine === s, win: s.startsWith('3') }"
          :disabled="saving" @click="choose(s)">{{ s }}</button>
      </div>
      <div class="small muted legend"><span>vinciamo</span><span>perdiamo</span></div>
      <div v-if="error" class="error">{{ error }}</div>
    </template>

    <template v-else>
      <p class="small">
        <template v-if="p.mine">Il tuo pronostico: <b>{{ p.mine }}</b>
          <span v-if="p.correct === true" class="ok"> ✓ indovinato, +{{ p.prize }} punti!</span>
          <span v-else-if="p.correct === false" class="muted"> · non indovinato</span>
        </template>
        <template v-else><span class="muted">Non hai fatto il pronostico.</span></template>
      </p>
      <div v-if="p.all?.length" class="all small">
        <span v-for="x in p.all" :key="x.name" class="chip" :class="{ ok: x.correct }">{{ x.name }} {{ x.score }}</span>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { api, currencyName } from '../api'

const props = defineProps({ matchId: Number, prediction: Object, open: Boolean })
const p = ref({ ...props.prediction })
const saving = ref(false)
const error = ref('')
const SCORES = ['3-0', '3-1', '3-2', '2-3', '1-3', '0-3']

async function choose(score) {
  error.value = ''
  saving.value = true
  const [w, l] = score.split('-').map(Number)
  try {
    await api(`/matches/${props.matchId}/prediction`, { method: 'PUT', body: { sets_won: w, sets_lost: l } })
    p.value.mine = score
  } catch (e) {
    error.value = e.message
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.prediction { border-color: var(--navy-2); }
.prize { color: var(--green); font-weight: 700; }
.scores { display: grid; grid-template-columns: repeat(6, 1fr); gap: 6px; margin-top: 8px; }
.scores button { padding: 10px 0; background: var(--bg); color: var(--text); border: 2px solid var(--line); font-weight: 800; }
.scores button.win { border-color: var(--green-bg); }
.scores button.on { background: var(--navy); color: #fff; border-color: var(--navy); }
.legend { display: flex; justify-content: space-between; margin-top: 4px; }
.ok { color: var(--green); font-weight: 700; }
.all { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { background: var(--bg); border-radius: 999px; padding: 3px 9px; }
.chip.ok { background: var(--green-bg); }
</style>
