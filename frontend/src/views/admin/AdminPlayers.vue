<template>
  <div class="page">
    <AdminNav />
    <p class="small muted">
      Ti basta indicare nome, numero, ruolo e chi è <b>titolare presunto</b>. Il resto lo impara l'app dalle partite:
      dalle formazioni e dai cambi segnati nello scout capisce chi parte davvero titolare, e dai punti fatti quanto
      rende ognuno. Aggiungi anche l'<b>allenatore</b>: ci sono scommesse su cambi, timeout e cartellini.
    </p>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="notice" class="success">{{ notice }}</div>

    <!-- figurine: foto o avatar pronto -->
    <div class="card">
      <b>🃏 Figurine</b>
      <p class="small muted">
        Per ogni giocatore e per l'allenatore hai due possibilità:
      </p>
      <ul class="small muted tips">
        <li><b>📷 Foto</b>: una foto dal telefono; la ritagli col dito sul mezzo busto e diventa la figurina, stile album dei calciatori.</li>
        <li><b>🎨 Avatar pronto</b>: un avatar da videogioco fatto con un'AI per immagini (Gemini, ChatGPT…) partendo dalla sua foto e con la nostra maglia; copia il testo qui sotto. Chiedi prima il permesso al compagno.</li>
      </ul>
      <details class="small">
        <summary><b>Testo da dare all'AI</b> (allega la foto del giocatore e una foto della nostra maglia)</summary>
        <p class="prompt">{{ prompt('NUMERO') }}</p>
        <p class="muted">Nella lista qui sotto, «Copia testo» lo copia già con il numero del giocatore.</p>
      </details>
      <label class="btn btn-yellow file bulk" :class="{ busy: bulk.running }">📦 Carica tutti gli avatar insieme
        <input type="file" accept="image/*" multiple @change="uploadMany" />
      </label>
      <p class="small muted">
        Chiama ogni file con il <b>numero di maglia</b> (per esempio <code>14.png</code>) o con il <b>nome</b> come è scritto qui
        (<code>Rossi.png</code>); per l'allenatore usa il suo nome. Lo sfondo verde o a tinta unita viene tolto da solo.
      </p>
      <ul v-if="bulk.results.length" class="small bulk-res">
        <li v-for="r in bulk.results" :key="r.file" :class="r.ok ? 'ok' : 'ko'">{{ r.ok ? '✓' : '✗' }} {{ r.file }} → {{ r.text }}</li>
      </ul>
      <p class="small muted" style="margin-top: 6px">Senza foto la figurina resta grigia.</p>
    </div>
    <JerseyUpload v-if="feature('stickers')" />
    <ExtraCards v-if="feature('stickers')" :players="players.filter((p) => p.role !== 'A')" />
    <IconCards v-if="feature('stickers')" />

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
        <label class="starter span2">
          <input v-model="form.absent" type="checkbox" /> Assente per un periodo
          <span class="small muted">(niente scommesse né scout, ma resta nelle figurine)</span>
        </label>
      </div>
      <div class="row">
        <button>{{ form.id ? 'Salva' : 'Aggiungi' }}</button>
        <button v-if="form.id" type="button" class="btn-light" @click="reset">Annulla</button>
      </div>
    </form>

    <div v-for="p in players" :key="p.id" class="card player" :class="{ off: !p.active }">
      <div class="p-head">
        <div class="thumb" :class="{ empty: !p.avatar_url }">
          <img v-if="p.avatar_url" :src="p.avatar_url" alt="" />
          <svg v-else viewBox="0 0 100 120" aria-hidden="true"><circle cx="50" cy="40" r="21" /><path d="M10 120 C12 84 30 72 50 72 C70 72 88 84 90 120 Z" /></svg>
        </div>
        <div class="info">
          <div class="name"><span v-if="p.number != null" class="num">{{ p.number }}</span>{{ p.name }}</div>
          <div class="tags">
            <span class="tag">{{ ROLES[p.role] }}</span>
            <span v-if="p.starter && p.role !== 'A'" class="tag gold">Titolare presunto</span>
            <span v-if="p.absent" class="tag absent">🩹 Assente</span>
            <span v-if="!p.active" class="tag muted-tag">Non in rosa</span>
            <span class="tag" :class="p.avatar_url ? 'ok' : 'muted-tag'">{{ p.avatar_url ? '🃏 Figurina pronta' : 'Senza figurina' }}</span>
          </div>
          <div v-if="p.role !== 'A' && p.estimate?.tracked_matches" class="small learned">
            Dallo scout ({{ p.estimate.tracked_matches }} {{ p.estimate.tracked_matches === 1 ? 'partita' : 'partite' }}):
            parte in campo nel {{ Math.round(p.estimate.start_share * 100) }}% dei set, gioca nel {{ Math.round(p.estimate.court_share * 100) }}%
            → per l'app è {{ p.estimate.starter ? 'titolare' : 'riserva' }}
          </div>
        </div>
      </div>
      <div class="p-actions">
        <button class="btn-light btn-small" @click="edit(p)">✏️ Modifica</button>
        <button class="btn-light btn-small" @click="toggle(p)">{{ p.active ? '➖ Togli dalla rosa' : '➕ Rimetti in rosa' }}</button>
        <button v-if="p.active" class="btn-light btn-small" @click="toggleAbsent(p)">{{ p.absent ? '✅ È rientrato' : '🩹 Segna assente' }}</button>
        <label class="btn btn-light btn-small file" :class="{ busy: uploading === p.id }">📷 {{ p.avatar_url ? 'Cambia foto' : 'Foto' }}
          <input type="file" accept="image/*" @change="(e) => pickPhoto(p, e)" />
        </label>
        <label class="btn btn-light btn-small file" :class="{ busy: uploading === p.id }">🎨 Avatar pronto
          <input type="file" accept="image/*" @change="(e) => uploadPhoto(p, e, true)" />
        </label>
        <button class="btn-light btn-small" @click="copyPrompt(p)">{{ copied === p.id ? '✓ Copiato' : '📋 Copia testo AI' }}</button>
        <button v-if="p.avatar_url" class="btn-light btn-small" @click="removePhoto(p)">🗑 Togli figurina</button>
        <button class="btn-light btn-small danger" @click="removePlayer(p)">❌ Elimina giocatore</button>
      </div>
    </div>
    <PhotoCropper v-if="cropping" :file="cropping.file" :name="cropping.player.name" @cancel="cropping = null" @done="cropped" />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ROLES, api, feature } from '../../api'
import AdminNav from '../../components/AdminNav.vue'
import PhotoCropper from '../../components/PhotoCropper.vue'
import { readImage } from '../../imageFile'
import JerseyUpload from '../../components/JerseyUpload.vue'
import ExtraCards from '../../components/ExtraCards.vue'
import IconCards from '../../components/IconCards.vue'

const blank = () => ({ id: null, name: '', number: '', role: 'S', starter: false, absent: false })
const players = ref([])
const form = reactive(blank())
const error = ref('')
const notice = ref('')
const uploading = ref(null)

const cropping = ref(null)
const bulk = reactive({ running: false, results: [] })
const norm = (t) => (t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()
// abbina il file al giocatore: numero di maglia, oppure nome (anche solo il cognome)
function playerForFile(name) {
  const stem = norm(name.replace(/\.[^.]+$/, ''))
  const num = stem.match(/^\d+$/) ? Number(stem) : null
  if (num !== null) return players.value.find((p) => p.number === num)
  return players.value.find((p) => norm(p.name) === stem) ||
    players.value.find((p) => norm(p.name).split(' ').includes(stem) || stem.split(' ').includes(norm(p.name)))
}
async function uploadMany(e) {
  const files = [...(e.target.files || [])]
  e.target.value = ''
  if (!files.length) return
  error.value = notice.value = ''
  bulk.running = true
  bulk.results = []
  for (const file of files) {
    const p = playerForFile(file.name)
    if (!p) {
      bulk.results.push({ file: file.name, ok: false, text: 'nessun giocatore con questo numero o nome' })
      continue
    }
    try {
      const image = await readImage(file, { max: 1000, png: true })
      const { player } = await api(`/admin/players/${p.id}/photo`, { method: 'POST', body: { image, ready: true } })
      Object.assign(p, player)
      bulk.results.push({ file: file.name, ok: true, text: p.name })
    } catch (err) {
      bulk.results.push({ file: file.name, ok: false, text: err.message })
    }
  }
  bulk.running = false
  const ok = bulk.results.filter((r) => r.ok).length
  notice.value = `${ok} ${ok === 1 ? 'avatar caricato' : 'avatar caricati'} su ${files.length}`
}
const copied = ref(null)
// testo per un'AI di immagini: ritratto simil-realistico con la nostra maglia
const prompt = (number) =>
  `Usa la prima foto come riferimento per il viso e crea l'avatar di questa persona in stile videogioco sportivo 3D (come i giocatori di EA FC o eFootball), molto somigliante: stessi lineamenti, capelli, barba e colore della pelle. ` +
  `Inquadratura dalla vita in su, corpo girato di tre quarti, viso verso l'osservatore, espressione sicura, braccia rilassate. ` +
  `Indossa la maglia da pallavolo della seconda foto (bordeaux scuro con macchie nere) con il numero ${number} bianco sul petto. ` +
  `Sfondo verde acceso uniforme tipo green screen (#00FF00), senza ombre né oggetti, nessun verde sulla persona. ` +
  `Luce da studio, immagine verticale 3:4, la persona occupa quasi tutta l'altezza, nessuna scritta.`
async function copyPrompt(p) {
  try {
    await navigator.clipboard.writeText(prompt(p.number ?? (p.role === 'A' ? 'nessun numero (è l\'allenatore, polo blu)' : '')))
    copied.value = p.id
    setTimeout(() => (copied.value = null), 2000)
  } catch {
    error.value = 'Copia non riuscita: tieni premuto sul testo qui sopra per copiarlo'
  }
}
function pickPhoto(p, e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (file) cropping.value = { player: p, file }
}
async function cropped(image) {
  const p = cropping.value.player
  cropping.value = null
  await send(p, image, false)
}
async function uploadPhoto(p, e, ready = false) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (!file) return
  try {
    await send(p, await readImage(file, { max: 900, png: ready }), ready)
  } catch (err) {
    error.value = err.message
  }
}
async function send(p, image, ready) {
  error.value = notice.value = ''
  uploading.value = p.id
  try {
    const { player } = await api(`/admin/players/${p.id}/photo`, { method: 'POST', body: { image, ready } })
    Object.assign(p, player)
    notice.value = `Figurina di ${p.name} pronta`
  } catch (err) {
    error.value = err.message
  } finally {
    uploading.value = null
  }
}
async function removePhoto(p) {
  error.value = notice.value = ''
  try {
    Object.assign(p, (await api(`/admin/players/${p.id}/photo`, { method: 'DELETE' })).player)
  } catch (err) {
    error.value = err.message
  }
}
async function removePlayer(p) {
  if (!confirm(`Eliminare ${p.name} per sempre? Spariscono statistiche, figurine e scambi che lo riguardano; le giocate aperte su di lui sono rimborsate. Se ha solo smesso di giocare, usa "Togli dalla rosa".`)) return
  error.value = notice.value = ''
  try {
    await api(`/admin/players/${p.id}`, { method: 'DELETE' })
    players.value = players.value.filter((x) => x.id !== p.id)
    notice.value = `${p.name} eliminato`
  } catch (err) {
    error.value = err.message
  }
}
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
  const body = { name: form.name, number: form.number === '' ? null : form.number, role: form.role, starter: form.role !== 'A' && form.starter, absent: !!form.absent }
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

async function toggleAbsent(p) {
  error.value = notice.value = ''
  try {
    await api(`/admin/players/${p.id}`, { method: 'PUT', body: { absent: !p.absent } })
    notice.value = p.absent ? `${p.name} è rientrato: torna nelle scommesse e nello scout` : `${p.name} segnato assente: fuori da scommesse e scout, resta nelle figurine`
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
.starter input { width: 22px; height: 22px; flex: none; }
.starter { flex-wrap: wrap; }
.learned { color: var(--navy-2); margin-top: 2px; }
@media (prefers-color-scheme: dark) { .learned { color: var(--yellow); } }
.tips { margin: 4px 0 8px; padding-left: 18px; }
.bulk { margin: 10px 0 6px; width: 100%; }
.bulk-res { margin: 6px 0; padding-left: 16px; }
.bulk-res .ok { color: var(--green); }
.bulk-res .ko { color: var(--red); }
.prompt { background: var(--bg); border-radius: 8px; padding: 8px 10px; user-select: text; }
.player { display: flex; flex-direction: column; gap: 12px; }
.p-head { display: flex; gap: 12px; align-items: flex-start; }
.thumb { width: 56px; height: 74px; flex: none; border-radius: 10px; overflow: hidden; background: var(--bg); border: 1px solid var(--line); display: grid; place-items: end center; }
.thumb img { width: 100%; height: 100%; object-fit: cover; object-position: 50% 15%; }
.thumb.empty svg { width: 78%; fill: var(--muted); opacity: 0.35; }
.info { flex: 1; min-width: 0; }
.name { font-weight: 800; font-size: 1.05rem; line-height: 1.3; overflow-wrap: anywhere; }
.num { display: inline-block; margin-right: 8px; background: var(--navy); color: var(--yellow); border-radius: 7px; padding: 0 8px; font-size: 0.9rem; vertical-align: 1px; }
.tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
.tag { font-size: 0.75rem; font-weight: 700; padding: 2px 9px; border-radius: 999px; background: var(--bg); color: var(--text); border: 1px solid var(--line); }
.tag.gold { background: var(--amber-bg); border-color: transparent; color: #8a6400; }
.tag.ok { background: var(--green-bg); border-color: transparent; color: var(--green); }
.tag.absent { background: var(--red-bg); border-color: transparent; color: var(--red); }
.muted-tag { color: var(--muted); }
.p-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
@media (min-width: 620px) { .p-actions { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
.p-actions > * { width: 100%; min-height: 40px; margin: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.file { position: relative; overflow: hidden; display: inline-flex; align-items: center; cursor: pointer; }
.file input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }
.file.busy { opacity: 0.5; pointer-events: none; }
</style>
