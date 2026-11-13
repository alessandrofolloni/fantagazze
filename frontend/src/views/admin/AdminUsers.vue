<template>
  <div class="page">
    <AdminNav />
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="notice" class="success">{{ notice }}</div>
    <div class="card row between backup">
      <div class="grow">
        <b>💾 Copia di sicurezza</b>
        <div class="small muted">Scarica tutto il database (utenti, rosa, partite, giocate, scout).</div>
      </div>
      <button class="btn-light btn-small" :disabled="downloading" @click="backup">{{ downloading ? 'Preparo…' : 'Scarica' }}</button>
    </div>
    <!-- bustine in regalo -->
    <form v-if="store.user?.is_superadmin" class="card gift" @submit.prevent="gift(null)">
      <b>🎁 Regala bustine</b>
      <div class="small muted">A tutti, oppure a una persona con il pulsante «🎁 Bustine» sulla sua riga.</div>
      <div class="row wrap" style="margin-top: 8px">
        <input v-model.number="giftCount" type="number" min="1" max="20" style="width: 80px" required />
        <input v-model="giftNote" placeholder="Motivo (es. Vittoria nel derby)" class="grow" />
        <button class="btn-yellow btn-small" :disabled="giving">Regala a tutti</button>
      </div>
    </form>

    <div v-for="u in users" :key="u.id" class="card">
      <div class="row between">
        <div class="grow">
          <b>{{ u.name }}</b> <span v-if="u.is_admin" class="badge">admin</span>
          <span v-if="u.is_scorer" class="badge open">scout</span>
          <div class="small muted">{{ u.email }} · {{ u.bets }} giocate</div>
          <label class="small link-player">Giocatore collegato
            <select :value="u.player_id ?? ''" @change="linkPlayer(u, $event.target.value)">
              <option value="">Nessuno</option>
              <option v-for="p in freePlayers(u)" :key="p.id" :value="p.id">{{ p.number != null ? `${p.number} ` : '' }}{{ p.name }}</option>
            </select>
          </label>
        </div>
        <div class="big small-big">{{ formatPoints(u.balance) }}</div>
      </div>
      <div class="row wrap" style="margin-top: 10px">
        <button class="btn-light btn-small" @click="resetPassword(u)">Reset password</button>
        <button class="btn-light btn-small" @click="adjusting = adjusting === u.id ? null : u.id">Punti ±</button>
        <button v-if="store.user?.is_superadmin" class="btn-light btn-small" @click="gifting = gifting === u.id ? null : u.id">🎁 Bustine</button>
        <button class="btn-light btn-small" @click="toggleScorer(u)">
          {{ u.is_scorer ? 'Togli scout' : 'Abilita scout' }}
        </button>
        <button v-if="u.id !== store.user.id" class="btn-light btn-small"
          :class="{ 'btn-danger': armed === u.id }" @click="remove(u)">
          {{ armed === u.id ? (u.bets ? `Sicuro? Cancella anche ${u.bets} giocate e tutti i suoi dati` : 'Tocca ancora per eliminare') : 'Elimina' }}
        </button>
        <button v-if="u.id !== store.user.id" class="btn-light btn-small" @click="toggleAdmin(u)">
          {{ u.is_admin ? 'Togli admin' : 'Rendi admin' }}
        </button>
      </div>
      <form v-if="gifting === u.id" class="row wrap" style="margin-top: 10px" @submit.prevent="gift(u)">
        <input v-model.number="giftCount" type="number" min="1" max="20" style="width: 80px" required />
        <input v-model="giftNote" placeholder="Motivo" class="grow" />
        <button class="btn-yellow btn-small" :disabled="giving">Regala a {{ u.name }}</button>
      </form>
      <form v-if="adjusting === u.id" class="row wrap" style="margin-top: 10px" @submit.prevent="adjust(u)">
        <input v-model.number="amount" type="number" placeholder="es. 200 o -100" style="width: 140px" required />
        <input v-model="note" placeholder="Motivo" class="grow" />
        <button class="btn-small">Applica</button>
      </form>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api, formatPoints, store } from '../../api'
import AdminNav from '../../components/AdminNav.vue'

const users = ref([])
const players = ref([])
// nel menu solo i giocatori ancora liberi (e quello già collegato a questa persona): niente doppi collegamenti
const freePlayers = (u) => {
  const taken = new Set(users.value.filter((x) => x.player_id && x.id !== u.id).map((x) => x.player_id))
  return players.value.filter((p) => !taken.has(p.id))
}
const error = ref('')
const notice = ref('')
const adjusting = ref(null)
const amount = ref(null)
const note = ref('')
const gifting = ref(null)
const giftCount = ref(1)
const giftNote = ref('')
const giving = ref(false)
async function gift(u) {
  error.value = notice.value = ''
  giving.value = true
  try {
    const body = u ? { user_ids: [u.id], count: giftCount.value, note: giftNote.value } : { all: true, count: giftCount.value, note: giftNote.value }
    const res = await api('/admin/stickers/gift', { method: 'POST', body })
    notice.value = u
      ? `${res.packs} ${res.packs === 1 ? 'bustina regalata' : 'bustine regalate'} a ${u.name}`
      : `${giftCount.value} ${giftCount.value === 1 ? 'bustina' : 'bustine'} a testa regalate a ${res.users} persone`
    gifting.value = null
    giftNote.value = ''
  } catch (e) {
    error.value = e.message
  } finally {
    giving.value = false
  }
}

async function load() {
  users.value = (await api('/admin/users')).users
  if (!players.value.length) players.value = (await api('/admin/players')).players.filter((p) => p.role !== 'A')
}

async function run(fn) {
  error.value = notice.value = ''
  try {
    await fn()
    await load()
  } catch (e) {
    error.value = e.message
  }
}

const resetPassword = (u) =>
  run(async () => {
    const { temporary_password } = await api(`/admin/users/${u.id}/reset-password`, { method: 'POST' })
    notice.value = `Nuova password temporanea per ${u.name}: ${temporary_password} (comunicagliela, poi la cambia dal profilo)`
  })

const adjust = (u) =>
  run(async () => {
    await api(`/admin/users/${u.id}/adjust`, { method: 'POST', body: { amount: amount.value, note: note.value } })
    notice.value = `Saldo di ${u.name} aggiornato`
    adjusting.value = null
    amount.value = null
    note.value = ''
  })

// eliminare chiede due tocchi (nella webapp non ci sono finestre di conferma)
const armed = ref(null)
function remove(u) {
  if (armed.value !== u.id) {
    armed.value = u.id
    return
  }
  armed.value = null
  run(async () => {
    await api(`/admin/users/${u.id}`, { method: 'DELETE' })
    notice.value = `Account di ${u.name} eliminato`
  })
}

const linkPlayer = (u, value) =>
  run(async () => {
    await api(`/admin/users/${u.id}/player`, { method: 'POST', body: { player_id: value || null } })
    notice.value = value ? `${u.name} ora vede le statistiche del suo giocatore nel Profilo` : `${u.name} non è più collegato a un giocatore`
  })

const toggleAdmin = (u) => run(() => api(`/admin/users/${u.id}/admin`, { method: 'POST', body: { is_admin: !u.is_admin } }))

const toggleScorer = (u) =>
  run(async () => {
    await api(`/admin/users/${u.id}/scorer`, { method: 'POST', body: { is_scorer: !u.is_scorer } })
    notice.value = u.is_scorer ? `${u.name} non può più fare lo scout` : `${u.name} ora può inserire lo scout dal menu`
  })

const downloading = ref(false)
async function backup() {
  error.value = ''
  downloading.value = true
  try {
    const res = await fetch('/api/admin/backup', { headers: { Authorization: `Bearer ${store.token}` } })
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || 'Backup non riuscito')
    const name = (res.headers.get('Content-Disposition') || '').match(/filename="?([^";]+)/)?.[1] || 'fantagazze-backup.db'
    const url = URL.createObjectURL(await res.blob())
    const a = Object.assign(document.createElement('a'), { href: url, download: name })
    a.click()
    URL.revokeObjectURL(url)
    notice.value = `Backup scaricato: ${name}. Tienilo da parte, magari anche su Drive.`
  } catch (e) {
    error.value = e.message
  } finally {
    downloading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.small-big { font-size: 1.1rem; }
.link-player { display: flex; flex-direction: column; gap: 2px; margin-top: 6px; max-width: 240px; }
.backup { border-color: var(--navy-2); }
</style>
