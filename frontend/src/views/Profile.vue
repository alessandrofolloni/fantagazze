<template>
  <div class="page">
    <h1>{{ store.user?.name }}</h1>
    <p class="muted small">{{ store.user?.email }}</p>

    <div class="card row between">
      <div v-if="feature('bets')">
        <div class="small muted">Saldo</div>
        <div class="big">{{ formatPoints(store.user?.balance ?? 0) }} pt</div>
      </div>
      <router-link v-if="store.user?.is_admin" to="/admin" class="btn btn-yellow">Pannello admin</router-link>
      <router-link v-else-if="store.user?.can_scout" to="/scout" class="btn btn-yellow">Scout</router-link>
    </div>

    <!-- per l'admin e per chi fa lo scout: cosa c'è da fare e i primi passi della squadra -->
    <template v-if="store.user?.is_admin || store.user?.can_scout">
      <TodoCard />
      <SetupChecklist v-if="store.user?.is_admin" />
    </template>

    <NotificationsCard />

    <router-link v-if="store.rules?.feedback" to="/segnala" class="card link row ach-link">
      <span class="ico">✉️</span>
      <span class="grow"><b>Segnala un problema o un'idea</b><span class="small muted detail">Arriva per email a chi gestisce l'app</span></span>
      <span aria-hidden="true">›</span>
    </router-link>

    <template v-if="feature('bets')">
    <router-link to="/obiettivi" class="card link row ach-link">
      <span class="ico">🏅</span>
      <span class="grow"><b>Obiettivi</b><span class="small muted detail">{{ myBadges.length }} sbloccati su 20 · {{ myBadges.map((b) => b.icon).join(' ') }}</span></span>
      <span aria-hidden="true">›</span>
    </router-link>

    <h2>Come funziona</h2>
    <div class="card small stack" v-if="store.rules">
      <p>Tutti partono con <b>{{ formatPoints(store.rules.starting_points) }} punti</b> gratuiti. Non si usano soldi veri.</p>
      <p>Prima di ogni partita trovi una serie di scommesse sui giocatori e sul risultato, ognuna con la sua quota.
        Più è difficile, più la quota è alta.</p>
      <p>Punti quanto vuoi (minimo {{ store.rules.min_stake }}). Se indovini ricevi puntata × quota, se sbagli perdi la puntata.
        Una scommessa per opzione; le puntate si chiudono all'inizio della partita.</p>
      <p>Dopo ogni partita chi ha partecipato (una giocata, una multipla o anche solo il pronostico, che è gratis) riceve <b>{{ store.rules.match_bonus }} punti</b> di bonus. Chi non gioca non lo prende: si vince giocando, non stando fermi.</p>
      <p>Se un giocatore non entra in campo, le scommesse "al massimo N" su di lui vengono rimborsate.</p>
    </div>

    <h2>Movimenti</h2>
    <div class="card list">
      <div v-if="!transactions.length" class="empty">Nessun movimento</div>
      <div v-for="t in transactions" :key="t.id" class="tx">
        <div class="grow">
          <div class="small">{{ t.note || KIND[t.kind] }}</div>
          <div class="small muted">{{ formatDate(t.created_at) }}</div>
        </div>
        <div class="amt" :class="t.amount >= 0 ? 'pos' : 'neg'">{{ t.amount >= 0 ? '+' : '' }}{{ formatPoints(t.amount) }}</div>
      </div>
    </div>
    </template>

    <h2>Cambia password</h2>
    <form class="card" @submit.prevent="changePassword">
      <div v-if="pwMsg" :class="pwOk ? 'success' : 'error'">{{ pwMsg }}</div>
      <div class="field"><label for="cur">Password attuale</label><input id="cur" v-model="pw.current" type="password" autocomplete="current-password" required /></div>
      <div class="field"><label for="new">Nuova password</label><input id="new" v-model="pw.new" type="password" autocomplete="new-password" minlength="8" required /></div>
      <button class="btn-light">Aggiorna password</button>
    </form>

    <button class="btn-block btn-danger" @click="doLogout">Esci</button>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, feature, formatDate, formatPoints, logout, refreshMe, store } from '../api'
import NotificationsCard from '../components/NotificationsCard.vue'
import TodoCard from '../components/TodoCard.vue'
import SetupChecklist from '../components/SetupChecklist.vue'

const KIND = { start: 'Punti iniziali', stake: 'Puntata', payout: 'Vincita', refund: 'Rimborso', bonus: 'Bonus', adjust: 'Rettifica', prize: 'Premio pronostico', correction: 'Correzione referto' }
const router = useRouter()
const transactions = ref([])
const myBadges = ref([])
api('/records').then((r) => (myBadges.value = r.badges[String(store.user?.id)] || [])).catch(() => {})
const pw = reactive({ current: '', new: '' })
const pwMsg = ref('')
const pwOk = ref(false)

onMounted(async () => {
  refreshMe().catch(() => {})
  transactions.value = (await api('/transactions')).transactions
})

async function changePassword() {
  try {
    await api('/auth/password', { method: 'POST', body: pw })
    pwOk.value = true
    pwMsg.value = 'Password aggiornata'
    pw.current = pw.new = ''
  } catch (e) {
    pwOk.value = false
    pwMsg.value = e.message
  }
}

function doLogout() {
  logout()
  router.replace('/login')
}
</script>

<style scoped>
.list { padding: 4px 14px; max-height: 360px; overflow-y: auto; }
.tx { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid var(--line); }
.tx:last-child { border-bottom: 0; }
.amt { font-weight: 700; font-variant-numeric: tabular-nums; }
.pos { color: var(--green); }
.neg { color: var(--red); }
.ach-link { gap: 10px; }
.ach-link .ico { font-size: 1.5rem; }
.ach-link .detail { display: block; }
</style>
