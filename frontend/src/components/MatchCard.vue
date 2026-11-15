<template>
  <component :is="to ? 'router-link' : 'div'" :to="to" class="card" :class="{ link: !!to }">
    <div class="row between">
      <div class="grow">
        <div class="title">{{ match.home ? 'vs' : '@' }} {{ match.opponent.name }}</div>
        <div class="muted small">{{ formatDate(match.starts_at) }} · {{ match.home ? 'in casa' : 'in trasferta' }}</div>
        <!-- dove si gioca: un tocco apre la mappa (senza aprire la partita) -->
        <span v-if="match.venue || match.address" class="venue" role="link" tabindex="0" @click.prevent.stop="openMap" @keyup.enter.prevent.stop="openMap">
          📍 {{ [match.venue, match.address].filter(Boolean).join(' · ') }} <u>mappa</u>
        </span>
      </div>
      <div v-if="match.sets_won != null && match.status === 'settled'" class="score" :class="match.sets_won === 3 ? 'w' : 'l'">
        {{ match.sets_won }}-{{ match.sets_lost }}
      </div>
      <div v-else-if="match.status === 'locked' && match.set_scores?.length" class="live-score">
        <span class="badge locked">{{ ended ? 'Finita' : 'Live' }}</span>
        <span class="score">{{ match.sets_won }}-{{ match.sets_lost }}</span>
        <span class="small muted">{{ ended ? 'punti in arrivo' : match.set_scores.at(-1).join('-') }}</span>
      </div>
      <span v-else class="badge" :class="match.status">{{ calendar && match.status === 'draft' ? 'In programma' : STATUS_LABEL[match.status] }}</span>
    </div>
    <div v-if="$slots.default" class="extra small muted"><slot /></div>
  </component>
</template>

<script setup>
import { computed } from 'vue'
import { formatDate, STATUS_LABEL } from '../api'

const props = defineProps({ match: Object, to: String, calendar: Boolean }) // calendar: nell'elenco di tutti, una bozza è «in programma»
// finita sul campo ma l'admin non ha ancora chiuso la giornata
const openMap = () => {
  const q = encodeURIComponent([props.match.venue, props.match.address].filter(Boolean).join(', '))
  window.open(`https://www.google.com/maps/search/?api=1&query=${q}`, '_blank', 'noopener')
}
const ended = computed(() => props.match.sets_won === 3 || props.match.sets_lost === 3)
</script>

<style scoped>
.title { font-weight: 700; font-size: 1.05rem; }
.score { font-weight: 800; font-size: 1.2rem; font-variant-numeric: tabular-nums; }
.score.w { color: var(--green); }
.score.l { color: var(--red); }
.extra { margin-top: 8px; }
.venue { display: inline-block; margin-top: 4px; font-size: 0.8rem; color: var(--navy-2); cursor: pointer; }
.venue u { text-underline-offset: 2px; }
.live-score { display: flex; flex-direction: column; align-items: flex-end; gap: 2px; }
.live-score .score { font-size: 1.05rem; }
</style>
