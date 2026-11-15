<template>
  <!-- la moneta dei punti: l'immagine scelta dall'admin, se c'è -->
  <img v-if="url" :src="url" alt="" class="coin" draggable="false" />
</template>

<script setup>
import { computed } from 'vue'
import { store } from '../api'

const url = computed(() => store.rules?.currency?.coin_url || null)
</script>

<style scoped>
.coin { width: 1.25em; height: 1.25em; border-radius: 50%; vertical-align: -0.28em; margin-right: 0.25em; object-fit: cover; box-shadow: 0 0 0 1.5px rgb(0 0 0 / 0.25); }
</style>
