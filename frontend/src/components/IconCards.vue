<template>
  <!-- Carte Icon (le leggende): l'admin carica solo l'avatar e scrive il nome, la carta si crea da sola con i colori Icon -->
  <div class="card">
    <b>👑 Carte Icon</b>
    <p class="small muted">Le leggende, non per forza giocatori di oggi. Carichi l'<b>avatar</b> (meglio con sfondo verde o a tinta unita:
      si toglie da solo) e scrivi il <b>nome</b>: la carta si crea da sola, con i colori Icon e l'avatar in <b>bianco e nero</b>.
      La maglia che c'è nell'avatar resta quella. Escono <b>in più</b> nelle bustine normali con la probabilità che scegli, al massimo una per bustina.</p>
    <div v-if="error" class="error">{{ error }}</div>

    <form class="new" @submit.prevent="create">
      <div class="newrow">
        <div class="fields grow">
          <input v-model="name" maxlength="40" placeholder="Nome (es. Marco Rossi)" required />
          <label class="btn btn-light btn-small file">{{ file ? `🖼️ ${file.name.slice(0, 18)}` : '🖼️ Scegli l\'avatar' }}
            <input type="file" accept="image/*" @change="pick($event)" />
          </label>
          <label class="small">Probabilità per bustina (%)
            <input v-model.number="pct" type="number" min="0" :max="max" step="0.01" />
          </label>
        </div>
        <!-- anteprima dal vivo (il bianco e nero e lo sfondo tolto li fa poi il server) -->
        <div class="prev">
          <StickerCard :player="{ name: name || 'Nome', number: null, role: '' }" :rarity="3" small
            :special="{ theme: 'icon', name: 'ICON', title: name || 'Nome', image_url: localUrl }" />
          <span class="small muted">Anteprima</span>
        </div>
      </div>
      <button class="btn-yellow" :disabled="busy || !name.trim() || !file || cards.length >= limit">＋ Crea la carta Icon</button>
    </form>

    <div v-for="c in cards" :key="c.id" class="icon-row">
      <!-- anteprima: la carta com'è davvero (si aggiorna mentre scrivi) -->
      <div class="prev">
        <StickerCard :player="{ name: c.title, number: null, role: '' }" :rarity="3" small
          :special="{ theme: 'icon', name: 'ICON', title: c.title, image_url: c.image_url }" />
        <span v-if="!c.image_url" class="small muted">Senza avatar non esce</span>
      </div>
      <div class="grow fields">
        <input v-model="c.title" maxlength="40" placeholder="Nome" @change="save(c)" />
        <label class="small">Probabilità per bustina (%)
          <input v-model.number="c.pct" type="number" min="0" :max="max" step="0.01" @change="save(c)" />
        </label>
        <div class="row wrap">
          <label class="btn btn-light btn-small file">{{ c.image_url ? 'Cambia avatar' : 'Carica avatar' }}
            <input type="file" accept="image/*" @change="upload(c, $event)" />
          </label>
          <label class="small"><input v-model="c.active" type="checkbox" @change="save(c)" /> Attiva</label>
          <button class="btn-light btn-small" @click="remove(c)">Elimina</button>
        </div>
      </div>
    </div>
    <p v-if="!cards.length" class="small muted">Nessuna carta Icon.</p>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { readImage } from '../imageFile'
import StickerCard from './StickerCard.vue'

const cards = ref([])
const error = ref('')
const limit = ref(12)
const max = ref(20)
const name = ref('')
const file = ref(null)
const pct = ref(0.3)
const busy = ref(false)
const localUrl = ref(null)
function pick(event) {
  file.value = event.target.files[0] || null
  if (localUrl.value) URL.revokeObjectURL(localUrl.value)
  localUrl.value = file.value ? URL.createObjectURL(file.value) : null
}

async function run(fn) {
  error.value = ''
  busy.value = true
  try {
    await fn()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
const load = () =>
  run(async () => {
    const res = await api('/admin/extras')
    cards.value = res.extras.filter((c) => c.kind === 'icon')
    limit.value = res.max_icons
    max.value = res.max_pct
  })
const create = () =>
  run(async () => {
    const image = await readImage(file.value, { max: 1200, png: true })
    const { extra } = await api('/admin/extras', { method: 'POST', body: { kind: 'icon', title: name.value, pct: pct.value } })
    try {
      Object.assign(extra, (await api(`/admin/extras/${extra.id}/image`, { method: 'POST', body: { image } })).extra)
    } catch (e) {
      await api(`/admin/extras/${extra.id}`, { method: 'DELETE' }) // niente carta a metà: senza avatar non esisterebbe
      throw e
    }
    cards.value.push(extra)
    name.value = ''
    file.value = null
    localUrl.value = null
    pct.value = 0.3
  })
const save = (c) =>
  run(async () => {
    Object.assign(c, (await api(`/admin/extras/${c.id}`, { method: 'PUT', body: { title: c.title, pct: c.pct, active: c.active } })).extra)
  }).then(load)
const upload = (c, event) =>
  run(async () => {
    const image = await readImage(event.target.files[0], { max: 1200, png: true })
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
.new { display: flex; flex-direction: column; gap: 8px; margin: 10px 0 14px; padding: 12px; border-radius: 12px; background: var(--bg); }
.icon-row { display: flex; gap: 12px; padding: 12px 0; border-top: 1px solid var(--line); }
.prev { width: 104px; flex: none; display: flex; flex-direction: column; gap: 4px; text-align: center; }
.newrow { display: flex; gap: 12px; align-items: flex-start; }
.new .prev { width: 96px; }
.prev :deep(.who) { filter: grayscale(1) contrast(1.1) sepia(0.12); }
.fields { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.file input { display: none; }
</style>
