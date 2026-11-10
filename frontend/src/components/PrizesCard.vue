<template>
  <div v-if="store.rules" class="prizes">
    <div class="row between head">
      <strong>{{ over ? 'Girone finito' : 'In palio a fine girone' }}</strong>
      <span class="small">{{ over ? formatDay(end) : daysLeft === 0 ? 'ultimo giorno!' : `mancano ${daysLeft} giorni` }}</span>
    </div>

    <div class="prize first">
      <div class="medal" aria-hidden="true">🏆</div>
      <div class="grow">
        <div class="small label">1° posto{{ winner ? `: ${winner}` : '' }}</div>
        <b>{{ store.rules.prize_first }}</b>
      </div>
      <img v-if="showGhigiu" :src="GHIGIU" alt="Ghigiu Risto Pub" class="sponsor" @error="showGhigiu = false" />
    </div>

    <div class="prize last">
      <div class="medal" aria-hidden="true">🥐</div>
      <div class="grow">
        <div class="small label">Ultimo posto{{ loser ? `: ${loser}` : '' }}</div>
        <b>{{ store.rules.prize_last }}</b>
      </div>
    </div>

    <p class="small note">Si chiude il {{ formatDay(end) }}, a fine girone di ritorno: conta la classifica di quel giorno.</p>
    <p v-if="store.rules.prize_min_bets" class="small note">
      Per vincere la cena servono almeno <b>{{ store.rules.prize_min_bets }} giocate</b> e almeno
      <b>una giocata in metà delle giornate</b><template v-if="prize?.settled_matches"> (ora {{ prize.min_matches }} su {{ prize.settled_matches }})</template>.
      Il pronostico gratis da solo non basta.
    </p>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { store } from '../api'

// rows: la classifica già ordinata, per dire chi è in testa e chi in fondo adesso
// prize: requisiti per la cena (giocate e giornate minime), dalla classifica
const props = defineProps({ rows: { type: Array, default: () => [] }, prize: { type: Object, default: null } })
// percorso a runtime: il logo del ristorante si aggiunge in public/brand/ quando c'è
const GHIGIU = '/brand/ghigiu.png'
const showGhigiu = ref(true)

const end = computed(() => new Date(`${store.rules?.season_end}T23:59:59`))
const over = computed(() => Date.now() > end.value)
const daysLeft = computed(() => Math.max(0, Math.ceil((end.value - Date.now()) / 86400e3) - 1))
const formatDay = (d) => d.toLocaleDateString('it-IT', { day: 'numeric', month: 'long', year: 'numeric' })

// in testa e in fondo solo se non ci sono pari merito, altrimenti è ancora tutto aperto
// la cena: il primo tra chi ha i requisiti, se è da solo
const winner = computed(() => {
  if (props.rows.length < 2) return ''
  const r = props.rows.filter((x) => x.eligible !== false)
  return r.length && (r.length === 1 || r[1].rank !== r[0].rank) ? r[0].name : ''
})
const loser = computed(() => {
  const r = props.rows
  const last = r.at(-1)
  return r.length > 1 && last && r.filter((x) => x.rank === last.rank).length === 1 ? last.name : ''
})
</script>

<style scoped>
.prizes {
  background: linear-gradient(135deg, var(--navy), var(--navy-2));
  color: #fff;
  border-radius: var(--radius);
  padding: 14px;
  margin-bottom: 14px;
}
.head { margin-bottom: 10px; }
.head .small { color: var(--yellow); font-weight: 700; }
.prize {
  display: flex;
  align-items: center;
  gap: 12px;
  background: rgb(255 255 255 / 0.08);
  border-radius: 12px;
  padding: 10px 12px;
  margin-bottom: 8px;
}
.prize.first { border: 1px solid var(--yellow); }
.medal { font-size: 1.8rem; }
.label { color: var(--yellow); font-weight: 600; }
.sponsor { width: 64px; height: 64px; object-fit: contain; background: #fff; border-radius: 10px; padding: 4px; }
.note { margin: 6px 2px 0; opacity: 0.8; }
</style>
