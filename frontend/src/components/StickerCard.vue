<template>
  <!-- Figurina stile album dei calciatori: cornice di metallo secondo la rarità (bronzo, argento, oro, platino),
       sfondo con i colori della squadra, numero grande, stemma, giocatore e fascia con il nome.
       Senza avatar: sagoma grigia. Non trovata: retro scuro con il punto di domanda. -->
  <div class="sticker" :class="[`r${rarity}`, { missing: !owned, small }]">
    <div class="frame">
      <div class="art">
        <div class="bg" />
        <img class="crest" src="/brand/logo-tondo.png" alt="" />
        <span v-if="owned && player.number != null" class="big-num">{{ player.number }}</span>
        <img v-if="owned && player.avatar_url" class="who" :src="player.avatar_url" :alt="player.name" loading="lazy" />
        <svg v-else-if="owned" viewBox="0 0 100 120" class="ghost" aria-hidden="true">
          <circle cx="50" cy="40" r="21" /><path d="M10 120 C12 84 30 72 50 72 C70 72 88 84 90 120 Z" />
        </svg>
        <span v-else class="q">?</span>
        <div v-if="owned" class="band">
          <b>{{ surname }}</b><span>{{ role }}</span>
        </div>
        <span v-if="owned && count > 1" class="dup">×{{ count }}</span>
        <span v-if="isNew" class="new">NUOVA!</span>
        <i v-if="owned && rarity === 3" class="holo" />
      </div>
      <CardFrame :rarity="rarity" />
      <i v-if="owned && rarity >= 1" class="sheen" />
      <template v-if="owned && rarity >= 2">
        <i v-for="n in rarity === 3 ? 7 : 4" :key="n" class="spark" :style="sparkStyle(n)" />
      </template>
    </div>
    <div class="ribbon">{{ RARITY[rarity] }}</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { ROLES } from '../api'
import CardFrame from './CardFrame.vue'

const props = defineProps({
  player: { type: Object, required: true },
  rarity: { type: Number, default: 0 },
  owned: { type: Boolean, default: true },
  count: { type: Number, default: 1 },
  isNew: Boolean,
  small: Boolean,
})
const RARITY = ['Bronzo', 'Argento', 'Oro', 'Platino']
const surname = computed(() => props.player.name || '')
const role = computed(() => (props.player.role === 'A' ? 'Allenatore' : ROLES[props.player.role] || ''))
// scintille in punti fissi della cornice, ognuna con il suo ritmo
const SPOTS = [[8, 10], [88, 18], [14, 62], [90, 70], [50, 4], [30, 94], [76, 92]]
const sparkStyle = (n) => {
  const [x, y] = SPOTS[(n - 1) % SPOTS.length]
  return { left: `${x}%`, top: `${y}%`, animationDelay: `${(n * 0.53) % 2.4}s` }
}
</script>

<style scoped>
.sticker { position: relative; width: 100%; user-select: none; -webkit-user-select: none; }
/* cornice: la disegna CardFrame (SVG) sopra; qui lo spazio della fascia e l'alone */
.frame {
  --glow: transparent;
  position: relative; aspect-ratio: 300 / 420; border-radius: 4.6% / 3.3%; padding: 3.4%;
  background: #2a1a10; box-shadow: 0 3px 10px rgb(0 0 0 / 0.3), 0 0 16px var(--glow);
}
.r1 .frame { padding: 4.4%; background: #4d5560; --glow: rgb(230 238 245 / 0.35); }
.r2 .frame { padding: 5.4%; background: #4a3200; --glow: rgb(255 200 40 / 0.6); animation: glow 2.6s ease-in-out infinite; }
.r3 .frame { padding: 5.4%; background: #1c1838; --glow: rgb(170 220 255 / 0.85); animation: glow 2s ease-in-out infinite; }
.art { position: relative; width: 100%; height: 100%; border-radius: 4px; overflow: hidden; background: #5a1520; }
/* pellicola olografica del platino sul giocatore */
.holo { position: absolute; inset: 0; z-index: 3; pointer-events: none; mix-blend-mode: soft-light; opacity: 0.55;
  background: linear-gradient(115deg, transparent 10%, #ff9ad5 25%, #9fe6ff 40%, #fff4b0 55%, #b9c6ff 70%, transparent 90%);
  background-size: 300% 300%; animation: holo 4.5s linear infinite; }
/* sfondo squadra: bordeaux con fasci diagonali e puntinato, come le figurine */
.bg {
  position: absolute; inset: 0;
  background:
    radial-gradient(circle at 70% 25%, rgb(255 255 255 / 0.18), transparent 45%),
    repeating-linear-gradient(115deg, rgb(255 255 255 / 0.06) 0 14px, transparent 14px 34px),
    radial-gradient(rgb(0 0 0 / 0.22) 1px, transparent 1.4px) 0 0 / 7px 7px,
    linear-gradient(160deg, #a3303f, #7a1f2b 45%, #3a0d15);
}
.r2 .bg { background:
    radial-gradient(circle at 70% 25%, rgb(255 230 140 / 0.35), transparent 50%),
    repeating-linear-gradient(115deg, rgb(255 215 0 / 0.1) 0 14px, transparent 14px 34px),
    radial-gradient(rgb(0 0 0 / 0.22) 1px, transparent 1.4px) 0 0 / 7px 7px,
    linear-gradient(160deg, #a3303f, #7a1f2b 45%, #3a0d15); }
.r3 .bg { background:
    radial-gradient(circle at 70% 25%, rgb(200 240 255 / 0.4), transparent 50%),
    repeating-linear-gradient(115deg, rgb(255 255 255 / 0.12) 0 14px, transparent 14px 34px),
    radial-gradient(rgb(0 0 0 / 0.2) 1px, transparent 1.4px) 0 0 / 7px 7px,
    linear-gradient(160deg, #5b2a6e, #7a1f2b 45%, #1d0a2a); }
.crest { position: absolute; top: 5%; right: 6%; width: 22%; border-radius: 50%; box-shadow: 0 0 0 2px #d9a845; z-index: 2; }
.big-num {
  position: absolute; top: 2%; left: 6%; z-index: 2; font-size: 2.6rem; font-weight: 900; line-height: 1;
  color: #d9a845; -webkit-text-stroke: 1.5px #2a0a10; text-shadow: 0 2px 0 #2a0a10;
}
.r3 .big-num { color: #f2fbff; -webkit-text-stroke-color: #3a2a55; text-shadow: 0 0 8px rgb(180 230 255 / 0.9); }
.who { position: absolute; left: 0; right: 0; bottom: 15%; width: 100%; height: 84%; object-fit: contain; object-position: 50% 100%; z-index: 1;
  filter: drop-shadow(0 4px 6px rgb(0 0 0 / 0.45)); }
.ghost { position: absolute; bottom: 15%; left: 15%; width: 70%; fill: #b9b2b4; opacity: 0.5; z-index: 1; }
.band {
  position: absolute; left: 6%; right: 6%; bottom: 3.5%; z-index: 3; background: #fff; border-radius: 4px;
  display: flex; flex-direction: column; align-items: center; padding: 3px 4px; box-shadow: 0 2px 4px rgb(0 0 0 / 0.3);
}
.band b { font-size: 0.85rem; font-weight: 900; text-transform: uppercase; letter-spacing: 0.02em; color: #1d1d1d;
  max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.band span { font-size: 0.58rem; color: #7a1f2b; font-weight: 700; text-transform: uppercase; }
.r2 .band { background: linear-gradient(#fff, #fff4cc); }
.r3 .band { background: linear-gradient(#fff, #e8f7ff); }
.dup { position: absolute; top: 30%; right: 5%; z-index: 4; background: rgb(0 0 0 / 0.7); color: #fff; font-size: 0.7rem; font-weight: 800; padding: 1px 7px; border-radius: 999px; }
.new { position: absolute; top: 28%; left: 5%; z-index: 4; background: #e53935; color: #fff; font-size: 0.65rem; font-weight: 900; padding: 2px 7px; border-radius: 6px; transform: rotate(-8deg); box-shadow: 0 2px 6px rgb(0 0 0 / 0.4); }
/* riflesso che passa sulla figurina (argento in su) */
.sheen { position: absolute; inset: 0; z-index: 5; pointer-events: none; mix-blend-mode: screen;
  background: linear-gradient(105deg, transparent 35%, rgb(255 255 255 / 0.55) 47%, rgb(255 255 255 / 0.1) 53%, transparent 62%);
  background-size: 260% 100%; animation: sheen 3.6s ease-in-out infinite; }
.r3 .sheen { background: linear-gradient(105deg, transparent 38%, rgb(255 200 240 / 0.35) 46%, rgb(190 240 255 / 0.45) 50%, rgb(255 250 200 / 0.35) 54%, transparent 62%); background-size: 260% 100%; animation-duration: 3s; }
/* scintille (oro e platino) */
.spark { position: absolute; z-index: 6; width: 12px; height: 12px; margin: -6px; pointer-events: none; opacity: 0;
  background: radial-gradient(circle, #fff 0 18%, transparent 20%),
    linear-gradient(#fff, #fff) center / 2px 100% no-repeat, linear-gradient(#fff, #fff) center / 100% 2px no-repeat;
  filter: drop-shadow(0 0 3px #fff); animation: twinkle 2.4s ease-in-out infinite; }
.r2 .spark { filter: drop-shadow(0 0 3px #ffd54a); }
.r3 .spark { filter: drop-shadow(0 0 4px #9fe6ff); }
.ribbon { text-align: center; margin-top: 3px; font-size: 0.62rem; font-weight: 900; text-transform: uppercase; letter-spacing: 0.1em; color: var(--muted); }
.r1 .ribbon { color: #8b939c; } .r2 .ribbon { color: #c59200; } .r3 .ribbon { color: #6aa8c8; }
/* non trovata */
.missing .frame { filter: grayscale(0.9) brightness(0.6); animation: none; box-shadow: 0 2px 6px rgb(0 0 0 / 0.2); }
.missing .art { background: #2c2f35; }
.missing .bg { opacity: 0.25; }
.q { position: absolute; inset: 0; display: grid; place-items: center; font-size: 2.6rem; font-weight: 900; color: #8a8f98; z-index: 2; }
/* piccola (album) */
.small .frame { border-radius: 4.6% / 3.3%; }
.small .big-num { font-size: 1.35rem; -webkit-text-stroke-width: 1px; }
.small .band b { font-size: 0.6rem; }
.small .band span { display: none; }
.small .q { font-size: 1.5rem; }
.small .ribbon { font-size: 0.52rem; }
.small .spark { width: 8px; height: 8px; margin: -4px; }
@keyframes holo { to { background-position: 300% 50%; } }
@keyframes glow { 50% { box-shadow: 0 3px 10px rgb(0 0 0 / 0.25), inset 0 0 0 1px rgb(255 255 255 / 0.35), 0 0 26px var(--glow); } }
@keyframes sheen { 0% { background-position: 160% 0; } 55%, 100% { background-position: -60% 0; } }
@keyframes twinkle { 0%, 100% { opacity: 0; transform: scale(0.3) rotate(0); } 15% { opacity: 1; transform: scale(1) rotate(45deg); } 30% { opacity: 0; transform: scale(0.4) rotate(90deg); } }
@media (prefers-reduced-motion: reduce) { .frame, .sheen, .spark { animation: none !important; } }
</style>
