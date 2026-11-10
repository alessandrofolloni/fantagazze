<template>
  <div v-if="status && !allDone" class="card setup">
    <div class="row between">
      <strong>Primi passi da admin</strong>
      <span class="small muted">{{ doneCount }}/{{ steps.length }}</span>
    </div>
    <router-link v-for="s in steps" :key="s.text" :to="s.to" class="step" :class="{ done: s.done }">
      <span class="check" aria-hidden="true">{{ s.done ? '✓' : '' }}</span>
      <span class="grow">
        <b>{{ s.text }}</b>
        <span class="small muted detail">{{ s.detail }}</span>
      </span>
      <span v-if="!s.done" aria-hidden="true">›</span>
    </router-link>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, feature } from '../api'

const status = ref(null)

const steps = computed(() => {
  const s = status.value
  return [
    { text: 'Censisci la rosa', detail: s.players ? `${s.players} giocatori` : 'nome, numero e ruolo di ognuno',
      done: s.players >= 6, to: '/admin/giocatori' },
    { text: 'Inserisci le squadre del girone', detail: s.opponents ? `${s.opponents} squadre` : 'con la loro forza da 1 a 5',
      done: s.opponents > 0, to: '/admin/avversari' },
    { text: 'Crea e pubblica la prossima partita', detail: feature('bets') ? 'le scommesse le genera l\'app' : 'avversario, data e ora',
      done: s.published > 0, to: '/admin/partite' },
    { text: 'Invita i compagni', detail: s.users > 1 ? `${s.users - 1} iscritti` : 'mandagli il link dell\'app',
      done: s.users > 1, to: '/admin/utenti' },
    { text: 'Scegli chi fa lo scout', detail: 'Utenti → Abilita scout (o lo fai tu)',
      done: s.scorers > 0, to: '/admin/utenti', scout: true },
  ].filter((step) => !step.scout || feature('scout'))
})
const doneCount = computed(() => steps.value.filter((s) => s.done).length)
const allDone = computed(() => doneCount.value === steps.value.length)

onMounted(async () => {
  try {
    status.value = await api('/admin/setup')
  } catch {
    /* la lista è solo un aiuto: se non carica non la mostro */
  }
})
</script>

<style scoped>
.setup { border-color: var(--navy-2); }
.step { display: flex; align-items: center; gap: 10px; padding: 10px 0 0; }
.step + .step { border-top: 1px solid var(--line); margin-top: 10px; }
.check {
  width: 22px;
  height: 22px;
  flex: none;
  border-radius: 50%;
  border: 2px solid var(--line);
  display: grid;
  place-items: center;
  font-size: 0.8rem;
  font-weight: 800;
}
.done .check { background: var(--green); border-color: var(--green); color: #fff; }
.detail { display: block; }
.done b { text-decoration: line-through; color: var(--muted); }
</style>
