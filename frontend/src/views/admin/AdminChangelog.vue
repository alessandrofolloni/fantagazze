<template>
  <div class="page">
    <AdminNav />
    <p class="small muted">Cosa è cambiato da un rilascio all'altro. Versione attuale: <b>{{ LATEST }}</b>.</p>
    <article v-for="(r, i) in RELEASES" :key="r.version" class="card release" :class="{ latest: i === 0 }">
      <header class="row between">
        <div>
          <span class="ver">v{{ r.version }}</span>
          <span v-if="i === 0" class="badge open">ultima</span>
        </div>
        <span class="small muted">{{ day(r.date) }}</span>
      </header>
      <h2>{{ r.title }}</h2>
      <div v-for="it in r.items" :key="it.title" class="item">
        <span class="ico" aria-hidden="true">{{ it.icon }}</span>
        <div>
          <b>{{ it.title }}</b>
          <p class="small">{{ it.text }}</p>
        </div>
      </div>
    </article>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { LATEST, markRead, RELEASES } from '../../changelog'
import AdminNav from '../../components/AdminNav.vue'

const day = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString('it-IT', { day: 'numeric', month: 'long', year: 'numeric' })
onMounted(markRead)
</script>

<style scoped>
.release.latest { border-color: var(--yellow); }
.ver { font-weight: 800; font-size: 1.1rem; margin-right: 6px; }
.release h2 { margin: 6px 0 10px; }
.item { display: flex; gap: 10px; padding: 8px 0; border-top: 1px solid var(--line); }
.item .ico { font-size: 1.3rem; line-height: 1.4; }
.item p { margin: 2px 0 0; color: var(--muted); line-height: 1.45; }
</style>
