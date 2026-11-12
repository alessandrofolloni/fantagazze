<template>
  <!-- schede di una sezione (Fanta: giocate, classifica, obiettivi · Figurine: album, bustine, scambi) -->
  <nav class="tabs section-tabs">
    <router-link v-for="t in items" :key="t.to" :to="t.to" replace>
      {{ t.label }}<span v-if="t.badge" class="count">{{ t.badge }}</span>
    </router-link>
  </nav>
</template>

<script setup>
defineProps({ items: { type: Array, required: true } })
</script>

<style scoped>
.section-tabs { margin-bottom: 12px; }
.section-tabs a.router-link-active { background: var(--navy); color: #fff; border-color: var(--navy); }
.count { margin-left: 5px; background: var(--red); color: #fff; border-radius: 999px; padding: 0 6px; font-size: 0.72rem; }
</style>
