<template>
  <div class="page">
    <h1>Scout</h1>
    <p class="small muted">
      Durante la partita segni ogni punto, nostro o loro, e chi l'ha fatto; a inizio set indichi chi è in campo e
      poi i cambi. I set si chiudono da soli. I compagni vedono tutto in diretta; a fine partita l'admin controlla e
      chiude la giornata.
    </p>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="matches === null" class="empty">Caricamento…</div>
    <div v-else-if="!matches.length" class="empty">Nessuna partita pubblicata da scoutare</div>
    <MatchCard v-for="m in matches" :key="m.id" :match="m" :to="m.can_scout ? `/scout/${m.id}` : `/partite/${m.id}`">
      <template v-if="m.can_scout">
        <b>Apri lo scout →</b>
        <span v-if="m.set_scores.length"> · {{ m.set_scores.map((x) => x.join('-')).join(', ') }}</span>
        <span v-else-if="!m.scouted"> · ancora da iniziare</span>
      </template>
      <template v-else>Lo scout si apre all'orario d'inizio</template>
    </MatchCard>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { loadScoutList } from '../scoutCache'
import MatchCard from '../components/MatchCard.vue'

const matches = ref(null)
const error = ref('')

onMounted(async () => {
  try {
    const res = await loadScoutList()
    matches.value = res.matches
    if (res.cached) error.value = 'Senza internet: elenco salvato sul telefono. Le partite già scaricate si aprono lo stesso.'
  } catch (e) {
    error.value = e.message
    matches.value = []
  }
})
</script>
