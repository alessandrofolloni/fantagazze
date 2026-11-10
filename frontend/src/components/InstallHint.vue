<template>
  <div v-if="show" class="card hint">
    <div class="row between">
      <strong>Installa l'app</strong>
      <button class="btn-light btn-small" @click="dismiss">Chiudi</button>
    </div>
    <p v-if="isIOS" class="small">
      Su iPhone: apri questa pagina con Safari, tocca <b>Condividi</b> (il quadrato con la freccia) e poi
      <b>Aggiungi alla schermata Home</b>.
    </p>
    <template v-else>
      <p class="small">Aggiungila alla schermata Home: si apre come un'app normale.</p>
      <button v-if="promptEvent" class="btn-yellow btn-small" @click="install">Installa</button>
      <p v-else class="small">Su Android: menu ⋮ di Chrome → <b>Installa app</b> (o "Aggiungi a schermata Home").</p>
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'

const KEY = 'fv_install_hint_dismissed'
const show = ref(false)
const promptEvent = ref(null)
const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent)

onMounted(() => {
  const standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone
  let dismissed = false
  try {
    dismissed = localStorage.getItem(KEY) === '1'
  } catch {
    /* ignora */
  }
  show.value = !standalone && !dismissed
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault()
    promptEvent.value = e
  })
})

function dismiss() {
  show.value = false
  try {
    localStorage.setItem(KEY, '1')
  } catch {
    /* ignora */
  }
}

async function install() {
  promptEvent.value.prompt()
  await promptEvent.value.userChoice
  promptEvent.value = null
  dismiss()
}
</script>

<style scoped>
.hint { border-color: var(--yellow); }
.hint p { margin: 8px 0 0; }
</style>
