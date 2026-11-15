<template>
  <div class="page">
    <h1>{{ store.user?.name }}</h1>
    <p class="muted small">{{ store.user?.email }}</p>

    <div class="card row between">
      <div v-if="feature('bets')">
        <div class="small muted">Saldo</div>
        <div class="big"><Coin />{{ formatPoints(store.user?.balance ?? 0) }} {{ currencyName() }}</div>
      </div>
      <router-link v-if="store.user?.is_admin" to="/admin" class="btn btn-yellow">Pannello admin</router-link>
      <router-link v-else-if="store.user?.can_scout" to="/scout" class="btn btn-yellow">Scout</router-link>
    </div>

    <!-- le statistiche del giocatore collegato dall'admin (a chi non è collegato non compare niente) -->
    <MyStats v-if="store.user?.player_id" :key="store.user.player_id" :player-id="store.user.player_id" />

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

    <router-link to="/account" class="card link row ach-link">
      <span class="ico">🔒</span>
      <span class="grow"><b>Account, password e privacy</b><span class="small muted detail">Cambia password, scarica i tuoi dati, elimina l'account</span></span>
      <span aria-hidden="true">›</span>
    </router-link>

    <button class="btn-block btn-danger" @click="doLogout">Esci</button>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, feature, formatDate, formatPoints, logout, refreshMe, store, currencyName } from '../api'
import Coin from '../components/Coin.vue'
import MyStats from '../components/MyStats.vue'
import NotificationsCard from '../components/NotificationsCard.vue'
import TodoCard from '../components/TodoCard.vue'
import SetupChecklist from '../components/SetupChecklist.vue'

const KIND = { start: 'Punti iniziali', stake: 'Puntata', payout: 'Vincita', refund: 'Rimborso', bonus: 'Bonus', adjust: 'Rettifica', prize: 'Premio pronostico', correction: 'Correzione referto' }
const router = useRouter()
const transactions = ref([])
const myBadges = ref([])
api('/records').then((r) => (myBadges.value = r.badges[String(store.user?.id)] || [])).catch(() => {})

onMounted(async () => {
  refreshMe().catch(() => {})
  transactions.value = (await api('/transactions')).transactions
})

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
