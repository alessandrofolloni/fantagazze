<template>
  <div class="page">
    <AdminNav />
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="notice" class="success">{{ notice }}</div>
    <p class="small muted">
      Edizioni a tempo limitato, come quelle dei videogiochi (Natale, Carnevale, Pasqua, Team of the Season…). Nel periodo
      ognuno riceve <b>in più</b> le bustine speciali del giorno; finito il periodo le carte non si trovano più, ma chi le ha le tiene.
      Tutto si può cambiare anche dopo: date, bustine al giorno, carte per bustina, carte in più o in meno.
    </p>

    <!-- Team of the Week -->
    <div class="card totw-box">
      <b>🌟 Team of the Week</b>
      <p class="small muted">
        A giornata chiusa l'app propone i 2 migliori della partita dal referto (punti, meno gli errori, più ricezioni e difese buone).
        Li controlli, li cambi se vuoi e li <b>pubblichi</b>: da quel momento la loro carta nera si trova nelle bustine normali
        (10% a bustina, si può cambiare) fino all'inizio della partita dopo, poi si chiude da sola.
        Valgono come un oro sulle quote. Chi ci entra più volte ha il numero sulla carta.
      </p>
      <form class="row wrap" @submit.prevent="proposeTotw">
        <select v-model="totwMatch" class="grow">
          <option :value="null" disabled>Proponi da una partita chiusa…</option>
          <option v-for="m in totwMatches" :key="m.id" :value="m.id">{{ m.label }}{{ m.has_totw ? ' · già fatto' : '' }}</option>
        </select>
        <button class="btn-light btn-small" :disabled="!totwMatch || busy || picked.length === 1">{{ picked.length ? 'Crea con i miei 2' : 'Proponi' }}</button>
      </form>
      <div v-if="totwMatch" class="small" style="margin-top: 8px">
        <b>Scegli tu i 2</b> <span class="muted">· lascia vuoto per la proposta automatica</span>
        <div class="row wrap" style="gap: 8px; margin-top: 4px">
          <label v-for="p in pickable" :key="p.id" class="row" style="margin: 0; gap: 4px">
            <input v-model="picked" type="checkbox" :value="p.id" :disabled="picked.length >= 2 && !picked.includes(p.id)" /> {{ p.name }}
          </label>
        </div>
      </div>
    </div>
    <div v-for="e in totws" :key="e.id" class="card exp totw" :class="{ draft: e.status === 'da_confermare' }">
      <div class="row between">
        <div class="grow">
          <b>🌟 {{ e.name }}</b>
          <div class="small muted">{{ TOTW_STATUS[e.status] }}<template v-if="e.force === 'open'"> · forzato dall'admin</template><template v-else-if="e.force === 'closed'"> · chiuso dall'admin</template><template v-else-if="e.status === 'in_corso' && e.until_label"> · fino all'inizio della partita {{ e.until_label }} ({{ fmtTime(e.until) }})</template><template v-else-if="e.status === 'conclusa' && e.until_label"> · chiuso all'inizio della partita {{ e.until_label }}</template> · trovata da {{ e.found_by }}</div>
        </div>
        <button v-if="e.status === 'da_confermare'" class="btn-yellow btn-small" :disabled="busy || !e.cards.length" @click="publishTotw(e)">✅ Pubblica</button>
      </div>
      <div class="cards">
        <div v-for="c in e.cards" :key="c.id" class="c">
          <StickerCard :player="playerById(c.player_id)" :rarity="3" small
            :special="{ theme: e.theme, name: e.name, title: c.title, image_url: c.image_url, nth: c.nth }" />
          <div class="small muted center">{{ c.why }}</div>
          <button v-if="!c.found" class="btn-light btn-small danger" @click="removeCard(e, c)">Togli</button>
        </div>
      </div>
      <form v-if="!e.found_by" class="row wrap add" @submit.prevent="addCard(e)">
        <select v-model="adding[e.id]" class="grow">
          <option :value="undefined" disabled>Metti un altro giocatore…</option>
          <option v-for="r in e.ranking.filter((x) => !e.cards.some((c) => c.player_id === x.player_id))" :key="r.player_id" :value="r.player_id">
            {{ playerById(r.player_id).name }} · voto {{ r.rating }} ({{ r.why }})
          </option>
        </select>
        <button class="btn-light btn-small" :disabled="!adding[e.id] || busy">+ Aggiungi</button>
      </form>
      <div v-if="e.status !== 'da_confermare'" class="grid2 totw-ctl">
        <div class="field"><label>Trovabile</label>
          <select :value="e.force || ''" @change="(ev) => setTotw(e, { force: ev.target.value || null })">
            <option value="">Automatico (fino alla partita dopo)</option>
            <option value="open">Sempre trovabile</option>
            <option value="closed">Non trovabile</option>
          </select>
        </div>
        <div class="field"><label>% nelle bustine normali</label>
          <input type="number" min="0" max="100" :value="e.drop_pct" @change="(ev) => setTotw(e, { drop_pct: Number(ev.target.value) })" />
        </div>
      </div>
      <button v-if="!e.found_by" class="btn-light btn-small danger" :class="{ 'btn-danger': armed === e.id }" @click="remove(e)">
        {{ armed === e.id ? 'Tocca ancora per eliminarlo' : 'Elimina' }}
      </button>
    </div>

    <h3 class="sec">✨ Edizioni a tempo</h3>
    <!-- nuova espansione -->
    <form class="card" @submit.prevent="create">
      <b>✨ Nuova espansione</b>
      <div class="field" style="margin-top: 10px"><label>Nome</label><input v-model="form.name" placeholder="es. Natale 2026" required /></div>
      <div class="grid2">
        <div class="field"><label>Tema</label>
          <select v-model="form.theme"><option v-for="(l, k) in themes" :key="k" :value="k">{{ THEME_ICON[k] || '✨' }} {{ l }}</option></select>
        </div>
        <div />
        <div class="field"><label>Dal</label><input v-model="form.starts_on" type="date" required /></div>
        <div class="field"><label>Al (compreso)</label><input v-model="form.ends_on" type="date" required /></div>
        <div class="field"><label>Bustine speciali al giorno</label><input v-model.number="form.packs_per_day" type="number" min="0" max="10" required /></div>
        <div class="field"><label>Carte per bustina</label><input v-model.number="form.cards_per_pack" type="number" min="1" max="10" required /></div>
        <div class="field"><label>% nelle bustine normali</label><input v-model.number="form.drop_pct" type="number" min="0" max="100" required /></div>
      </div>
      <div class="small muted label">Carte: scegli i giocatori (e, se vuoi, un titolo per la carta)</div>
      <div class="pick-list">
        <label v-for="p in players" :key="p.id" class="pick-row" :class="{ on: form.picked.includes(p.id) }">
          <input v-model="form.picked" type="checkbox" :value="p.id" />
          <span class="nm">{{ p.number != null ? `#${p.number} ` : '' }}{{ p.name }}</span>
          <input v-if="form.picked.includes(p.id)" v-model="form.titles[p.id]" class="title" placeholder="Titolo (es. Babbo Rossi)" @click.prevent.stop />
        </label>
      </div>
      <button class="btn-block btn-yellow" :disabled="busy || !form.picked.length">Crea con {{ form.picked.length }} {{ form.picked.length === 1 ? 'carta' : 'carte' }}</button>
    </form>

    <!-- espansioni esistenti -->
    <div v-for="e in limited" :key="e.id" class="card exp">
      <div class="row between">
        <div class="grow">
          <b>{{ THEME_ICON[e.theme] || '✨' }} {{ e.name }}</b>
          <div class="small muted">{{ fmtDay(e.starts_on) }} → {{ fmtDay(e.ends_on) }} · {{ STATUS[e.status] }} · trovata da {{ e.found_by }}</div>
          <div class="small muted">{{ e.packs_per_day }} {{ e.packs_per_day === 1 ? 'bustina' : 'bustine' }} al giorno · {{ e.cards_per_pack }} {{ e.cards_per_pack === 1 ? 'carta' : 'carte' }} per bustina<template v-if="e.drop_pct"> · {{ e.drop_pct }}% nelle bustine normali</template> · {{ e.cards.length }} carte</div>
        </div>
        <button class="btn-light btn-small" @click="toggle(e)">{{ e.active ? 'Sospendi' : 'Riattiva' }}</button>
      </div>

      <button class="btn-light btn-small" style="margin-top: 8px" @click="startEdit(e)">{{ editing?.id === e.id ? 'Chiudi modifica' : '✏️ Modifica' }}</button>
      <form v-if="editing?.id === e.id" class="edit" @submit.prevent="saveEdit">
        <div class="grid2">
          <div class="field"><label>Nome</label><input v-model="editing.name" required /></div>
          <div class="field"><label>Tema</label>
            <select v-model="editing.theme"><option v-for="(l, k) in themes" :key="k" :value="k">{{ THEME_ICON[k] || '✨' }} {{ l }}</option></select>
          </div>
          <div class="field"><label>Dal</label><input v-model="editing.starts_on" type="date" required /></div>
          <div class="field"><label>Al (compreso)</label><input v-model="editing.ends_on" type="date" required /></div>
          <div class="field"><label>Bustine speciali al giorno</label><input v-model.number="editing.packs_per_day" type="number" min="0" max="10" required /></div>
          <div class="field"><label>Carte per bustina</label><input v-model.number="editing.cards_per_pack" type="number" min="1" max="10" required /></div>
          <div class="field"><label>% nelle bustine normali</label><input v-model.number="editing.drop_pct" type="number" min="0" max="100" required /></div>
        </div>
        <button class="btn-block btn-yellow" :disabled="busy">Salva</button>
      </form>

      <div class="cards">
        <div v-for="c in e.cards" :key="c.id" class="c">
          <StickerCard :player="playerById(c.player_id)" :rarity="3" small
            :special="{ theme: e.theme, name: e.name, title: c.title, image_url: c.image_url }" />
          <div class="small muted center">trovata {{ c.found }} {{ c.found === 1 ? 'volta' : 'volte' }}</div>
          <input :value="c.title" class="title-in" placeholder="Titolo" @change="(ev) => saveTitle(e, c, ev.target.value)" />
          <label class="btn btn-light btn-small file">🎨 Immagine
            <input type="file" accept="image/*" @change="(ev) => uploadImage(e, c, ev)" />
          </label>
          <button v-if="!c.found" class="btn-light btn-small danger" @click="removeCard(e, c)">Togli</button>
        </div>
      </div>
      <form class="row wrap add" @submit.prevent="addCard(e)">
        <select v-model="adding[e.id]" class="grow">
          <option :value="undefined" disabled>Aggiungi una carta…</option>
          <option v-for="p in players" :key="p.id" :value="p.id">{{ p.number != null ? `#${p.number} ` : '' }}{{ p.name }}</option>
        </select>
        <button class="btn-light btn-small" :disabled="!adding[e.id] || busy">+ Aggiungi</button>
      </form>
      <p class="small muted">«Immagine»: una versione speciale del giocatore (per esempio con il cappello di Natale, fatta con un'AI); lo sfondo verde o a tinta unita si toglie da solo. Senza, la carta usa il suo avatar. Le carte già trovate da qualcuno non si possono togliere.</p>
      <button v-if="!e.found_by" class="btn-light btn-small danger" :class="{ 'btn-danger': armed === e.id }" @click="remove(e)">
        {{ armed === e.id ? 'Tocca ancora per eliminarla' : 'Elimina espansione' }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { api } from '../../api'
import AdminNav from '../../components/AdminNav.vue'
import StickerCard from '../../components/StickerCard.vue'
import { readImage } from '../../imageFile'
import { THEME_ICON } from '../../themes'

const TOTW_STATUS = { da_confermare: '⏳ Da confermare: non si trova ancora', in_corso: '🟢 Si trova nelle bustine', conclusa: 'Chiuso: non si trova più', sospesa: 'Sospeso' }
const STATUS = { in_corso: 'in corso', futura: 'deve ancora iniziare', conclusa: 'conclusa', sospesa: 'sospesa' }
const expansions = ref([])
const limited = computed(() => expansions.value.filter((e) => e.kind !== 'totw'))
const totws = computed(() => expansions.value.filter((e) => e.kind === 'totw'))
const totwMatches = ref([])
const totwMatch = ref(null)
const picked = ref([])
// per scegliere a mano: solo chi ha giocato quella partita
const pickable = computed(() => {
  const played = totwMatches.value.find((m) => m.id === totwMatch.value)?.players || []
  return players.value.filter((p) => !played.length || played.includes(p.id))
})
const themes = ref({})
const players = ref([])
const error = ref('')
const notice = ref('')
const busy = ref(false)
const armed = ref(null)
const editing = ref(null)
const adding = reactive({})
const blank = () => ({ name: '', theme: 'natale', starts_on: '', ends_on: '', packs_per_day: 1, cards_per_pack: 1, drop_pct: 0, picked: [], titles: {} })
const form = reactive(blank())

const playerById = (id) => players.value.find((p) => p.id === id) || { name: '?' }
const fmtTime = (iso) => new Date(iso).toLocaleString('it-IT', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
const fmtDay = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString('it-IT', { day: 'numeric', month: 'short', year: 'numeric' })

async function load() {
  const [e, p] = await Promise.all([api('/admin/expansions'), api('/admin/players')])
  expansions.value = e.expansions
  themes.value = e.themes
  totwMatches.value = e.totw_matches || []
  players.value = p.players.filter((x) => x.active)
}
async function run(fn, message) {
  error.value = notice.value = ''
  busy.value = true
  try {
    await fn()
    await load()
    if (message) notice.value = message
  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}
const create = () =>
  run(async () => {
    const { picked, titles, ...rest } = form
    await api('/admin/expansions', { method: 'POST', body: { ...rest, player_ids: picked, titles } })
    Object.assign(form, blank())
  }, 'Espansione creata: nel periodo ognuno riceverà le sue bustine speciali')
const toggle = (e) => run(() => api(`/admin/expansions/${e.id}`, { method: 'PUT', body: { active: !e.active } }), e.active ? 'Sospesa' : 'Riattivata')
const proposeTotw = () =>
  run(async () => {
    await api('/admin/totw', { method: 'POST', body: { match_id: totwMatch.value, player_ids: picked.value } })
    totwMatch.value = null
    picked.value = []
  }, 'Team of the Week proposto: controllalo e pubblicalo')
const publishTotw = (e) => run(() => api(`/admin/expansions/${e.id}/publish`, { method: 'POST' }), 'Pubblicato: ora si trova nelle bustine')
const setTotw = (e, body) => run(() => api(`/admin/expansions/${e.id}`, { method: 'PUT', body }), 'Salvato')
function startEdit(e) {
  editing.value = editing.value?.id === e.id ? null
    : { id: e.id, name: e.name, theme: e.theme, starts_on: e.starts_on, ends_on: e.ends_on, packs_per_day: e.packs_per_day, cards_per_pack: e.cards_per_pack, drop_pct: e.drop_pct }
}
const saveEdit = () =>
  run(async () => {
    const { id, ...body } = editing.value
    await api(`/admin/expansions/${id}`, { method: 'PUT', body })
    editing.value = null
  }, 'Espansione aggiornata')
const saveTitle = (e, c, title) => run(() => api(`/admin/expansions/${e.id}/cards/${c.id}`, { method: 'PUT', body: { title } }), 'Titolo salvato')
const addCard = (e) =>
  run(async () => {
    await api(`/admin/expansions/${e.id}/cards`, { method: 'POST', body: { player_id: adding[e.id] } })
    delete adding[e.id]
  }, 'Carta aggiunta')
const removeCard = (e, c) => run(() => api(`/admin/expansions/${e.id}/cards/${c.id}`, { method: 'DELETE' }), 'Carta tolta')
function remove(e) {
  if (armed.value !== e.id) {
    armed.value = e.id
    setTimeout(() => (armed.value = armed.value === e.id ? null : armed.value), 4000)
    return
  }
  run(() => api(`/admin/expansions/${e.id}`, { method: 'DELETE' }), 'Espansione eliminata')
}
function uploadImage(e, c, ev) {
  const file = ev.target.files?.[0]
  ev.target.value = ''
  if (!file) return
  run(async () => {
    const image = await readImage(file, { max: 1000, png: true })
    await api(`/admin/expansions/${e.id}/cards/${c.id}`, { method: 'PUT', body: { image } })
  }, 'Immagine della carta aggiornata')
}
onMounted(() => load().catch((err) => (error.value = err.message)))
</script>

<style scoped>
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 0 10px; }
.label { margin: 6px 0; }
.pick-list { display: grid; gap: 6px; margin-bottom: 12px; }
.pick-row { display: flex; align-items: center; gap: 8px; padding: 6px 8px; border-radius: 10px; background: var(--bg); flex-wrap: wrap; }
.pick-row.on { outline: 2px solid var(--yellow); }
.pick-row input[type='checkbox'] { width: 20px; height: 20px; flex: none; }
.pick-row .nm { flex: 1; min-width: 0; font-weight: 700; }
.pick-row .title { flex: 1 1 160px; padding: 6px 8px; }
.edit { margin-top: 10px; padding: 10px; border-radius: 12px; background: var(--bg); }
.cards { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin: 10px 0; }
@media (min-width: 620px) { .cards { grid-template-columns: repeat(5, minmax(0, 1fr)); } }
.c { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.center { text-align: center; }
.title-in { width: 100%; min-width: 0; padding: 5px 6px; font-size: 0.8rem; }
.file { position: relative; overflow: hidden; width: 100%; }
.file input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }
.add { margin-bottom: 8px; }
.add select { min-width: 0; }
.danger { color: var(--red); }
.totw-box { border: 2px solid #000; }
.exp.totw { border: 2px solid #000; }
.exp.totw.draft { border-style: dashed; }
.totw-ctl { margin-top: 10px; }
.sec { margin: 18px 0 8px; }
</style>
