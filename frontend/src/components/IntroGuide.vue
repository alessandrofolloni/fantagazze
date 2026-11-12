<template>
  <div class="overlay" role="dialog" aria-modal="true" aria-labelledby="intro-title">
    <div class="sheet">
      <div class="dots" aria-hidden="true">
        <span v-for="(_, i) in steps" :key="i" :class="{ on: i === step }" />
      </div>

      <div class="body">
        <div class="emoji" aria-hidden="true">{{ current.emoji }}</div>
        <h2 id="intro-title">{{ current.title }}</h2>
        <p v-for="(line, i) in current.lines" :key="i" v-html="line" />
      </div>

      <div class="row nav">
        <button v-if="step > 0" class="btn-light" @click="step--">Indietro</button>
        <button v-else class="btn-light" @click="close()">Salta</button>
        <button v-if="step < steps.length - 1" class="grow" @click="step++">Avanti</button>
        <button v-else class="grow btn-yellow" @click="close(current.to)">{{ current.cta || 'Inizia' }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { feature, store } from '../api'

const emit = defineEmits(['close'])
const router = useRouter()
const step = ref(0)

const steps = computed(() => {
  // i testi delle pagine sono HTML (grassetti): i valori scritti dall'admin vanno resi innocui
  const raw = store.rules || {}
  const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
  const r = Object.fromEntries(Object.entries(raw).map(([k, v]) => [k, typeof v === 'string' ? esc(v) : v]))
  const team = raw.team_name || 'la squadra'
  const sport = store.rules?.sport === 'football' ? '⚽' : '🏐'
  const list = [
    {
      emoji: sport,
      title: `Benvenuto nel fanta di ${team}`,
      lines: [
        `Si gioca sulle nostre partite di ${r.league_name || 'campionato'}: scommetti su quello che faranno i compagni e scala la classifica.`,
        `Parti con <b>${r.starting_points ?? 1000} punti</b>. Sono punti finti: <b>niente soldi veri</b>, mai.`,
        'In basso trovi <b>Partite</b>, <b>Fanta</b>, <b>Home</b> (il tondo al centro), <b>Figurine</b> e <b>Profilo</b>. Dalla Home arrivi a tutto il resto; il menu ☰ in alto a sinistra ha le altre voci.',
      ],
    },
    {
      emoji: '🎟️',
      title: 'Prima della partita: scommetti',
      lines: [
        'In <b>Partite</b> apri la prossima giornata: trovi scommesse sui giocatori e sul risultato. Ognuna ha una <b>quota</b>: più è difficile, più è alta. Se indovini ricevi puntata × quota, se sbagli perdi la puntata.',
        `Puntata minima ${r.min_stake ?? 10} punti. Fino all'inizio della partita puoi cambiare la puntata o cancellare la giocata da <b>Fanta → Le mie giocate</b>; poi si blocca tutto.`,
        `<b>Multipla</b>: da 2 a ${r.multiple_max_legs || 10} scommesse insieme, le quote si moltiplicano (dalla ${r.super_multiple_legs || 5}ª è una <b>super multipla</b> 🚀). Una scommessa già giocata da sola non può stare anche in una multipla.`,
        'Il <b>pronostico</b> del risultato esatto è gratis e, se indovini, prendi punti.',
      ],
    },
    {
      emoji: '📊',
      title: 'Durante e dopo: segui e incassa',
      lines: [
        'A partita in corso vedi il <b>tabellino in diretta</b> e cosa hanno giocato gli altri.',
        `A fine partita le vincite arrivano da sole, e chi ha partecipato (anche solo con il pronostico) riceve <b>${r.match_bonus ?? 100} punti di bonus</b>. Chi non gioca resta fermo.`,
        'In <b>Fanta → Classifica</b> vince chi ha più punti (contano anche quelli ancora in gioco); in <b>Obiettivi</b> sblocchi medaglie.',
        `A fine girone il <b>primo</b> vince: ${r.prize_first || 'un premio'} 🍽️. L'<b>ultimo</b>: ${(r.prize_last || 'paga pegno').toLowerCase()} 🥐. Per vincere servono almeno <b>${r.prize_min_bets || 10} giocate</b> e una giocata in <b>metà delle giornate</b>.`,
      ],
    },
  ]
  if (feature('stickers')) {
    list.splice(3, 0, {
      emoji: '🃏',
      title: 'Figurine e bustine',
      lines: [
        'Ogni tanto ricevi una <b>bustina</b> (e una in più per ogni giocata vinta): dentro ci sono le figurine dei compagni, in 4 rarità — bronzo, argento, oro, platino. Tocca <b>ℹ️ Probabilità</b> per vedere cosa può uscire.',
        'Hai la figurina di un giocatore? Le scommesse su di lui hanno la <b>quota maggiorata</b> (+5% bronzo, +10% argento, +15% oro, +25% platino). Le carte speciali, come il Team of the Week, danno <b>+5% in più</b>. Se la trovi dopo aver giocato, la quota si aggiorna da sola.',
        '<b>Doppioni</b>: scambia con un compagno (stessa rarità), oppure con 10 doppioni di una rarità prendi una figurina nuova di quella rarità. Con ♥ segni le figurine che cerchi: i compagni lo vedono negli scambi.',
      ],
    })
  }
  if (!feature('bets')) {
    // senza scommesse l'app serve a seguire la squadra: partite, risultati e statistiche
    list.splice(0, list.length, {
      emoji: '🏐',
      title: `Benvenuto nell'app delle ${team}`,
      lines: [
        `Qui segui le nostre partite di ${r.league_name || 'campionato'}: calendario, risultati e riepilogo di ogni partita.`,
        'In <b>Squadra</b> trovi la scheda di ogni giocatore, con le statistiche partita per partita.',
      ],
    })
  }
  if (store.user?.player_id) {
    list.push({
      emoji: '📈',
      title: 'Le tue statistiche',
      lines: ['L\'admin ti ha collegato al tuo giocatore: nel <b>Profilo</b> trovi <b>Le mie statistiche</b>, con totali, medie e ultime partite.'],
    })
  }
  if (store.user?.can_scout && feature('scout')) {
    list.push({
      emoji: '📋',
      title: 'Tu puoi fare lo scout',
      lines: [
        'Dal menu ☰ o dalla Home apri <b>Scout</b>. A inizio set tocchi i 6 in campo e il libero, poi per ogni azione premi <b>+1 Noi</b> o <b>+1 Loro</b> e scegli chi e come (attacco, ace, muro, errore in battuta…).',
        'I set si chiudono da soli a 25 (15 al tie-break). Segna anche i <b>cambi</b>: così l\'app impara chi gioca davvero. Se sbagli, c\'è <b>Annulla</b>.',
      ],
    })
  }
  if (store.user?.is_admin) {
    list.push({
      emoji: '🛠️',
      title: 'Sei l\'admin',
      lines: [
        'Per partire: <b>1.</b> censisci la rosa, <b>2.</b> inserisci le squadre del girone, <b>3.</b> crea la prossima partita e pubblicala.',
        'Le scommesse le genera l\'app in base a ruoli, titolari e avversario, e impara dalle partite; tu le controlli. A fine partita chiudi la giornata e i punti vengono pagati.',
        'Nel <b>Profilo</b> trovi la lista dei primi passi e cosa c\'è da fare; tutto il resto è nel menu ☰ → Admin.',
      ],
      cta: 'Censisci la rosa',
      to: '/admin/giocatori',
    })
  } else {
    list.at(-1).cta = 'Vai alle partite'
  }
  return list
})
const current = computed(() => steps.value[step.value])

function close(to) {
  emit('close')
  if (to) router.push(to)
}
</script>

<style scoped>
.overlay {
  position: fixed;
  inset: 0;
  z-index: 40;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: rgb(0 0 0 / 0.5);
}
.sheet {
  width: 100%;
  max-width: 480px;
  min-height: min(520px, 90vh);
  display: flex;
  flex-direction: column;
  background: var(--card);
  border-radius: 20px 20px 0 0;
  padding: 18px 20px calc(18px + env(safe-area-inset-bottom));
}
@media (min-width: 560px) {
  .overlay { align-items: center; }
  .sheet { border-radius: 20px; }
}
.dots { display: flex; justify-content: center; gap: 6px; margin-bottom: 10px; }
.dots span { width: 8px; height: 8px; border-radius: 50%; background: var(--line); }
.dots span.on { background: var(--navy-2); width: 20px; border-radius: 4px; }
.body { flex: 1; }
.emoji { font-size: 2.6rem; margin: 10px 0 6px; }
.body h2 { font-size: 1.3rem; margin: 0 0 12px; }
.body p { color: var(--text); line-height: 1.5; }
.nav { gap: 10px; margin-top: 16px; }
</style>
