<template>
  <!-- Apertura a tutto schermo: la bustina si carica di luce, esplode, le figurine escono a ventaglio
       e si girano una alla volta (le più rare per ultime, con lampo e coriandoli per oro e platino). -->
  <div class="opener" :class="`stage-${stage}`">
    <div class="rays" :class="raysClass" aria-hidden="true" />

    <!-- bustina -->
    <div v-if="stage === 'charge' || stage === 'burst'" class="pack-stage">
      <div class="pack-holder" :class="stage">
        <PackArt :subtitle="pack.expansion_id ? 'Edizione limitata' : `${size} figurine`" :theme="theme" />
        <div class="crack" />
      </div>
      <div v-if="stage === 'burst'" class="flash" />
    </div>

    <!-- figurine: tocca per girarle -->
    <div v-else-if="stage === 'reveal'" class="reveal" @click="advance">
      <div class="deck">
        <div v-for="(c, i) in cards" :key="i" class="slot"
          :class="{ flipped: i < shown, current: i === shown - 1, gone: i < shown - 1, waiting: i >= shown }"
          :style="{ zIndex: 100 - i, '--fan': `${(i - shown) * 4}deg`, '--delay': `${i * 70}ms` }">
          <div class="flipper">
            <div class="back" :class="`aura${c.rarity}`"><img src="/brand/logo-tondo.png" alt="" /></div>
            <div class="front"><StickerCard :player="playerOf(c)" :rarity="c.rarity" :is-new="c.new" :special="c.special" /></div>
          </div>
        </div>
      </div>
      <div v-if="current && current.rarity >= 2" :key="`fx${shown}`" class="fx" :class="`fx${current.rarity}`">
        <i v-for="n in 26" :key="n" class="confetto" :style="confetto(n)" />
      </div>
      <p class="label">
        <template v-if="current"><b :class="`t${current.rarity}`">{{ current.special ? specialLabel(current.special) : RARITY[current.rarity] }}</b>{{ current.new ? ' · nuova!' : ' · doppione' }}</template>
      </p>
      <p class="hint">{{ shown < cards.length ? `Tocca per la prossima · ${shown}/${cards.length}` : 'Tocca per vederle tutte' }}</p>
    </div>

    <!-- riepilogo -->
    <div v-else-if="stage === 'done'" class="done">
      <h2>La tua bustina</h2>
      <div class="grid" :style="{ gridTemplateColumns: `repeat(${Math.min(3, cards.length)}, minmax(0, 1fr))`, maxWidth: cards.length < 3 ? '360px' : '' }">
        <div v-for="(c, i) in cards" :key="i" class="pop" :style="{ animationDelay: `${i * 90}ms` }">
          <StickerCard :player="playerOf(c)" :rarity="c.rarity" :is-new="c.new" :special="c.special" small />
        </div>
      </div>
      <p class="sum">{{ newCount }} {{ newCount === 1 ? 'nuova' : 'nuove' }} · {{ cards.length - newCount }} {{ cards.length - newCount === 1 ? 'doppione' : 'doppioni' }}</p>
      <button v-if="more" class="btn-block btn-yellow big" @click="$emit('again')">Apri la prossima ({{ more }})</button>
      <button class="btn-block btn-light" style="margin-top: 10px" @click="$emit('close')">{{ more ? 'Più tardi' : 'Fatto' }}</button>
    </div>

    <!-- walkout: carta rara in arrivo. Buio, raggi, tre indizi veloci, il nome, poi l'impatto e la carta si gira -->
    <div v-if="walk" class="walkout" :class="[`w-${walk.tone}`, `p-${walk.phase}`]" role="presentation" @click.stop="skipWalk">
      <div class="beams" aria-hidden="true"><i v-for="n in 10" :key="n" :style="{ '--i': n }" /></div>
      <div v-if="walk.phase === 'clue'" :key="`c${walk.i}`" class="clue">{{ walk.text }}</div>
      <div v-if="walk.phase === 'name' || walk.phase === 'slam'" class="wname" :class="{ slam: walk.phase === 'slam' }">{{ walk.name }}</div>
      <div v-if="walk.phase === 'slam'" class="shock" aria-hidden="true" />
      <p class="skip">Tocca per saltare</p>
    </div>

    <div v-if="error" class="err">{{ error }} <button class="btn-light btn-small" @click="$emit('close')">Chiudi</button></div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api, ROLES } from '../api'
import PackArt from './PackArt.vue'
import StickerCard from './StickerCard.vue'
import { jerseyPlayer, specialLabel } from '../themes'

const props = defineProps({ pack: Object, players: Array, more: Number, size: { type: Number, default: 5 },
  theme: { type: String, default: '' } })
const emit = defineEmits(['opened', 'close', 'again'])
const RARITY = ['Bronzo', 'Argento', 'Oro', 'Platino']
const stage = ref('charge')
const cards = ref([])
const shown = ref(0)
const error = ref('')
const byId = computed(() => Object.fromEntries((props.players || []).map((p) => [p.id, p])))
const playerOf = (c) => (c.jersey || (c.extra && !c.player_id) ? jerseyPlayer(c) : byId.value[c.player_id] || { name: '?', number: null })
const current = computed(() => (shown.value ? cards.value[shown.value - 1] : null))
const newCount = computed(() => cards.value.filter((c) => c.new).length)
// i raggi dietro prendono il colore della figurina più rara della bustina: un indizio, non la sorpresa
const best = computed(() => Math.max(0, ...cards.value.map((c) => c.rarity)))
const raysClass = computed(() => (stage.value === 'reveal' && current.value ? `g${current.value.rarity}` : stage.value === 'charge' ? 'g0' : `g${best.value}`))
const wait = (ms) => new Promise((r) => setTimeout(r, ms))

// ---- walkout: la carta rara (platino, speciale, maglia, extra) si annuncia prima di girarsi ----
const reduceMotion = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
const walk = ref(null)
const walked = new Set()
let skipWalkNow = null
// una carta «pull»: platino, o una speciale uscita da una bustina normale (una bustina speciale ne ha sempre una:
// lì lo fa solo la prima volta che la trovi)
const isPull = (c) => !!c && (c.jersey || c.extra || (c.special && (!props.pack.expansion_id || c.new)) || (c.rarity >= 3 && !c.special))
const toneOf = (c) => (c.special?.theme === 'icon' ? 'icon' : c.special?.theme === 'totw' ? 'totw' : c.jersey || c.special?.theme === 'diamante' || c.extra ? 'diamond' : c.special ? 'special' : 'platinum')
const wpause = (ms) => Promise.race([wait(ms), new Promise((r) => (skipWalkNow = r))])
function skipWalk() {
  skipWalkNow?.()
  skipWalkNow = null
  walk.value = { ...(walk.value || {}), skipped: true }
}
async function walkout(card) {
  const player = playerOf(card)
  const clues = [
    card.special ? (card.special.theme === 'totw' ? 'TEAM OF THE WEEK' : specialLabel(card.special).toUpperCase()) : 'PLATINO',
    card.special?.theme === 'icon' ? 'LEGGENDA' : ROLES[player.role]?.toUpperCase() || (card.jersey ? 'MAGLIA DA GIOCO' : ''),
    player.number != null ? `N° ${player.number}` : '',
  ].filter(Boolean)
  const w = { tone: toneOf(card), phase: 'dark', i: 0, text: '', name: card.special?.title && !card.player_id ? card.special.title : player.name, skipped: false }
  walk.value = w
  await wpause(500)
  for (let i = 0; i < clues.length && !walk.value?.skipped; i++) {
    walk.value = { ...walk.value, phase: 'clue', i, text: clues[i] }
    await wpause(520)
  }
  if (!walk.value?.skipped) {
    walk.value = { ...walk.value, phase: 'name' }
    await wpause(800)
  }
  if (!walk.value?.skipped) {
    walk.value = { ...walk.value, phase: 'slam' }
    await wpause(650)
  }
  walk.value = null
}

const COLORS = ['#ffd54a', '#ffffff', '#9fe6ff', '#ff9ad5', '#d9a845']
function confetto(n) {
  const angle = (n / 26) * Math.PI * 2
  const dist = 120 + ((n * 37) % 90)
  return { '--x': `${Math.cos(angle) * dist}px`, '--y': `${Math.sin(angle) * dist}px`, background: COLORS[n % COLORS.length],
    animationDelay: `${(n % 5) * 30}ms` }
}

onMounted(async () => {
  document.body.classList.add('no-scroll')
  try {
    // la bustina si carica mentre il server la apre
    const [data] = await Promise.all([api(`/stickers/packs/${props.pack.id}/open`, { method: 'POST' }), wait(1300)])
    cards.value = data.cards
    emit('opened', data.album)
    stage.value = 'burst'
    await wait(650)
    stage.value = 'reveal'
    await wait(350)
    await advance()
  } catch (e) {
    error.value = e.message
  }
})
onUnmounted(() => document.body.classList.remove('no-scroll'))

async function advance() {
  if (walk.value) return
  if (shown.value >= cards.value.length) {
    stage.value = 'done'
    return
  }
  const c = cards.value[shown.value]
  if (!reduceMotion && isPull(c) && !walked.has(shown.value)) {
    walked.add(shown.value)
    await walkout(c)
  }
  shown.value++
}
</script>

<style scoped>
.opener {
  position: fixed; inset: 0; z-index: 80; display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: calc(16px + env(safe-area-inset-top)) 16px calc(16px + env(safe-area-inset-bottom));
  background: radial-gradient(circle at 50% 42%, #3a1420, #12070b 70%); overflow: hidden; color: #fff;
}
/* raggi di luce che girano dietro */
.rays {
  --c: rgb(255 213 74 / 0.22);
  position: absolute; left: 50%; top: 45%; width: 180vmax; height: 180vmax; margin: -90vmax 0 0 -90vmax; pointer-events: none;
  background: repeating-conic-gradient(from 0deg, var(--c) 0 6deg, transparent 6deg 18deg);
  mask: radial-gradient(circle, #000 0, transparent 55%); -webkit-mask: radial-gradient(circle, #000 0, transparent 55%);
  animation: spin 18s linear infinite; transition: opacity 0.4s;
}
.rays.g1 { --c: rgb(235 240 245 / 0.25); }
.rays.g2 { --c: rgb(255 200 40 / 0.35); animation-duration: 10s; }
.rays.g3 { --c: rgb(160 225 255 / 0.4); animation-duration: 6s; }
.stage-done .rays { opacity: 0.35; }

.pack-stage { position: relative; width: min(62vw, 280px); }
.pack-holder { position: relative; }
.pack-holder.charge { animation: charge 1.3s ease-in forwards; }
.pack-holder.charge::after { content: ''; position: absolute; inset: -10%; border-radius: 50%; background: radial-gradient(circle, rgb(255 230 140 / 0.7), transparent 60%); animation: build 1.3s ease-in forwards; pointer-events: none; }
.pack-holder.burst { animation: explode 0.65s ease-out forwards; }
.crack { position: absolute; left: 0; right: 0; top: 45%; height: 4px; background: #fff; box-shadow: 0 0 18px 6px #fff8d0; transform: scaleX(0); opacity: 0; }
.charge .crack { animation: crack 1.3s ease-in forwards; }
.flash { position: fixed; inset: 0; background: #fff; animation: flash 0.65s ease-out forwards; pointer-events: none; }

.reveal { position: relative; width: 100%; display: flex; flex-direction: column; align-items: center; cursor: pointer; }
.deck { position: relative; width: min(66vw, 280px); aspect-ratio: 3 / 4.45; }
.slot { position: absolute; inset: 0; transition: transform 0.55s cubic-bezier(0.2, 0.9, 0.3, 1.2), opacity 0.45s; perspective: 1200px;
  animation: rise 0.6s var(--delay) cubic-bezier(0.2, 0.9, 0.3, 1.2) backwards; }
.slot.waiting { transform: rotate(var(--fan)) translateY(6px); }
.slot.gone { transform: translateX(-140%) rotate(-18deg) scale(0.8); opacity: 0; }
.flipper { position: absolute; inset: 0; transform-style: preserve-3d; transition: transform 0.7s cubic-bezier(0.3, 1.5, 0.5, 1); }
.flipped .flipper { transform: rotateY(180deg); }
.back, .front { position: absolute; inset: 0; backface-visibility: hidden; -webkit-backface-visibility: hidden; }
.back { border-radius: 12px; border: 5px solid #e9c75e; display: grid; place-items: center;
  background: repeating-linear-gradient(45deg, #7a1f2b 0 12px, #8d2634 12px 24px); }
.back img { width: 46%; border-radius: 50%; box-shadow: 0 0 0 3px #1b1b1b; }
/* prima di girarla, il retro "vibra" con il colore della sua rarità */
.aura1 { box-shadow: 0 0 18px rgb(240 245 250 / 0.6); }
.aura2 { box-shadow: 0 0 24px rgb(255 200 40 / 0.8); animation: thrum 0.9s ease-in-out infinite; }
.aura3 { box-shadow: 0 0 30px rgb(160 225 255 / 0.95); animation: thrum 0.6s ease-in-out infinite; }
.front { transform: rotateY(180deg); }
.current .front { animation: land 0.6s 0.4s ease-out; }
.fx { position: absolute; left: 50%; top: 42%; width: 0; height: 0; pointer-events: none; z-index: 200; }
.fx::before { content: ''; position: absolute; width: 520px; height: 520px; margin: -260px; border-radius: 50%;
  background: radial-gradient(circle, rgb(255 230 140 / 0.85), transparent 60%); animation: boom 1s 0.35s ease-out both; }
.fx3::before { background: radial-gradient(circle, rgb(200 240 255 / 0.95), rgb(255 170 230 / 0.4) 40%, transparent 62%); }
.confetto { position: absolute; width: 8px; height: 12px; border-radius: 2px; opacity: 0; animation: confetti 1.3s 0.4s ease-out forwards; }
.label { margin: 22px 0 2px; font-size: 1.15rem; min-height: 1.6em; text-align: center; }
.label b { text-transform: uppercase; letter-spacing: 0.08em; }
.t0 { color: #d59a62; } .t1 { color: #e8edf2; } .t2 { color: #ffd54a; text-shadow: 0 0 10px rgb(255 200 40 / 0.7); } .t3 { color: #bff0ff; text-shadow: 0 0 12px rgb(160 225 255 / 0.9); }
.hint { color: #d7c4ae; font-weight: 600; margin: 0; }

.done { position: relative; width: min(94vw, 480px); max-height: 100%; overflow-y: auto; text-align: center; }
.done h2 { color: #fff; margin: 0 0 12px; }
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 0 auto; }
.pop { animation: pop 0.45s cubic-bezier(0.2, 0.9, 0.3, 1.4) backwards; }
.sum { color: #d7c4ae; margin: 12px 0; }
.big { padding: 14px; font-size: 1.05rem; }
.err { position: absolute; left: 16px; right: 16px; bottom: calc(24px + env(safe-area-inset-bottom)); background: #b3261e; padding: 12px; border-radius: 12px; display: flex; gap: 10px; align-items: center; justify-content: space-between; }

/* walkout */
.walkout { position: fixed; inset: 0; z-index: 300; display: grid; place-items: center; overflow: hidden; cursor: pointer;
  --a: #ffd54a; --b: #fff; background: #000; animation: wdark 0.35s ease-out; }
.walkout.w-platinum { --a: #9fe6ff; --b: #ffc6f0; }
.walkout.w-totw { --a: #ffffff; --b: #d9a845; }
.walkout.w-diamond { --a: #7fd8ff; --b: #ffffff; }
.walkout.w-special { --a: #ffd54a; --b: #ff9ad5; }
.walkout.w-icon { --a: #f3d98a; --b: #ffffff; }
.beams { position: absolute; inset: 0; pointer-events: none; }
.beams i { position: absolute; top: -10%; bottom: -10%; width: 7vw; left: calc((var(--i) - 1) * 11vw); transform: skewX(-12deg) scaleY(0);
  background: linear-gradient(to bottom, transparent, var(--a), transparent); opacity: 0.55; filter: blur(2px);
  animation: beam 0.8s calc(var(--i) * 45ms) ease-out forwards; }
.p-clue .beams i, .p-name .beams i, .p-slam .beams i { animation: beam 0.8s calc(var(--i) * 45ms) ease-out forwards, sway 1.6s calc(var(--i) * 80ms) ease-in-out infinite alternate; }
.clue { position: relative; max-width: 94vw; font-size: clamp(1.3rem, 7vw, 3rem); font-weight: 900; letter-spacing: 0.1em; text-align: center; padding: 0 8px; overflow-wrap: anywhere;
  color: #fff; text-shadow: 0 0 18px var(--a), 0 0 42px var(--a), 0 0 80px var(--b); animation: clue 0.62s cubic-bezier(0.2, 0.9, 0.3, 1.2) both; }
.wname { position: relative; max-width: 94vw; font-size: clamp(1.7rem, 9vw, 3.8rem); overflow-wrap: anywhere; font-weight: 900; text-transform: uppercase; text-align: center; padding: 0 12px;
  letter-spacing: 0.04em; color: #fff; text-shadow: 0 0 20px var(--a), 0 0 60px var(--a), 0 4px 0 rgb(0 0 0 / 0.5);
  animation: wname 0.55s cubic-bezier(0.2, 0.9, 0.3, 1.2) both; }
.wname.slam { animation: slam 0.5s cubic-bezier(0.2, 0.9, 0.3, 1.2) both; }
.shock { position: absolute; left: 50%; top: 50%; width: 30vmin; height: 30vmin; margin: -15vmin 0 0 -15vmin; border-radius: 50%;
  border: 6px solid var(--a); box-shadow: 0 0 40px var(--a), inset 0 0 40px var(--b); animation: shock 0.75s ease-out forwards; }
.p-slam { animation: wflash 0.75s ease-out; }
.skip { position: absolute; bottom: calc(18px + env(safe-area-inset-bottom)); left: 0; right: 0; text-align: center; margin: 0;
  font-size: 0.75rem; color: rgb(255 255 255 / 0.55); letter-spacing: 0.08em; }
@keyframes wdark { from { background: #fff; } to { background: #000; } }
@keyframes beam { to { transform: skewX(-12deg) scaleY(1); } }
@keyframes sway { to { opacity: 0.2; transform: skewX(-12deg) scaleY(1) translateX(2vw); } }
@keyframes clue { 0% { transform: scale(2.4); opacity: 0; filter: blur(8px); letter-spacing: 0.4em; } 45% { opacity: 1; filter: blur(0); } 100% { transform: scale(1); letter-spacing: 0.1em; } }
@keyframes wname { from { transform: translateY(24px) scale(0.6); opacity: 0; } }
@keyframes slam { 0% { transform: scale(1); } 35% { transform: scale(1.35); filter: brightness(2.5); } 100% { transform: scale(1); } }
@keyframes shock { from { transform: scale(0.2); opacity: 1; } to { transform: scale(7); opacity: 0; } }
@keyframes wflash { 0% { background: #fff; } 100% { background: #000; } }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes charge { 0% { transform: scale(1); } 60% { transform: scale(1.04) rotate(-2deg); } 75% { transform: scale(1.06) rotate(3deg); } 88% { transform: scale(1.08) rotate(-4deg); } 100% { transform: scale(1.1) rotate(0); } }
@keyframes build { from { opacity: 0; transform: scale(0.6); } to { opacity: 1; transform: scale(1.2); } }
@keyframes crack { 0%, 55% { opacity: 0; transform: scaleX(0); } 100% { opacity: 1; transform: scaleX(1); } }
@keyframes explode { 0% { transform: scale(1.1); opacity: 1; filter: brightness(2); } 100% { transform: scale(1.8); opacity: 0; filter: brightness(4) blur(6px); } }
@keyframes flash { 0% { opacity: 0.95; } 100% { opacity: 0; } }
@keyframes rise { from { transform: translateY(70vh) rotate(var(--fan)) scale(0.6); opacity: 0; } }
@keyframes land { 50% { transform: rotateY(180deg) scale(1.08); } }
@keyframes thrum { 50% { transform: scale(1.015); filter: brightness(1.15); } }
@keyframes boom { from { transform: scale(0.2); opacity: 1; } to { transform: scale(1.4); opacity: 0; } }
@keyframes confetti { 0% { opacity: 1; transform: translate(0, 0) rotate(0); } 100% { opacity: 0; transform: translate(var(--x), calc(var(--y) + 140px)) rotate(540deg); } }
@keyframes pop { from { transform: scale(0.4) translateY(30px); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .rays, .slot, .flipper, .pack-holder, .fx::before, .confetto { animation: none !important; transition: none !important; } }
</style>
