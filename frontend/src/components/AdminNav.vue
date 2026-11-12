<template>
  <div>
    <h1>Admin</h1>
    <nav class="tabs">
      <router-link to="/admin/partite">Partite</router-link>
      <router-link to="/admin/giocatori">Giocatori</router-link>
      <router-link to="/admin/avversari">Avversari</router-link>
      <router-link to="/admin/utenti">Utenti</router-link>
      <router-link to="/admin/espansioni">Espansioni</router-link>
      <router-link to="/admin/funzioni">Funzioni</router-link>
      <router-link to="/admin/novita">Novità<span v-if="unread" class="dot" /></router-link>
    </nav>
  </div>
</template>

<script setup>
import { hasUnread } from '../changelog'

const unread = hasUnread()
</script>

<style scoped>
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: var(--red); margin-left: 5px; vertical-align: middle; }
</style>
