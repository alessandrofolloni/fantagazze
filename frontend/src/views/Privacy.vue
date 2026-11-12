<template>
  <div class="privacy">
    <router-link to="/" class="back small">‹ Indietro</router-link>
    <h1>Privacy</h1>
    <p class="muted small">Versione {{ facts?.version }}. Scritta in modo semplice: se qualcosa non è chiaro, scrivici.</p>
    <div v-if="error" class="error">{{ error }}</div>

    <template v-if="facts">
      <h2>Chi gestisce l'app</h2>
      <p v-if="facts.configured">{{ facts.name }}<template v-if="facts.address">, {{ facts.address }}</template>.
        Per qualsiasi domanda sui tuoi dati: <a :href="`mailto:${facts.email}`">{{ facts.email }}</a>.</p>
      <p v-else class="warn small">Chi gestisce l'app non ha ancora scritto qui nome e contatto.</p>
      <p>Per i dati della rosa (nomi, numeri, foto dei giocatori) il titolare è la società di ogni squadra, che li inserisce e ha
        il permesso delle persone. Chi gestisce l'app li conserva e li mostra per conto della società.</p>

      <h2>Cosa raccogliamo</h2>
      <ul>
        <li>Il tuo nome, la tua email e la tua password (la password è salvata cifrata: nemmeno noi possiamo leggerla).</li>
        <li>Quello che fai nell'app: squadre in cui entri, punti, giocate, pronostici, figurine, scambi e segnalazioni.</li>
        <li>Se accendi le notifiche, un codice del tuo telefono o browser.</li>
        <li>Giorno e ora in cui hai accettato questa informativa.</li>
      </ul>
      <p>Non usiamo pubblicità, non vendiamo dati e non ti seguiamo su altri siti. I punti sono finti: non si usano soldi veri.</p>

      <h2>Perché li usiamo</h2>
      <p>Per farti usare l'app: accedere, giocare, mostrare la classifica e mandarti le notifiche che hai chiesto. Non servono per
        altro. La base è il servizio che hai chiesto registrandoti.</p>

      <h2>Chi li vede</h2>
      <ul>
        <li>Gli iscritti della tua squadra vedono il tuo nome, le tue giocate e la tua posizione in classifica.</li>
        <li>L'admin della squadra vede chi è iscritto e può cambiare il tuo ruolo.</li>
        <li>Chi gestisce l'app può vedere i dati per farla funzionare e per aiutarti se hai un problema.</li>
      </ul>

      <h2>Servizi esterni che usiamo davvero</h2>
      <ul>
        <li v-for="p in facts.processors" :key="p.name"><b>{{ p.name }}</b>: {{ p.what }}. Serve per {{ p.why }}.</li>
      </ul>

      <h2>Per quanto li teniamo</h2>
      <p>Finché hai l'account. Se lo elimini, cancelliamo subito i tuoi dati. Le copie di sicurezza del server si rinnovano e i dati
        spariscono anche da lì entro poche settimane.</p>

      <h2>I tuoi diritti</h2>
      <p>Puoi vedere i tuoi dati e scaricarli, correggerli, cancellarli e opporti al loro uso. In app trovi tutto in
        <b>Profilo → Account, password e privacy</b>: scarichi un file con i tuoi dati ed elimini l'account in autonomia.
        Per altro scrivi a {{ facts.email || "chi gestisce l'app" }}. Puoi anche fare reclamo al Garante per la protezione dei dati
        personali (garanteprivacy.it).</p>

      <h2>Minorenni</h2>
      <p>Sotto i 14 anni serve il consenso di un genitore. Un genitore può chiederci in qualsiasi momento di cancellare l'account.</p>

      <h2>Cambiamenti</h2>
      <p>Se cambiano i dati che raccogliamo o i servizi che usiamo, aggiorniamo questa pagina e ti avvisiamo nell'app.</p>
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api'

const facts = ref(null)
const error = ref('')

onMounted(async () => {
  try {
    facts.value = await api('/auth/privacy')
  } catch (e) {
    error.value = e.message
  }
})
</script>

<style scoped>
.privacy { max-width: 640px; margin: 0 auto; padding: calc(24px + env(safe-area-inset-top)) 16px 48px; line-height: 1.5; }
.back { color: var(--navy-2); font-weight: 700; }
h2 { margin-top: 22px; }
ul { padding-left: 20px; display: flex; flex-direction: column; gap: 6px; }
a { color: var(--navy-2); }
.warn { background: var(--amber-bg); padding: 10px 12px; border-radius: 10px; }
@media (prefers-color-scheme: dark) { .back, a { color: var(--yellow); } }
</style>
