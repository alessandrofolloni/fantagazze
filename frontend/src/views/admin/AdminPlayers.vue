<template>
  <div class="page">
    <AdminNav />
    <p class="small muted">
      Ti basta indicare nome, numero, ruolo e chi è <b>titolare presunto</b>. Il resto lo impara l'app dalle partite:
      dalle formazioni e dai cambi segnati nello scout capisce chi parte davvero titolare, e dai punti fatti quanto
      rende ognuno. Aggiungi anche l'<b>allenatore</b>: ci sono scommesse su cambi, timeout e cartellini.
    </p>
    <div v-if="error" class="error">{{ error }}</div>

    <form v-if="!players.length || pasteOpen" class="card" @submit.prevent="savePaste">
      <strong>Incolla la rosa</strong>
      <p class="small muted" style="margin-top: 6px">
        Uno per riga: <b>numero nome ruolo</b>, e aggiungi <b>titolare</b> (o un asterisco *) per i titolari presunti.
        Numero e ruolo si possono omettere. Ruoli: palleggiatore, opposto, schiacciatore (o banda), centrale, libero,
        allenatore, oppure le iniziali P, O, S, C, L, A.
      </p>
      <textarea v-model="paste" rows="7" :placeholder="'1 Mario Rossi palleggiatore\n7 Luca Bianchi opposto titolare\n10 Paolo Verdi centrale *\nGianni Neri allenatore\n…'" />
      <div class="row" style="margin-top: 10px">
        <button :disabled="!paste.trim()">Aggiungi tutti</button>
        <button v-if="players.length" type="button" class="btn-light" @click="pasteOpen = false">Chiudi</button>
      </div>
    </form>
    <button v-else class="btn-light btn-small" style="margin-bottom: 12px" @click="pasteOpen = true">Incolla più giocatori insieme</button>

    <form class="card" @submit.prevent="save">
      <strong>{{ form.id ? 'Modifica giocatore' : 'Nuovo giocatore' }}</strong>
      <div class="grid" style="margin-top: 10px">
        <div class="field span2"><label>Nome</label><input v-model="form.name" required /></div>
        <div class="field"><label>Numero</label><input v-model="form.number" type="number" min="0" max="99" inputmode="numeric" /></div>
        <div class="field">
          <label>Ruolo</label>
          <select v-model="form.role"><option v-for="(l, k) in ROLES" :key="k" :value="k">{{ l }}</option></select>
        </div>
        <label v-if="form.role !== 'A'" class="starter span2">
          <input v-model="form.starter" type="checkbox" /> Titolare presunto
        </label>
      </div>
      <div class="row">
        <button>{{ form.id ? 'Salva' : 'Aggiungi' }}</button>
        <button v-if="form.id" type="button" class="btn-light" @click="reset">Annulla</button>
      </div>
    </form>

    <div v-for="p in players" :key="p.id" class="card row" :class="{ off: !p.active }">
      <div class="grow">
        <div><b>{{ p.number != null ? `#${p.number} ` : '' }}{{ p.name }}</b></div>
        <div class="small muted">{{ ROLES[p.role] }}<template v-if="p.starter && p.role !== 'A'"> · titolare presunto</template><template v-if="!p.active"> · non in rosa</template></div>
        <div v-if="p.role !== 'A' && p.estimate?.tracked_matches" class="small learned">
          Dallo scout ({{ p.estimate.tracked_matches }} {{ p.estimate.tracked_matches === 1 ? 'partita' : 'partite' }}):
          parte in campo nel {{ Math.round(p.estimate.start_share * 100) }}% dei set, gioca nel {{ Math.round(p.estimate.court_share * 100) }}%
          → per l'app è {{ p.estimate.starter ? 'titolare' : 'riserva' }}
        </div>
      </div>
      <button class="btn-light btn-small" @click="edit(p)">Modifica</button>
      <button class="btn-light btn-small" @click="toggle(p)">{{ p.active ? 'Togli' : 'Rimetti' }}</button>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api, ROLES } from '../../api'
import AdminNav from '../../components/AdminNav.vue'

const blank = () => ({ id: null, name: '', number: '', role: 'S', starter: false })
const players = ref([])
const form = reactive(blank())
const error = ref('')
const paste = ref('')
const pasteOpen = ref(false)

async function load() {
  players.value = (await api('/admin/players')).players
}

function reset() {
  Object.assign(form, blank())
}

function edit(p) {
  Object.assign(form, { ...p, number: p.number ?? '' })
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

async function save() {
  error.value = ''
  const body = { name: form.name, number: form.number === '' ? null : form.number, role: form.role, starter: form.role !== 'A' && form.starter }
  try {
    if (form.id) await api(`/admin/players/${form.id}`, { method: 'PUT', body })
    else await api('/admin/players', { method: 'POST', body })
    reset()
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function savePaste() {
  error.value = ''
  try {
    await api('/admin/players/bulk', { method: 'POST', body: { text: paste.value } })
    paste.value = ''
    pasteOpen.value = false
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function toggle(p) {
  await api(`/admin/players/${p.id}`, { method: 'PUT', body: { active: !p.active } })
  await load()
}

onMounted(load)
</script>

<style scoped>
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0 10px; }
.span2 { grid-column: span 2; }
.off { opacity: 0.55; }
.starter { display: flex; align-items: center; gap: 8px; margin: 0 0 12px; color: var(--text); font-size: 0.95rem; }
.starter input { width: 22px; height: 22px; }
.learned { color: var(--navy-2); margin-top: 2px; }
@media (prefers-color-scheme: dark) { .learned { color: var(--yellow); } }
</style>
