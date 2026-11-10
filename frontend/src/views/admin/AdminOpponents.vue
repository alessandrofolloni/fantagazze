<template>
  <div class="page">
    <AdminNav />
    <p class="small muted">Inserisci le altre squadre del nostro girone di {{ store.rules?.league_name || 'campionato' }}.
      La <b>forza</b> (1-5) dell'avversario cambia le probabilità: contro una squadra forte segniamo meno e vinciamo meno.</p>
    <div v-if="error" class="error">{{ error }}</div>
    <form class="card row wrap" @submit.prevent="add">
      <input v-model="name" placeholder="Nome squadra" class="grow" required />
      <select v-model.number="strength" style="width: auto">
        <option v-for="n in 5" :key="n" :value="n">Forza {{ n }}</option>
      </select>
      <button>Aggiungi</button>
    </form>
    <div v-for="o in opponents" :key="o.id" class="card row">
      <div class="grow"><b>{{ o.name }}</b></div>
      <select :value="o.strength" style="width: auto" @change="update(o, $event.target.value)">
        <option v-for="n in 5" :key="n" :value="n">Forza {{ n }}</option>
      </select>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api, store } from '../../api'
import AdminNav from '../../components/AdminNav.vue'

const opponents = ref([])
const name = ref('')
const strength = ref(3)
const error = ref('')

async function load() {
  opponents.value = (await api('/admin/opponents')).opponents
}

async function add() {
  error.value = ''
  try {
    await api('/admin/opponents', { method: 'POST', body: { name: name.value, strength: strength.value } })
    name.value = ''
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function update(o, value) {
  await api(`/admin/opponents/${o.id}`, { method: 'PUT', body: { strength: Number(value) } })
  await load()
}

onMounted(load)
</script>
