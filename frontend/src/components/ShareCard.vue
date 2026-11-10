<template>
  <div v-if="text" class="card share">
    <b>📣 Condividi nel gruppo</b>
    <pre class="msg">{{ text }}</pre>
    <div class="row wrap">
      <a :href="`https://wa.me/?text=${encodeURIComponent(text)}`" target="_blank" rel="noopener" class="btn btn-yellow">WhatsApp</a>
      <button class="btn-light" @click="copy">{{ copied ? 'Copiato ✓' : 'Copia testo' }}</button>
      <button v-if="canShare" class="btn-light" @click="share">Altro…</button>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api, formatDate, store } from '../api'

// Messaggio pronto per il gruppo: all'apertura della giornata o, a giornata chiusa, risultato e classifica.
const props = defineProps({ match: Object })
const text = ref('')
const copied = ref(false)
const canShare = typeof navigator !== 'undefined' && !!navigator.share
const link = (path = '') => `${window.location.origin}${path}`

async function build() {
  const m = props.match
  const team = store.rules?.team_name || 'Noi'
  const vs = `${team} ${m.home ? 'vs' : '@'} ${m.opponent.name}`
  if (m.status === 'open') {
    text.value = [
      `🏐 FantaGazze: aperte le scommesse per ${vs}!`,
      `${m.options.length} scommesse, si chiude ${formatDate(m.starts_at)}.`,
      'Fate anche il pronostico del risultato esatto 🔮',
      link(`/partite/${m.id}`),
    ].join('\n')
  } else if (m.status === 'settled') {
    const [board, recap] = await Promise.all([api('/leaderboard'), api(`/matches/${m.id}/recap`).catch(() => null)])
    const rows = board.leaderboard
    const medals = ['🥇', '🥈', '🥉']
    const lines = [`🏁 ${vs}: ${m.sets_won === 3 ? 'vinta' : 'persa'} ${m.sets_won}-${m.sets_lost}!`]
    if (recap?.top_scorer) lines.push(`🏐 Miglior marcatore: ${recap.top_scorer.name} (${recap.top_scorer.points} punti)`)
    if (recap?.best) lines.push(`👑 Re della giornata: ${recap.best.name} (+${recap.best.net})`)
    if (recap?.lucky) lines.push(`🍀 Colpo grosso: ${recap.lucky.name} a quota ${String(recap.lucky.odds).replace('.', ',')}`)
    if (recap?.exact?.length) lines.push(`🔮 Risultato esatto: ${recap.exact.join(', ')}`)
    lines.push('', 'Classifica:')
    rows.slice(0, 3).forEach((r, i) => lines.push(`${medals[i]} ${r.name} ${r.total}`))
    if (rows.length > 3) lines.push(`🥐 Ultimo: ${rows.at(-1).name} ${rows.at(-1).total}`)
    lines.push('', link('/classifica'))
    text.value = lines.join('\n')
  }
}
async function copy() {
  try {
    await navigator.clipboard.writeText(text.value)
    copied.value = true
    setTimeout(() => (copied.value = false), 2000)
  } catch {
    /* niente appunti: resta il pulsante WhatsApp */
  }
}
async function share() {
  try {
    await navigator.share({ text: text.value })
  } catch {
    /* annullato */
  }
}
onMounted(build)
</script>

<style scoped>
.share { border-color: var(--green); }
.msg { white-space: pre-wrap; font-family: inherit; font-size: 0.85rem; background: var(--bg); border-radius: 10px; padding: 10px; margin: 10px 0; }
</style>
