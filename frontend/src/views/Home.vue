<template>
  <div class="page">
    <div class="team small muted">{{ store.rules?.team_name }} · {{ store.rules?.league_name }}</div>
    <PackBanner />
    <TodoCard v-if="store.user?.can_scout || store.user?.is_admin" />
    <SetupChecklist v-if="store.user?.is_admin" />
    <InstallHint />
    <NotificationsCard compact />
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="loading" class="empty">Caricamento…</div>
    <template v-else>
      <router-link v-if="lastDay && feature('bets')" :to="`/partite/${lastDay.id}`" class="card link last-day">
        <span class="ico" aria-hidden="true">📊</span>
        <span class="grow">
          <b>Com'è andata contro {{ lastDay.opponent.name }}?</b>
          <span class="small muted detail">{{ lastDay.sets_won === 3 ? 'Vinta' : 'Persa' }} {{ lastDay.sets_won }}-{{ lastDay.sets_lost }} · guarda la tua giornata, il re e il colpo più fortunato</span>
        </span>
        <span aria-hidden="true">›</span>
      </router-link>
      <h1>Partite</h1>
      <div v-if="!matches.length" class="card empty">
        Ancora nessuna partita pubblicata.<br />Appena l'admin carica la prossima giornata la trovi qui.
        <div><button class="btn-light btn-small" style="margin-top: 12px" @click="store.showIntro = true">Come funziona?</button></div>
      </div>

      <template v-if="open.length">
        <h2>{{ feature('bets') ? 'Si scommette' : 'Prossime partite' }}</h2>
        <MatchCard v-for="m in open" :key="m.id" :match="m" :to="`/partite/${m.id}`">
          <template v-if="feature('bets')">{{ m.options }} scommesse disponibili<template v-if="m.my_bets"> · ne hai giocate {{ m.my_bets }}</template></template>
        </MatchCard>
      </template>

      <template v-if="live.length">
        <h2>In corso</h2>
        <MatchCard v-for="m in live" :key="m.id" :match="m" :to="`/partite/${m.id}`">
          <template v-if="!feature('bets')">Si sta giocando</template>
          <template v-else-if="m.my_bets">Hai {{ m.my_bets }} giocate in ballo</template>
          <template v-else>Scommesse chiuse</template>
        </MatchCard>
      </template>

      <template v-if="past.length">
        <h2>Giocate</h2>
        <MatchCard v-for="m in past" :key="m.id" :match="m" :to="`/partite/${m.id}`" />
      </template>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, feature, store } from '../api'
import MatchCard from '../components/MatchCard.vue'
import SetupChecklist from '../components/SetupChecklist.vue'
import TodoCard from '../components/TodoCard.vue'
import PackBanner from '../components/PackBanner.vue'
import InstallHint from '../components/InstallHint.vue'
import NotificationsCard from '../components/NotificationsCard.vue'

const matches = ref([])
const loading = ref(true)
const error = ref('')

const byDate = (a, b) => new Date(a.starts_at) - new Date(b.starts_at)
const open = computed(() => matches.value.filter((m) => m.status === 'open').sort(byDate))
const live = computed(() => matches.value.filter((m) => m.status === 'locked').sort(byDate))
// ultima giornata chiusa negli ultimi 7 giorni: richiamo al riepilogo
const lastDay = computed(() =>
  matches.value
    .filter((m) => m.status === 'settled' && Date.now() - new Date(m.starts_at) < 7 * 86400e3)
    .sort((a, b) => new Date(b.starts_at) - new Date(a.starts_at))[0],
)
const past = computed(() => matches.value.filter((m) => ['settled', 'cancelled'].includes(m.status)))

onMounted(async () => {
  try {
    matches.value = (await api('/matches')).matches
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.last-day { display: flex; align-items: center; gap: 10px; border-color: var(--navy-2); }
.last-day .ico { font-size: 1.4rem; }
.last-day .detail { display: block; }
.team { font-weight: 600; margin-bottom: 10px; }
</style>
