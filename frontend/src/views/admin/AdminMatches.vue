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
      </div>
      <!-- dove si gioca: lo vedono tutti nel calendario delle partite -->
      <div class="field">
        <label>Palestra</label>
        <input v-model="form.venue" maxlength="120" placeholder="es. Palazzetto dello sport" @input="touched.venue = true" />
      </div>
      <div class="field">
        <label>Indirizzo</label>
        <input v-model="form.address" maxlength="200" placeholder="es. Via Roma 1, Cavriago" @input="touched.address = true" />
      </div>
      <div v-if="feature('bets')" class="row wrap field">
        <label class="row" style="margin: 0"><input v-model="form.generate" type="checkbox" style="width: auto" /> Genera subito le scommesse</label>
        <label v-if="form.generate" class="row grow" style="margin: 0">Quante
          <input v-model.number="form.count" type="number" min="4" max="40" style="width: 80px" />
        </label>
      </div>
      <p v-if="feature('bets') && !form.generate" class="small muted">La partita compare subito nel calendario di tutti; le scommesse le generi e le pubblichi quando vuoi dalla sua pagina.</p>
      <button class="btn-block" :disabled="creating">{{ creating ? 'Preparo…' : form.generate && feature('bets') ? 'Crea e genera scommesse' : 'Aggiungi al calendario' }}</button>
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
      <template v-else-if="feature('bets')">{{ m.options ? `${m.options} scommesse` : 'senza scommesse ancora' }}</template>
    </MatchCard>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api, feature } from '../../api'
import AdminNav from '../../components/AdminNav.vue'
import MatchCard from '../../components/MatchCard.vue'

const router = useRouter()
const matches = ref([])
const opponents = ref([])
const error = ref('')
const creating = ref(false)
const form = reactive({ opponent_id: '', starts_at: '', home: true, count: 30, venue: '', address: '', generate: false })
const touched = reactive({ venue: false, address: false })
// palestra e indirizzo si precompilano dall'ultima partita simile (in casa o con lo stesso avversario)
watch([() => form.home, () => form.opponent_id], async () => {
  try {
    const h = await api(`/admin/venue-hints?home=${form.home ? 1 : 0}&opponent_id=${form.opponent_id || 0}`)
    if (!touched.venue) form.venue = h.venue || ''
    if (!touched.address) form.address = h.address || ''
  } catch {
    /* senza suggerimento si scrive a mano */
  }
})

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
