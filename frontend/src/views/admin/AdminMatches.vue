<template>
  <div class="page">
    <AdminNav />
    <div v-if="error" class="error">{{ error }}</div>

    <form class="card" @submit.prevent="create">
      <strong>Nuova partita</strong>
      <p v-if="!opponents.length" class="small muted" style="margin-top: 8px">
        Prima aggiungi gli avversari dalla scheda <router-link to="/admin/avversari"><u>Avversari</u></router-link>.
      </p>
      <div class="field" style="margin-top: 10px">
        <label>Avversario</label>
        <select v-model="form.opponent_id" required>
          <option value="" disabled>Scegli…</option>
          <option v-for="o in opponents" :key="o.id" :value="o.id">{{ o.name }} (forza {{ o.strength }})</option>
        </select>
      </div>
      <div class="field">
        <label>Data e ora di inizio{{ feature('bets') ? ' (le scommesse si chiudono qui)' : '' }}</label>
        <input v-model="form.starts_at" type="datetime-local" required />
      </div>
      <div class="row wrap field">
        <label class="row" style="margin: 0"><input v-model="form.home" type="checkbox" style="width: auto" /> In casa</label>
        <label v-if="feature('bets')" class="row grow" style="margin: 0">Scommesse da generare
          <input v-model.number="form.count" type="number" min="4" max="40" style="width: 80px" />
        </label>
      </div>
      <button class="btn-block" :disabled="creating">{{ !feature('bets') ? 'Crea la partita' : creating ? 'Preparo le scommesse…' : 'Crea e genera scommesse' }}</button>
    </form>

    <div v-if="feature('scout')" class="card test">
      <strong>🧪 Partita di prova per lo scout</strong>
      <p class="small muted">
        Una partita finta già iniziata, contro «Avversario di prova», per provare lo scout senza toccare niente di vero:
        niente scommesse, i compagni non la vedono e non entra nelle statistiche. Quando hai finito eliminala dalla sua pagina.
      </p>
      <button class="btn-light btn-block" :disabled="creating" @click="createTest">Crea e apri lo scout</button>
    </div>

    <MatchCard v-for="m in matches" :key="m.id" :match="m" :to="`/admin/partite/${m.id}`">
      <template v-if="m.is_test">🧪 prova scout · da eliminare dopo</template>
      <template v-else-if="feature('bets')">{{ m.options }} scommesse</template>
    </MatchCard>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, feature } from '../../api'
import AdminNav from '../../components/AdminNav.vue'
import MatchCard from '../../components/MatchCard.vue'

const router = useRouter()
const matches = ref([])
const opponents = ref([])
const error = ref('')
const creating = ref(false)
const form = reactive({ opponent_id: '', starts_at: '', home: true, count: 30 })

async function load() {
  const [m, o] = await Promise.all([api('/admin/matches'), api('/admin/opponents')])
  matches.value = m.matches
  opponents.value = o.opponents
}

async function create() {
  error.value = ''
  creating.value = true
  try {
    const { match, source } = await api('/admin/matches', {
      method: 'POST',
      body: { ...form, starts_at: new Date(form.starts_at).toISOString() },
    })
    router.push({ path: `/admin/partite/${match.id}`, query: { fonte: source } })
  } catch (e) {
    error.value = e.message
  } finally {
    creating.value = false
  }
}

async function createTest() {
  error.value = ''
  creating.value = true
  try {
    const { match } = await api('/admin/matches/test', { method: 'POST' })
    router.push(`/scout/${match.id}`)
  } catch (e) {
    error.value = e.message
  } finally {
    creating.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.test p { margin: 6px 0 10px; }
</style>
