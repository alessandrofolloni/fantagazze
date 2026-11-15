<template>
  <div class="page">
    <router-link to="/admin/partite" class="muted small">← Partite</router-link>
    <div v-if="!match" class="empty">Caricamento…</div>
    <template v-else>
      <div class="head">
        <h1>{{ match.home ? 'vs' : '@' }} {{ match.opponent.name }}</h1>
        <div class="row wrap small muted">
          <span>{{ formatDate(match.starts_at) }}</span>
          <span class="badge" :class="status">{{ STATUS_LABEL[status] }}</span>
          <span>forza avversario {{ match.opponent.strength }}</span>
        </div>
      </div>
      <div v-if="match.is_test" class="warn small">
        🧪 <b>Partita di prova</b> per lo scout: i compagni non la vedono, non si chiude e non entra nelle statistiche.
        <router-link :to="`/scout/${match.id}`"><u>Apri lo scout</u></router-link>; quando hai finito usa <b>Elimina partita</b> qui sotto.
      </div>
      <div v-if="match.report_url" class="card row pdf-card">
        <div class="grow"><b>📊 Statistiche della partita</b>
          <div class="small muted">{{ final ? 'Riepilogo completo' : 'Parziale, partita in corso' }}</div>
        </div>
        <a :href="match.report_url" target="_blank" rel="noopener" class="btn btn-yellow btn-small">📄 PDF</a>
        <router-link :to="`/partite/${match.id}#riepilogo`" class="btn btn-light btn-small">Riepilogo</router-link>
      </div>
      <div v-if="error" class="error">{{ error }}</div>
      <div v-if="notice" class="success">{{ notice }}</div>
      <div v-if="warning" class="warn small">{{ warning }}</div>

      <ShareCard v-if="feature('bets') && ['open', 'settled'].includes(status)" :key="`${match.id}-${status}`" :match="match" />

      <!-- Passi della giornata -->
      <div class="card steps small">
        <span :class="{ done: status !== 'draft' }">1. {{ feature('bets') ? 'Controlla le scommesse' : 'Controlla data e ora' }}</span>
        <span :class="{ done: ['open', 'locked', 'settled'].includes(status) }">2. Pubblica</span>
        <span :class="{ done: final }">3. {{ feature('scout') ? 'Scout o referto' : 'Referto' }}</span>
        <span :class="{ done: status === 'settled' }">4. {{ feature('bets') ? 'Chiudi e paga' : 'Chiudi' }}</span>
      </div>

      <!-- BOZZA -->
      <template v-if="status === 'draft'">
        <div class="row wrap actions">
          <button class="btn-yellow" @click="act('publish', 'Partita pubblicata: ora la vedono tutti')">Pubblica</button>
          <button v-if="feature('bets')" class="btn-light" :disabled="generating" @click="regenerate">{{ generating ? 'Preparo…' : match.options.length ? '🔄 Nuove scommesse' : '🎲 Genera le scommesse' }}</button>
          <input v-if="feature('bets')" v-model.number="count" type="number" min="4" max="40" style="width: 70px" title="Quante scommesse" />
          <button class="btn-light btn-danger-text" @click="remove">Elimina</button>
        </div>
        <p v-if="feature('bets')" class="small muted">Tra parentesi la probabilità stimata. Puoi correggere quote e testi, eliminare o aggiungere scommesse a mano.</p>
      </template>

      <!-- palestra e indirizzo: li vedono tutti nel calendario; si possono correggere sempre -->
      <form class="card" @submit.prevent="saveVenue">
        <b>📍 Dove si gioca</b>
        <div class="field" style="margin-top: 8px"><label>Palestra</label>
          <input v-model="venue" maxlength="120" placeholder="es. Palazzetto dello sport" /></div>
        <div class="field"><label>Indirizzo</label>
          <input v-model="address" maxlength="200" placeholder="es. Via Roma 1, Cavriago" /></div>
        <button class="btn-light" :disabled="venue === (match.venue || '') && address === (match.address || '')">Salva</button>
      </form>

      <!-- Orario: si può spostare finché le scommesse sono aperte (partita rinviata) -->
      <form v-if="['draft', 'open'].includes(match.status)" class="card row wrap" @submit.prevent="saveTime">
        <label class="grow" style="margin: 0">Inizio (le scommesse si chiudono qui)
          <input v-model="startsAt" type="datetime-local" required />
        </label>
        <button class="btn-light" :disabled="startsAt === toLocalInput(match.starts_at)">Sposta orario</button>
      </form>

      <div v-if="match.status === 'locked' && !final" class="card live small">
        <b>Partita in corso.</b> Lo scout aggiorna punteggio e tabellino da solo: gli esiti delle scommesse compaiono
        quando una squadra arriva a 3 set.
        <span v-if="match.set_scores?.length"> Ora: {{ match.set_scores.map((x) => x.join('-')).join(', ') }}.</span>
        <router-link v-if="feature('scout')" :to="`/scout/${match.id}`" class="btn btn-small" style="margin-top: 8px">Apri lo scout</router-link>
      </div>

      <!-- APERTA / IN CORSO -->
      <div v-if="['open', 'locked'].includes(match.status)" class="row wrap actions">
        <button v-if="match.status === 'open' && feature('bets')" class="btn-light" :disabled="generating" @click="regenerate">{{ generating ? 'Preparo…' : '🔄 Nuove scommesse' }}</button>
        <button v-if="match.status === 'open' && feature('bets')" class="btn-light" @click="act('lock', 'Scommesse chiuse')">Chiudi scommesse ora</button>
        <button class="btn-light btn-danger-text" @click="cancelMatch">Annulla partita (rimborsa tutti)</button>
        <button class="btn-light btn-danger-text" @click="remove">🗑 Elimina partita</button>
      </div>

      <h2 v-if="feature('bets') || match.options.length">Scommesse ({{ match.options.length }})</h2>
      <div v-for="o in match.options" :key="o.id" class="card opt">
        <template v-if="status === 'draft'">
          <input v-model="o.label" class="lbl" @change="saveOption(o)" />
          <div v-if="o.note" class="small muted why">🤖 {{ o.note }}</div>
          <div class="row" style="margin-top: 8px">
            <span class="small muted grow">{{ o.probability != null ? `prob. ${Math.round(o.probability * 100)}%` : 'scritta a mano' }}{{ o.template === 'custom' && o.probability != null ? ' · esito a mano' : '' }}</span>
            <label class="small row" style="margin: 0">Quota
              <input v-model.number="o.odds" type="number" step="0.01" min="1.01" max="50" style="width: 84px" @change="saveOption(o)" />
            </label>
            <button class="btn-light btn-small" title="Elimina" @click="deleteOption(o)">✕</button>
          </div>
        </template>
        <template v-else>
          <div class="row between">
            <div class="grow">
              <div class="lbl-ro">{{ o.label }}</div>
              <div v-if="o.proposed_by" class="small muted">💡 proposta da {{ o.proposed_by }}{{ o.template === 'custom' ? ' · esito da decidere a mano' : '' }}</div>
              <div class="small muted">quota {{ formatOdds(o.odds) }} · {{ o.bets_count }} {{ o.bets_count === 1 ? 'giocata' : 'giocate' }} · {{ formatPoints(o.staked) }} pt puntati</div>
              <div v-if="o.note" class="small muted why">🤖 {{ o.note }}</div>
              <form v-if="editing === o.id" class="row odds-edit" @submit.prevent="changeOdds(o)">
                <label class="small row" style="margin: 0">Nuova quota
                  <input v-model.number="newOdds" type="number" step="0.01" min="1.01" max="50" style="width: 84px" required />
                </label>
                <button class="btn btn-small" :class="{ 'btn-danger': armed === `odds${o.id}` }">{{ armed === `odds${o.id}` ? 'Conferma' : 'Salva' }}</button>
                <button type="button" class="btn-light btn-small" @click="editing = null; armed = ''">Annulla</button>
              </form>
              <div v-if="editing === o.id && armed === `odds${o.id}`" class="small confirm-hint">
                {{ o.bets_count === 1 ? 'C\'è 1 giocata' : `Ci sono ${o.bets_count} giocate` }}: tocca Conferma per cambiare la quota e rimborsarle, anche dentro le multiple.
              </div>
            </div>
            <button v-if="canEditOdds && editing !== o.id" class="btn-light btn-small" title="Correggi la quota"
              @click="editing = o.id; newOdds = o.odds">Quota</button>
            <button v-if="o.proposed_by && match.status === 'open'" class="btn-light btn-small"
              :class="{ 'btn-danger': armed === `opt${o.id}` }" title="Togli la proposta" @click="removeProposal(o)">
              {{ armed === `opt${o.id}` ? 'Togli?' : '✕' }}
            </button>
            <span v-if="(status === 'settled' && !correcting) || status === 'cancelled'" class="badge" :class="o.outcome">{{ OUTCOME_LABEL[o.outcome] }}</span>
            <select v-else-if="final" v-model="overrides[o.id]" class="outcome" :class="overrides[o.id]">
              <option value="pending" disabled>Da decidere</option>
              <option value="won">{{ o.template === 'custom' ? 'Vera · vinta' : 'Vinta' }}</option>
              <option value="lost">{{ o.template === 'custom' ? 'Falsa · persa' : 'Persa' }}</option>
              <option value="void">{{ o.template === 'custom' ? 'Annulla · rimborso' : 'Nulla' }}</option>
            </select>
          </div>
          <div v-if="final && auto[o.id] && overrides[o.id] !== auto[o.id] && (status !== 'settled' || correcting)" class="small muted">
            calcolato: {{ OUTCOME_LABEL[auto[o.id]] }}
          </div>
        </template>
      </div>

      <form v-if="['draft', 'open'].includes(status) && feature('bets')" class="card row wrap" @submit.prevent="addCustom">
        <b class="grow" style="flex-basis: 100%">✍️ Scommessa a mano</b>
        <input v-model="custom.label" placeholder="Evento che segni tu, es. 'Il coach chiama 2 time-out nel 1° set'" class="grow" required />
        <input v-model.number="custom.odds" type="number" step="0.01" min="1.01" placeholder="Quota" style="width: 90px" required />
        <button>Aggiungi</button>
        <p class="small muted" style="flex-basis: 100%; margin: 0">Scegli tu la quota. A fine partita decidi se è <b>vera</b> (vinta), <b>falsa</b> (persa) o da annullare (rimborso).{{ status === 'open' ? ' Si può aggiungere anche ora, finché la partita non inizia: chi gioca vede subito la nuova scommessa.' : '' }}</p>
      </form>

      <!-- REFERTO -->
      <!-- giornata chiusa: il referto si può ancora correggere (per esempio dati mancanti) -->
      <div v-if="status === 'settled' && !match.is_test" class="card">
        <template v-if="!correcting">
          <b>✏️ Correggere il referto?</b>
          <p class="small muted">Se mancavano dei dati puoi modificarlo anche adesso. Attenzione: se cambiano gli esiti delle scommesse, i punti di chi le aveva giocate vengono corretti.</p>
          <button class="btn-light btn-block" @click="correcting = true">Correggi il referto</button>
        </template>
        <p v-else class="small"><b>Correzione in corso.</b> Modifica il referto qui sotto e salvalo, controlla gli esiti, poi premi «Ricalcola esiti e punti».</p>
      </div>

      <template v-if="['open', 'locked'].includes(match.status) || correcting">
        <h2>Referto</h2>
        <form class="card" @submit.prevent="saveResult">
          <div class="row wrap field">
            <label class="row" style="margin: 0">Set vinti
              <select v-model.number="result.sets_won" style="width: 70px"><option v-for="n in 4" :key="n" :value="n - 1">{{ n - 1 }}</option></select>
            </label>
            <label class="row" style="margin: 0">Set persi
              <select v-model.number="result.sets_lost" style="width: 70px"><option v-for="n in 4" :key="n" :value="n - 1">{{ n - 1 }}</option></select>
            </label>
          </div>
          <div class="field">
            <label>Punti di ogni set (servono per le scommesse su punti fatti e subiti)</label>
            <div class="row wrap set-pts">
              <span v-for="(set, i) in result.set_scores.slice(0, result.sets_won + result.sets_lost)" :key="i" class="row">
                <span class="small muted">{{ i + 1 }}°</span>
                <input v-model.number="set[0]" type="number" min="0" inputmode="numeric" :placeholder="'noi'" />
                <span>-</span>
                <input v-model.number="set[1]" type="number" min="0" inputmode="numeric" :placeholder="'loro'" />
              </span>
            </div>
            <p v-if="hasScout" class="small muted">Arrivano dallo scout: se li modifichi qui, vale il referto.</p>
          </div>
          <div class="row wrap field">
            <label class="row" style="margin: 0">Nostri cambi
              <input v-model.number="result.subs" type="number" min="0" inputmode="numeric" style="width: 70px" />
            </label>
            <label class="row" style="margin: 0">Timeout del nostro allenatore
              <input v-model.number="result.timeouts" type="number" min="0" inputmode="numeric" style="width: 70px" />
            </label>
          </div>
          <p class="small muted">
            Spunta in <b>Giocato</b> chi è entrato in campo, scrivi in quanti <b>set</b> ha giocato (servono per le medie a set) e le azioni di ognuno. <b>Tot</b> e <b>Punti</b> si calcolano da soli:
            Punti = attacchi punto + ace + muri. Se c'è lo scout arriva già tutto compilato.
          </p>
          <!-- chi ha giocato lo decidi tu: se sbagli, le scommesse «al massimo» su chi non è entrato risultano vinte -->
          <div class="row wrap" style="margin-bottom: 8px">
            <button type="button" class="btn-light btn-small" @click="markStarters">✓ Segna i titolari come «giocato»</button>
            <span class="small muted">Poi togli la spunta a chi non è entrato.</span>
          </div>
          <p v-if="suspicious.length" class="warn-box small">
            ⚠️ <b>{{ suspicious.map((r) => r.name).join(', ') }}</b>: segnato come «giocato» ma senza set né azioni. Se non è entrato in campo togli la spunta:
            le scommesse su di lui tornano indietro, altrimenti quelle «al massimo» risultano vinte.
          </p>
          <div class="table-wrap">
            <table class="stats">
              <thead>
                <tr class="groups">
                  <th /><th /><th /><th />
                  <th v-for="g in STAT_GROUPS" :key="g.label" :colspan="g.cols.length" class="grp">{{ g.label }}</th>
                  <th colspan="2" class="grp">Cartellini</th>
                </tr>
                <tr>
                  <th>Giocatore</th><th title="È entrato in campo">Giocato</th><th title="Set in cui è entrato in campo">Set</th><th class="calc">Punti</th>
                  <template v-for="g in STAT_GROUPS" :key="g.label">
                    <th v-for="(c, i) in g.cols" :key="c.key" :title="c.label" :class="{ calc: c.sum, first: i === 0 }">{{ c.short }}</th>
                  </template>
                  <th class="first">Giallo</th><th>Rosso</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in result.stats" :key="row.player_id" :class="{ off: !row.played, suspect: suspicious.includes(row) }">
                  <td class="pname">{{ row.name }}</td>
                  <td><input v-model="row.played" type="checkbox" /></td>
                  <td><input v-model.number="row.sets_played" type="number" min="0" max="5" inputmode="numeric" :disabled="!row.played" class="sets" /></td>
                  <td class="calc">{{ row.played ? pointsOf(row) : '' }}</td>
                  <template v-for="g in STAT_GROUPS" :key="g.label">
                    <td v-for="(c, i) in g.cols" :key="c.key" :class="{ calc: c.sum, first: i === 0 }">
                      <template v-if="c.sum">{{ row.played ? cellValue(row, c) : '' }}</template>
                      <input v-else v-model.number="row[c.key]" type="number" min="0" inputmode="numeric" :disabled="!row.played" />
                    </td>
                  </template>
                  <td class="first"><input v-model="row.yellow_card" type="checkbox" :disabled="!row.played" /></td>
                  <td><input v-model="row.red_card" type="checkbox" :disabled="!row.played" /></td>
                </tr>
              </tbody>
            </table>
          </div>
          <button class="btn-block" style="margin-top: 12px">Salva referto e calcola esiti</button>
        </form>

        <div v-if="final && correcting" class="card">
          <p class="small">
            Controlla gli esiti delle scommesse qui sopra (puoi cambiarli), poi ricalcola: chi aveva giocato una scommessa
            che cambia esito riceve o restituisce la differenza, con un movimento «Correzione referto». Il bonus di giornata non cambia.
          </p>
          <button class="btn-block btn-yellow" :class="{ 'btn-danger': armed === 'resettle' }" :disabled="undecided > 0" @click="resettle">
            {{ undecided ? `Decidi ancora ${undecided} esiti` : armed === 'resettle' ? 'Sicuro? Tocca di nuovo' : 'Ricalcola esiti e punti' }}
          </button>
          <button class="btn-light btn-block" style="margin-top: 8px" @click="correcting = false; load()">Annulla la correzione</button>
        </div>
        <div v-else-if="final" class="card">
          <p class="small">
            Controlla gli esiti qui sopra (puoi correggerli), poi chiudi la giornata: le vincite vengono accreditate e
            chi ha partecipato (giocata, multipla o pronostico) riceve il bonus di {{ store.rules?.match_bonus ?? 100 }} punti.
          </p>
          <button class="btn-block btn-yellow" :disabled="undecided > 0" @click="settle">
            {{ undecided ? `Decidi ancora ${undecided} esiti` : 'Chiudi giornata e paga' }}
          </button>
        </div>
      </template>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, feature, formatDate, formatOdds, formatPoints, OUTCOME_LABEL, refreshMe, STATUS_LABEL, store } from '../../api'
import ShareCard from '../../components/ShareCard.vue'
import { attackOf, cellValue, EXTRA_STAT_GROUPS, pointsOf, STAT_GROUPS as BASE_GROUPS } from '../../statColumns'

const props = defineProps({ id: String })
const router = useRouter()
const match = ref(null)
const auto = ref({})
const overrides = reactive({})
const players = ref([])
const error = ref('')
const notice = ref('')
const count = ref(30)
const custom = reactive({ label: '', odds: null })
const result = reactive({ sets_won: 3, sets_lost: 0, stats: [], set_scores: Array.from({ length: 5 }, () => ['', '']) })
const hasScout = ref(false)
// segnati «giocato» ma con 0 set e nessuna azione: quasi sempre una spunta rimasta per errore
const suspicious = computed(() => (result.stats || []).filter((r) => r.played && !(Number(r.sets_played) > 0) &&
  [...INPUT_KEYS, ...EXTRA_KEYS].every((k) => !Number(r[k])) && !r.yellow_card && !r.red_card))
function markStarters() {
  const usage = Object.fromEntries(players.value.map((p) => [p.id, p.usage]))
  for (const r of result.stats) if (usage[r.player_id] === 'titolare') r.played = true
}

const status = computed(() => match.value?.admin_status)
// colonne del referto: quelle base più ricezione e difesa se accese in Funzioni
const STAT_GROUPS = computed(() => [...BASE_GROUPS, ...EXTRA_STAT_GROUPS.filter((g) => feature(g.feature))])
const EXTRA_KEYS = EXTRA_STAT_GROUPS.flatMap((g) => g.cols.filter((c) => !c.sum).map((c) => c.key))
// campi da scrivere nel referto: le azioni di ogni fondamentale (i "Tot" e i punti si calcolano)
const INPUT_KEYS = BASE_GROUPS.flatMap((g) => g.cols.filter((c) => !c.sum).map((c) => c.key))
// risultato finale (una squadra a 3 set): solo allora si vedono gli esiti e si chiude la giornata
const final = computed(() => match.value?.sets_won === 3 || match.value?.sets_lost === 3)
const startsAt = ref('')
const venue = ref('')
const address = ref('')
const pad = (n) => String(n).padStart(2, '0')
function toLocalInput(iso) {
  const d = new Date(iso)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}
const undecided = computed(() => match.value.options.filter((o) => (overrides[o.id] ?? 'pending') === 'pending').length)

function apply(data) {
  match.value = data.match
  startsAt.value = toLocalInput(data.match.starts_at)
  venue.value = data.match.venue || ''
  address.value = data.match.address || ''
  if (data.preview) {
    auto.value = data.preview
    for (const [id, outcome] of Object.entries(data.preview)) {
      // giornata chiusa: dove il calcolo non decide (scommesse a mano) resta l'esito di prima
      const before = data.match.options?.find((o) => String(o.id) === id)?.outcome
      overrides[id] = outcome === 'pending' && before && before !== 'pending' ? before : outcome
    }
  }
  if (data.match.sets_won != null) {
    result.sets_won = data.match.sets_won
    result.sets_lost = data.match.sets_lost
  }
  result.subs = data.match.subs ?? ''
  result.timeouts = data.match.timeouts ?? ''
  const scores = data.match.set_scores || []
  hasScout.value = scores.length > 0
  result.set_scores = Array.from({ length: 5 }, (_, i) => (scores[i] ? [...scores[i]] : ['', '']))
  const saved = Object.fromEntries((data.match.stats || []).map((s) => [s.player_id, s]))
  // in rosa + chi ha già un referto (anche se poi tolto dalla rosa)
  const roster = players.value.filter((p) => p.role !== 'A' && (p.active || saved[p.id]))
  result.stats = roster.map((p) => ({
    player_id: p.id,
    name: p.name,
    played: saved[p.id]?.played ?? false, // nessuno parte già spuntato: chi non è entrato resta «non giocato» e le sue scommesse tornano indietro
    sets_played: saved[p.id]?.sets_played ?? '',
    ...Object.fromEntries(INPUT_KEYS.map((k) => [k, saved[p.id] ? (k === 'attack' ? attackOf(saved[p.id]) : saved[p.id][k] ?? 0) : 0])),
    ...Object.fromEntries(EXTRA_KEYS.map((k) => [k, saved[p.id]?.extra?.[k] ?? 0])),
    yellow_card: saved[p.id]?.yellow_card ?? false,
    red_card: saved[p.id]?.red_card ?? false,
  }))
}

async function load() {
  players.value = (await api('/admin/players')).players
  apply(await api(`/admin/matches/${props.id}`))
}

async function run(fn, message) {
  error.value = notice.value = warning.value = ''
  try {
    await fn()
    if (message) notice.value = message
  } catch (e) {
    error.value = e.message
  } finally {
    generating.value = false
  }
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

const act = (action, message) => run(async () => apply(await api(`/admin/matches/${props.id}/${action}`, { method: 'POST' })), message)
function regenerate() {
  // dopo la pubblicazione chi ha già giocato viene rimborsato: chiedo conferma con un secondo tocco
  const placed = match.value.options.reduce((n, o) => n + (o.bets_count || 0), 0)
  if (placed && !confirmTwice('regen', `${placed === 1 ? 'C\'è 1 giocata' : `Ci sono ${placed} giocate`}: tocca di nuovo per cambiare le scommesse e rimborsarle`)) return
  run(async () => {
    generating.value = true
    const data = await api(`/admin/matches/${props.id}/generate`, { method: 'POST', body: { count: count.value } })
    apply(data)
    const refund = data.refunded ? ` · ${data.refunded} ${data.refunded === 1 ? 'giocata rimborsata' : 'giocate rimborsate'}` : ''
    if (data.source === 'riserva') warning.value = SOURCE.riserva + refund
    else notice.value = (SOURCE[data.source] || 'Nuove scommesse generate') + refund
  })
}

async function saveOption(o) {
  error.value = ''
  try {
    await api(`/admin/options/${o.id}`, { method: 'PUT', body: { label: o.label, odds: o.odds } })
  } catch (e) {
    error.value = e.message
  }
}

async function deleteOption(o) {
  await run(async () => {
    await api(`/admin/options/${o.id}`, { method: 'DELETE' })
    match.value.options = match.value.options.filter((x) => x.id !== o.id)
  })
}

const addCustom = () =>
  run(async () => {
    apply(await api(`/admin/matches/${props.id}/options`, { method: 'POST', body: { ...custom } }))
    custom.label = ''
    custom.odds = null
  })

const saveResult = () =>
  run(async () => {
    const sets = result.set_scores.slice(0, result.sets_won + result.sets_lost)
    const complete = sets.every(([a, b]) => a !== '' && b !== '')
    // ricezione e difesa (se accese) vanno nel campo "extra" della riga
    const extraOn = EXTRA_STAT_GROUPS.filter((g) => feature(g.feature)).flatMap((g) => g.cols.filter((c) => !c.sum).map((c) => c.key))
    const stats = result.stats.map((r) => (extraOn.length ? { ...r, extra: Object.fromEntries(extraOn.map((k) => [k, r[k] || 0])) } : r))
    const body = { sets_won: result.sets_won, sets_lost: result.sets_lost, stats,
      set_scores: complete ? sets : null, subs: result.subs, timeouts: result.timeouts }
    apply(await api(`/admin/matches/${props.id}/result`, { method: 'PUT', body: { ...body, correct_settled: correcting.value } }))
  }, correcting.value ? 'Referto corretto: controlla gli esiti e ricalcola' : 'Referto salvato: controlla gli esiti e chiudi la giornata')

const correcting = ref(false)
function resettle() {
  if (!confirmTwice('resettle', 'Tocca di nuovo per ricalcolare esiti e punti della giornata')) return
  run(async () => {
    const data = await api(`/admin/matches/${props.id}/resettle`, { method: 'POST', body: { overrides: { ...overrides } } })
    apply(data)
    correcting.value = false
    await refreshMe()
    const c = data.changes
    notice.value = c.options
      ? `Ricalcolato: ${c.options} ${c.options === 1 ? 'scommessa ha' : 'scommesse hanno'} cambiato esito, ${c.moved} ${c.moved === 1 ? 'correzione' : 'correzioni'} di punti`
      : 'Ricalcolato: nessun esito è cambiato'
  })
}

function removeProposal(o) {
  const text = o.bets_count ? `Tocca di nuovo per togliere la proposta e rimborsare ${o.bets_count} ${o.bets_count === 1 ? 'giocata' : 'giocate'}` : 'Tocca di nuovo per togliere la proposta'
  if (!confirmTwice(`opt${o.id}`, text)) return
  run(async () => {
    await api(`/admin/options/${o.id}`, { method: 'DELETE' })
    await load()
  }, 'Proposta tolta')
}

const saveVenue = () =>
  run(async () => {
    apply({ match: (await api(`/admin/matches/${props.id}`, { method: 'PUT', body: { venue: venue.value, address: address.value } })).match })
  }, 'Palestra e indirizzo salvati')
const saveTime = () =>
  run(async () => {
    apply({ match: (await api(`/admin/matches/${props.id}`, { method: 'PUT', body: { starts_at: new Date(startsAt.value).toISOString() } })).match })
  }, 'Orario aggiornato')

const settle = () =>
  run(async () => {
    apply(await api(`/admin/matches/${props.id}/settle`, { method: 'POST', body: { overrides: { ...overrides } } }))
    await refreshMe()
  }, 'Giornata chiusa: punti accreditati')

// Doppio tocco al posto di confirm(): il primo arma, il secondo esegue.
const armed = ref('')
// quota sballata a giornata già pubblicata: si corregge, chi l'aveva giocata viene rimborsato
const canEditOdds = computed(() => ['open', 'locked'].includes(status.value))
const editing = ref(null)
const newOdds = ref(null)
function changeOdds(o) {
  const placed = o.bets_count
  if (placed && !confirmTwice(`odds${o.id}`, `${placed === 1 ? 'C\'è 1 giocata' : `Ci sono ${placed} giocate`} su questa scommessa: tocca Conferma per cambiare la quota e rimborsarle (anche le multiple che la contengono)`)) return
  run(async () => {
    const data = await api(`/admin/options/${o.id}`, { method: 'PUT', body: { odds: newOdds.value } })
    apply(data)
    editing.value = null
    if (data.refunded) refreshMe()  // anche l'admin potrebbe aver giocato quella scommessa
    notice.value = `Quota cambiata a ${formatOdds(data.option.odds)}` +
      (data.refunded ? ` · ${data.refunded} ${data.refunded === 1 ? 'giocata rimborsata' : 'giocate rimborsate'}` : '')
  })
}
function confirmTwice(key, text) {
  if (armed.value === key) {
    armed.value = ''
    return true
  }
  armed.value = key
  error.value = text
  setTimeout(() => (armed.value === key ? (armed.value = '') : null), 4000)
  return false
}

// elimina anche pubblicata o in corso (se l'hai inserita male): rimborsa le giocate e cancella scout e proposte
const remove = () => {
  const placed = match.value.options.reduce((n, o) => n + (o.bets_count || 0), 0)
  const what = status.value === 'draft' ? 'la bozza' : `la partita${placed ? `, rimborsare ${placed} ${placed === 1 ? 'giocata' : 'giocate'}` : ''} e cancellare scout e statistiche`
  if (!confirmTwice('delete', `Tocca di nuovo per eliminare ${what}. Non si torna indietro.`)) return
  run(async () => {
    await api(`/admin/matches/${props.id}`, { method: 'DELETE' })
    router.replace('/admin/partite')
  })
}

const cancelMatch = () => {
  if (!confirmTwice('cancel', 'Tocca di nuovo per annullare la partita e rimborsare tutte le puntate')) return
  act('cancel', 'Partita annullata, puntate rimborsate')
}

// da dove arrivano le scommesse appena generate
const SOURCE = {
  ai: "Scommesse e quote preparate dall'AI sui dati e sugli esiti delle giornate prima",
  calcolo: 'Scommesse nuove: quote calcolate sulle statistiche e corrette sugli esiti delle giornate prima',
  riserva: "L'AI non ha risposto: scommesse generate con il calcolo statistico. Puoi riprovare con «Nuove scommesse».",
}
const generating = ref(false)
const warning = ref('')
onMounted(async () => {
  try {
    await load()
    const fonte = router.currentRoute.value.query.fonte
    if (fonte === 'riserva') warning.value = SOURCE.riserva
    else if (SOURCE[fonte]) notice.value = SOURCE[fonte]
  } catch (e) {
    error.value = e.message
  }
})
</script>

<style scoped>
.head { margin: 10px 0 12px; }
.head h1 { margin-bottom: 6px; }
.live { border-color: var(--yellow); }
.live .btn { display: inline-flex; }
.why { margin-top: 4px; }
.warn { background: var(--amber-bg); padding: 10px 12px; border-radius: 10px; margin-bottom: 12px; }
.steps { display: flex; flex-wrap: wrap; gap: 6px 14px; color: var(--muted); }
.steps .done { color: var(--green); font-weight: 600; }
.steps .done::before { content: '✓ '; }
.actions { margin-bottom: 10px; }
.btn-danger-text { color: var(--red); }
.opt { padding: 10px 12px; }
.odds-edit { gap: 8px; margin-top: 8px; flex-wrap: wrap; }
.confirm-hint { color: var(--red); margin-top: 6px; }
.lbl { font-weight: 600; }
.lbl-ro { font-weight: 600; }
.outcome { width: auto; padding: 6px 8px; font-weight: 600; }
.outcome.won { color: var(--green); }
.outcome.lost { color: var(--red); }
.stats input[type='number'] { width: 56px; padding: 6px; text-align: center; }
.stats input.sets { width: 46px; }
.stats input[type='checkbox'] { width: 20px; height: 20px; }
.stats td { padding: 4px; }
.stats .calc { font-weight: 800; text-align: center; background: color-mix(in srgb, var(--line) 45%, transparent); min-width: 44px; }
.stats .first { border-left: 2px solid var(--line); }
.stats tr.groups th { text-align: left; padding-left: 8px; color: var(--navy-2); font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; }
.stats tr.groups th.grp { border-left: 2px solid var(--line); }
.set-pts { gap: 12px; }
.set-pts input { width: 56px; padding: 8px; text-align: center; }
.pname { font-weight: 600; white-space: nowrap; }
tr.off { opacity: 0.5; }
tr.suspect td { background: color-mix(in srgb, #e0a800 24%, transparent); }
.warn-box { background: var(--amber-bg); border-radius: 10px; padding: 8px 10px; margin: 0 0 8px; }
.pdf-card { gap: 8px; align-items: center; border-color: var(--yellow); }
</style>
