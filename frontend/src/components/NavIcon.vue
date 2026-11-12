<template>
  <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
    stroke-linejoin="round" aria-hidden="true" v-html="PATHS[name]" />
</template>

<script setup>
// icone a linea, tutte dello stesso stile (niente emoji nella barra: sono diverse su ogni telefono)
defineProps({ name: { type: String, required: true } })

const PATHS = {
  partite: '<path d="M11.1 7.1a16.55 16.55 0 0 1 10.9 4"/><path d="M12 12a12.6 12.6 0 0 1-8.7 5"/><path d="M16.8 13.6a16.55 16.55 0 0 1-9 7.5"/><path d="M20.7 17a12.8 12.8 0 0 0-8.7-5 13.3 13.3 0 0 1 0-10"/><path d="M6.3 3.8a16.55 16.55 0 0 0 1.9 11.5"/><circle cx="12" cy="12" r="10"/>',
  fanta: '<path d="M2 9a3 3 0 0 1 0 6v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2a3 3 0 0 1 0-6V7a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/><path d="M13 5v2"/><path d="M13 17v2"/><path d="M13 11v2"/>',
  home: '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  figurine: '<rect width="13" height="17" x="3" y="4" rx="2"/><path d="M17 7.5 19.6 8a2 2 0 0 1 1.5 2.4l-2 8.6a2 2 0 0 1-2.4 1.5L16 20.3"/><circle cx="9.5" cy="10" r="2"/><path d="M6 16c.6-1.6 2-2.4 3.5-2.4S12.400 14.400 13 16"/>',
  profilo: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  squadra: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  classifica: '<path d="M6 9H4.500a2.500 2.500 0 0 1 0-5H6"/><path d="M18 9h1.500a2.500 2.500 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.660V17c0 .550-.470.980-.970 1.210C7.850 18.750 7 20.240 7 22"/><path d="M14 14.660V17c0 .550.470.980.970 1.210C16.150 18.750 17 20.240 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/>',
  scout: '<rect width="8" height="4" x="8" y="2" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="m9 14 2 2 4-4"/>',
  admin: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.900 4.900 7 7M17 17l2.100 2.100M2 12h3M19 12h3M4.900 19.100 7 17M17 7l2.100-2.100"/>',
  obiettivi: '<circle cx="12" cy="8" r="6"/><path d="M15.477 12.890 17 22l-5-3-5 3 1.523-9.110"/>',
}
</script>

<style scoped>
.nav-icon { width: 1.5rem; height: 1.5rem; display: block; }
</style>
