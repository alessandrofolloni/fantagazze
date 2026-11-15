<template>
  <!-- Figurine extra fisse, come le maglie diamante: l'admin le crea, carica l'immagine e sceglie la probabilità -->
  <div class="card">
    <b>✨ Figurine extra</b>
    <p class="small muted">Versioni speciali fisse (non a tempo), per esempio «Il Capitano» o la versione speciale di un giocatore.
      Ognuna esce <b>in più</b> nelle bustine normali con la probabilità che scegli, come la maglia diamante. Se la leghi a un
      giocatore, chi la trova ha anche il bonus delle carte speciali su di lui. Senza immagine non esce.</p>
    <div v-if="error" class="error">{{ error }}</div>

    <div v-for="c in cards" :key="c.id" class="extra">
      <!-- anteprima: la carta com'è davvero (si aggiorna mentre scrivi) -->
      <div class="prev">
        <StickerCard :player="c.player_id ? players.find((p) => p.id === c.player_id) || jerseyPlayer(c) : jerseyPlayer({ special: { title: c.title } })"
          :rarity="3" small :special="{ theme: 'diamante', name: c.label || 'Extra', title: c.title, image_url: c.image_url }" />
        <span v-if="!c.image_url" class="small muted">Senza immagine non esce</span>
      </div>
      <div class="grow fields">
        <input v-model="c.title" maxlength="40" placeholder="Nome" @change="save(c)" />
        <input v-model="c.label" maxlength="30" placeholder="Scritta piccola (es. Extra)" @change="save(c)" />
        <select v-model="c.player_id" @change="save(c)">
          <option :value="null">Nessun giocatore (carta generica)</option>
          <option v-for="p in players" :key="p.id" :value="p.id">{{ p.number != null ? `${p.number} ` : '' }}{{ p.name }}</option>
        </select>
        <label class="small">Probabilità per bustina (%)
          <input v-model.number="c.pct" type="number" min="0" :max="max" step="0.01" @change="save(c)" />
        </label>
        <div class="row wrap">
          <label class="btn btn-light btn-small file">{{ c.image_url ? 'Cambia immagine' : 'Carica immagine' }}
            <input type="file" accept="image/*" @change="upload(c, $event)" />
          </label>
          <label class="small"><input v-model="c.active" type="checkbox" @change="save(c)" /> Attiva</label>
          <button class="btn-light btn-small" @click="remove(c)">Elimina</button>
        </div>
      </div>
    </div>
    <p v-if="!cards.length" class="small muted">Nessuna figurina extra.</p>
    <button class="btn-light btn-small" :disabled="cards.length >= limit" @click="add">＋ Nuova figurina extra</button>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { readImage } from '../imageFile'
import StickerCard from './StickerCard.vue'
import { jerseyPlayer } from '../themes'

defineProps({ players: { type: Array, default: () => [] } })
const cards = ref([])
const error = ref('')
const limit = ref(12)
const max = ref(20)

async function run(fn) {
  error.value = ''
  try {
    await fn()
  } catch (e) {
    error.value = e.message
  }
}
const load = () =>
  run(async () => {
    const res = await api('/admin/extras')
    cards.value = res.extras.filter((c) => c.kind !== 'icon')
    limit.value = res.max
    max.value = res.max_pct
  })
const add = () =>
  run(async () => {
    const { extra } = await api('/admin/extras', { method: 'POST', body: { title: 'Nuova extra', label: 'Extra' } })
    cards.value.push(extra)
  })
const save = (c) =>
  run(async () => {
    Object.assign(c, (await api(`/admin/extras/${c.id}`, { method: 'PUT', body: { title: c.title, label: c.label, pct: c.pct, active: c.active, player_id: c.player_id } })).extra)
  }).then(load)
const upload = (c, event) =>
  run(async () => {
    const image = await readImage(event.target.files[0], { max: 900, png: true })
    Object.assign(c, (await api(`/admin/extras/${c.id}/image`, { method: 'POST', body: { image } })).extra)
  }).finally(() => (event.target.value = ''))
const remove = (c) => {
  if (!confirm(`Eliminare «${c.title}»? Sparisce anche dagli album di chi l'ha trovata.`)) return
  return run(async () => {
    await api(`/admin/extras/${c.id}`, { method: 'DELETE' })
    cards.value = cards.value.filter((x) => x.id !== c.id)
  })
}

onMounted(load)
</script>

<style scoped>
.extra { display: flex; gap: 12px; padding: 12px 0; border-top: 1px solid var(--line); margin-top: 10px; }
.prev { width: 104px; flex: none; display: flex; flex-direction: column; gap: 4px; text-align: center; }
.fields { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.file input { display: none; }
</style>
