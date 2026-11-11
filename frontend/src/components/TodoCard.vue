<template>
  <div v-if="items.length" class="card todo">
    <strong>Da fare</strong>
    <router-link v-for="it in items" :key="it.key" :to="it.to" class="item" :class="it.tone">
      <span class="ico" aria-hidden="true">{{ it.icon }}</span>
      <span class="grow">
        <b>{{ it.title }}</b>
        <span class="small muted detail">{{ it.detail }}</span>
      </span>
      <span aria-hidden="true">›</span>
    </router-link>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, feature, formatDate, store } from '../api'

// Scorciatoie per admin e scout: quello che serve adesso, senza cercarlo nel menu.
const scout = ref([])
const admin = ref([])

const vs = (m) => `${m.home ? 'vs' : '@'} ${m.opponent.name}`
const finished = (m) => m.sets_won === 3 || m.sets_lost === 3

const items = computed(() => {
  const list = []
  // per tutti: bustine di figurine da aprire
  if (feature('stickers') && store.user?.packs) {
    const n = store.user.packs
    list.push({ key: 'packs', to: '/bustine', icon: '🎴', tone: 'go', title: `${n} ${n === 1 ? 'bustina' : 'bustine'} da aprire`,
      detail: 'Figurine dei giocatori: aprila e completa l\'album' })
  }
  for (const m of scout.value.filter((m) => m.can_scout && !finished(m) && feature('scout'))) {
    list.push({ key: `s${m.id}`, to: `/scout/${m.id}`, icon: '📋', tone: 'live', title: `Scout ${vs(m)}`,
      detail: m.set_scores.length ? `In corso: ${m.set_scores.map((x) => x.join('-')).join(', ')}` : 'La partita è iniziata: apri lo scout' })
  }
  for (const m of admin.value) {
    if (m.admin_status === 'draft') {
      list.push({ key: `d${m.id}`, to: `/admin/partite/${m.id}`, icon: '📝', title: `Pubblica ${vs(m)}`,
        detail: feature('bets') ? `Bozza con ${m.options} scommesse · ${formatDate(m.starts_at)}` : formatDate(m.starts_at) })
    } else if (['open', 'locked'].includes(m.admin_status) && finished(m)) {
      list.push({ key: `c${m.id}`, to: `/admin/partite/${m.id}`, icon: '💰', tone: 'go', title: `Chiudi la giornata ${vs(m)}`,
        detail: feature('bets') ? `Finita ${m.sets_won}-${m.sets_lost}: controlla gli esiti e paga le vincite` : `Finita ${m.sets_won}-${m.sets_lost}: controlla e chiudi` })
    } else if (m.status === 'locked' && !m.set_scores.length && new Date(m.starts_at) < Date.now() - 3 * 3600e3) {
      list.push({ key: `r${m.id}`, to: `/admin/partite/${m.id}`, icon: '✍️', title: `Referto ${vs(m)}`,
        detail: 'Nessuno scout: inserisci il risultato a mano' })
    }
  }
  return list
})

onMounted(async () => {
  try {
    if (store.user?.can_scout && feature('scout')) scout.value = (await api('/scout/matches')).matches
    if (store.user?.is_admin) admin.value = (await api('/admin/matches')).matches
  } catch {
    /* è solo una scorciatoia: se non carica, resta il menu */
  }
})
</script>

<style scoped>
.todo { border-color: var(--navy-2); }
.item { display: flex; align-items: center; gap: 10px; padding: 10px 0 0; }
.item + .item { border-top: 1px solid var(--line); margin-top: 10px; }
.ico { font-size: 1.3rem; }
.detail { display: block; }
.live b { color: var(--red); }
.go b { color: var(--green); }
</style>
