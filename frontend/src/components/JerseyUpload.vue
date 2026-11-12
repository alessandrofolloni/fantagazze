<template>
  <!-- Foto delle maglie da gioco: diventano le figurine diamante, rarissime nelle bustine -->
  <div class="card">
    <b>💎 Maglie per le figurine diamante</b>
    <p class="small muted">Carica la foto della maglia di casa e di quella da trasferta. Lo sfondo verde o a tinta unita si toglie
      da solo (se la maglia è verde, usa uno sfondo magenta); va bene anche un PNG già trasparente. Finché non c'è la foto,
      quella maglia non esce nelle bustine.</p>
    <div v-if="error" class="error">{{ error }}</div>
    <div class="jerseys">
      <div v-for="(j, kind) in jerseys" :key="kind" class="jersey">
        <div class="pic">
          <img v-if="j.image_url" :src="j.image_url" :alt="j.title" />
          <span v-else class="muted small">Nessuna foto</span>
        </div>
        <b class="small">{{ j.title }}</b>
        <label class="btn btn-light btn-small file">{{ j.image_url ? 'Cambia' : 'Carica' }}
          <input type="file" accept="image/*" @change="upload(kind, $event)" />
        </label>
        <button v-if="j.image_url" class="btn-light btn-small" @click="remove(kind)">Togli</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { readImage } from '../imageFile'

const jerseys = ref({})
const error = ref('')

async function upload(kind, event) {
  error.value = ''
  try {
    const image = await readImage(event.target.files[0], { max: 900, png: true })
    jerseys.value = (await api(`/admin/jerseys/${kind}`, { method: 'POST', body: { image } })).jerseys
  } catch (e) {
    error.value = e.message
  } finally {
    event.target.value = ''
  }
}

async function remove(kind) {
  jerseys.value = (await api(`/admin/jerseys/${kind}`, { method: 'DELETE' })).jerseys
}

onMounted(async () => {
  try {
    jerseys.value = (await api('/admin/jerseys')).jerseys
  } catch (e) {
    error.value = e.message
  }
})
</script>

<style scoped>
.jerseys { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 10px; }
.jersey { display: flex; flex-direction: column; align-items: center; gap: 6px; }
.pic { width: 100%; aspect-ratio: 3 / 4; border-radius: 10px; background: var(--bg); display: flex; align-items: center; justify-content: center; overflow: hidden; }
.pic img { width: 100%; height: 100%; object-fit: contain; }
.file input { display: none; }
</style>
