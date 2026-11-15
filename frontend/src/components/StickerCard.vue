<template>
  <!-- Figurina stile album dei calciatori: cornice di metallo secondo la rarità (bronzo, argento, oro, platino),
       sfondo con i colori della squadra, numero grande, stemma, giocatore e fascia con il nome.
       Senza avatar: sagoma grigia. Non trovata: retro scuro con il punto di domanda. -->
  <div class="sticker" :class="[`r${rarity}`, { missing: !owned, small, full: fullArt }, special ? `special th-${special.theme}` : '']">
    <div class="frame">
      <div class="art">
        <div class="bg" />
        <div v-if="icon" class="icon-mark" aria-hidden="true"><b>ICON</b><i>★</i></div>
        <img class="crest" src="/brand/logo-tondo.png" alt="" />
        <span v-if="owned && player.number != null" class="big-num">{{ player.number }}</span>
        <img v-if="owned && (special?.image_url || player.avatar_url)" class="who" :src="special?.image_url || player.avatar_url" :alt="player.name" loading="lazy" />
        <svg v-else-if="owned" viewBox="0 0 100 120" class="ghost" aria-hidden="true">
          <circle cx="50" cy="40" r="21" /><path d="M10 120 C12 84 30 72 50 72 C70 72 88 84 90 120 Z" />
        </svg>
        <span v-else class="q">?</span>
        <!-- anche se non l'hai trovata, il nome c'è: così sai chi ti manca -->
        <div class="band" :class="{ unknown: !owned }">
          <b :class="{ long: nameLen > 15, xlong: nameLen > 24 }">{{ special?.title || surname }}</b>
          <span v-if="special" class="edition">{{ totw ? (small ? '★ TOTW' : '★ Team of the Week') : icon ? '★ LEGGENDA ★' : `${THEME_ICON[special.theme] || '✨'} ${special.name}` }}<i
            v-if="special.nth > 1" class="nth" :title="`Team of the Week per la ${special.nth}ª volta`">{{ special.nth }}</i></span>
          <span v-else>{{ role }}</span>
        </div>
        <!-- edizione speciale: il nome sta nella fascia in basso (niente scritte sopra il giocatore) -->
        <template v-if="special && owned && special.theme === 'natale'">
          <i v-for="n in 14" :key="`f${n}`" class="flake" :style="flakeStyle(n)" />
        </template>
        <span v-if="owned && count > 1" class="dup">×{{ count }}</span>
        <span v-if="isNew" class="new">NUOVA!</span>
        <i v-if="owned && rarity === 3" class="holo" />
      </div>
      <CardFrame :rarity="rarity" :black="special?.theme === 'totw'" :icon="icon" />
      <i v-if="owned && rarity >= 1" class="sheen" />
      <template v-if="owned && rarity >= 2">
        <i v-for="n in rarity === 3 ? 7 : 4" :key="n" class="spark" :style="sparkStyle(n)" />
      </template>
    </div>
    <div class="ribbon">{{ special ? specialLabel(special) : RARITY[rarity] }}</div>
  </div>
</template>

<script setup>
import { specialLabel, THEME_ICON } from '../themes'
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
  // carta di un'espansione a tempo: { theme, name, title, image_url }
  special: { type: Object, default: null },
})
const flakeStyle = (n) => ({ left: `${(n * 37) % 100}%`, animationDelay: `${(n * 0.41) % 4}s`, animationDuration: `${3 + (n % 4)}s` })
const RARITY = ['Bronzo', 'Argento', 'Oro', 'Platino']
// immagine a tutta pagina (illustrazione piena): riempie la carta invece di stare al centro
const fullArt = computed(() => !!props.special?.image_url?.includes('-full.'))
const nameLen = computed(() => (props.special?.title || surname.value || '').length)
const totw = computed(() => props.special?.theme === 'totw')
const icon = computed(() => props.special?.theme === 'icon')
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
  position: absolute; top: 2%; left: 6%; z-index: 0; font-size: 2.6rem; /* dietro il giocatore: non lo copre mai */ font-weight: 900; line-height: 1;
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
.missing .band { box-shadow: none; }
.missing .band b { color: #3b3b3b; }
.missing .q { z-index: 1; }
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
/* espansioni a tempo: sfondo e alone a tema, sopra la cornice di platino */
/* nome dell'edizione nella fascia: maiuscoletto spaziato, in tinta con il tema */
.band .edition { display: block; max-width: 100%; margin-top: 1px; font-size: 0.56rem; font-weight: 800; letter-spacing: 0.14em;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: #7a1f2b; }
.small .band .edition { display: block; font-size: 0.42rem; letter-spacing: 0.08em; }
.th-natale .bg { background: radial-gradient(circle at 70% 20%, rgb(255 255 255 / 0.25), transparent 45%),
  repeating-linear-gradient(135deg, rgb(255 255 255 / 0.08) 0 10px, transparent 10px 26px), linear-gradient(160deg, #1f6b3a, #b3122a 70%, #6d0a17); }
.th-natale .frame { --glow: rgb(255 80 80 / 0.7); }
.th-halloween .bg { background: radial-gradient(circle at 50% 30%, rgb(255 170 40 / 0.45), transparent 50%), linear-gradient(160deg, #2a0f3d, #6a2c91 50%, #ff7a00); }
.th-halloween .frame { --glow: rgb(255 140 0 / 0.75); }
.th-pasqua .bg { background: linear-gradient(160deg, #ffd6e8, #c7f0ff 50%, #fff3b0); }
.th-pasqua .frame { --glow: rgb(255 182 220 / 0.8); }
.th-estate .bg { background: radial-gradient(circle at 80% 15%, #fff3a0, transparent 30%), linear-gradient(170deg, #ff9a3c, #ffcf5c 35%, #2bb3d9 65%, #0c6fa8); }
.th-estate .frame { --glow: rgb(255 190 60 / 0.75); }
.th-playoff .bg { background: repeating-linear-gradient(120deg, rgb(217 168 69 / 0.15) 0 8px, transparent 8px 22px), linear-gradient(160deg, #1a1a1a, #3a2a10 60%, #0d0d0d); }
.th-playoff .frame { --glow: rgb(217 168 69 / 0.8); }
.th-carnevale .bg { background: radial-gradient(circle at 20% 25%, #ff4fa3 0 6%, transparent 7%), radial-gradient(circle at 75% 40%, #3ad1ff 0 5%, transparent 6%),
  radial-gradient(circle at 40% 70%, #ffd23a 0 5%, transparent 6%), linear-gradient(160deg, #5b1aa8, #c21f7a 55%, #1d7fd6); }
.th-carnevale .frame { --glow: rgb(255 79 163 / 0.75); }
.th-tots .bg { background: repeating-conic-gradient(from 0deg at 50% 35%, rgb(120 200 255 / 0.18) 0 8deg, transparent 8deg 20deg),
  linear-gradient(160deg, #06133a, #0d3b8c 55%, #041027); }
.th-tots .frame { --glow: rgb(90 180 255 / 0.85); }
/* maglia diamante: cornice di ghiaccio azzurro, sfondo sfaccettato e bagliore che gira */
.th-diamante .frame { background: linear-gradient(135deg, #d9f6ff, #6fc7ec 40%, #e9fbff 55%, #4aa6d6); --glow: rgb(140 225 255 / 0.95);
  animation: glow 1.6s ease-in-out infinite; }
.th-diamante .bg { background: conic-gradient(from 30deg, #0d2b45, #1d5f8a, #0d2b45, #2b86b8, #0d2b45, #1d5f8a, #0d2b45); }
/* carta diamante: l'immagine sta al centro dello spazio libero (sopra la fascia del nome), senza lo stemma di mezzo */
.th-diamante .who { top: 5%; bottom: 20%; height: auto; object-fit: contain; object-position: 50% 50%; }
.th-diamante .crest { display: none; }
.sticker.full .who { top: 0; bottom: 0; left: 0; right: 0; width: 100%; height: 100%; object-fit: cover; object-position: 50% 50%; filter: none; }
.sticker.full .big-num { display: none; }
.sticker.full .dup { top: 3%; right: 4%; }
/* nome delle carte speciali: fino a due righe, mai tagliato a metà */
.special .band b { white-space: normal; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  text-overflow: clip; text-align: center; line-height: 1.06; }
.small.special .band b { font-size: 0.56rem; }
.special .band b.long { font-size: 0.72rem; }
.special .band b.xlong { font-size: 0.6rem; }
.small.special .band b.long { font-size: 0.5rem; }
.small.special .band b.xlong { font-size: 0.44rem; }
.th-diamante .band { background: linear-gradient(#e9fbff, #9fdcf5); }
.th-diamante .band b { color: #0d2b45; } .th-diamante .band span { color: #1d5f8a; }
.th-diamante .ribbon, .th-diamante .theme-tag { color: #4aa6d6; }
.th-totw .frame { background: #000; --glow: rgb(255 255 255 / 0.45); }
.th-totw .bg { background: radial-gradient(circle at 50% 30%, rgb(255 255 255 / 0.22), transparent 55%),
  repeating-linear-gradient(135deg, rgb(255 255 255 / 0.05) 0 6px, transparent 6px 18px), linear-gradient(165deg, #1b1b1b, #000 60%, #2a2a2a); }
.th-totw .big-num { color: #fff; -webkit-text-stroke-color: #000; }
.th-totw .band { background: linear-gradient(180deg, #1c1c1c, #000); border-radius: 3px;
  box-shadow: 0 0 0 1px rgb(217 168 69 / 0.55), 0 3px 8px rgb(0 0 0 / 0.5); }
.th-totw .band b { color: #fff; letter-spacing: 0.06em; }
.th-totw .band .edition { background: linear-gradient(90deg, #b8862b, #ffe9a8 45%, #d9a845 70%, #fff3c4); -webkit-background-clip: text;
  background-clip: text; color: transparent; }
.th-totw.sticker .ribbon { color: var(--text); }
/* ICON (stile leggende): crema e oro, avatar in bianco e nero stampato sulla carta, fascia chiara con filo dorato */
.th-icon .frame { background: #8a6a22; --glow: rgb(255 236 170 / 0.85); }
.th-icon .bg { background:
  radial-gradient(ellipse at 50% 24%, rgb(255 255 255 / 0.95), transparent 58%),
  repeating-linear-gradient(118deg, rgb(179 140 60 / 0.11) 0 2px, transparent 2px 16px),
  repeating-linear-gradient(62deg, rgb(255 255 255 / 0.38) 0 1px, transparent 1px 22px),
  linear-gradient(165deg, #fbf5e2 0%, #efe2bb 46%, #e4d29a 72%, #cdb676 100%); }
.th-icon:not(.full) .who { mix-blend-mode: multiply; filter: drop-shadow(0 6px 8px rgb(70 48 10 / 0.3)); }
.th-icon .ghost { fill: #c9b88a; }
.th-icon .holo { display: none; }
.th-icon .sheen { background: linear-gradient(105deg, transparent 38%, rgb(255 244 200 / 0.55) 47%, rgb(255 255 255 / 0.85) 50%, rgb(255 244 200 / 0.55) 53%, transparent 62%); background-size: 260% 100%; animation-duration: 3.6s; }
.th-icon .spark { filter: drop-shadow(0 0 4px #ffe9a8); }
.th-icon .band { background: linear-gradient(180deg, #fffdf5, #f1e4bd); border-radius: 3px;
  box-shadow: 0 0 0 1px rgb(168 130 50 / 0.75), 0 3px 8px rgb(60 40 10 / 0.45); }
.th-icon .band b { color: #2b2110; letter-spacing: 0.06em; }
.th-icon .band .edition { color: #8c6a1f; letter-spacing: 0.18em; }
.th-icon.sticker .ribbon { color: #a47c24; }
.th-icon .dup { top: 19%; bottom: auto; left: 6%; right: auto; }
.icon-mark { position: absolute; top: 4.5%; left: 6%; z-index: 3; display: flex; flex-direction: column; align-items: center; gap: 1px; line-height: 1; }
.icon-mark b { font-size: 1.08rem; font-weight: 900; letter-spacing: 0.16em; padding: 0 0 2px 0.16em; border-bottom: 1px solid rgb(168 130 50 / 0.75);
  background: linear-gradient(180deg, #a87818, #e8c766 48%, #8c6a1f); -webkit-background-clip: text; background-clip: text; color: transparent; }
.icon-mark i { font-style: normal; font-size: 0.72rem; color: #b98a2a; }
.small .icon-mark b { font-size: 0.6rem; letter-spacing: 0.1em; }
.small .icon-mark i { font-size: 0.45rem; }

.band .nth { display: inline-grid; place-items: center; min-width: 1.5em; height: 1.5em; margin-left: 0.5em; padding: 0 0.3em;
  border-radius: 999px; font-style: normal; font-weight: 900; letter-spacing: 0; vertical-align: middle;
  background: linear-gradient(135deg, #ffe9a8, #d9a845); color: #000; -webkit-text-fill-color: #000; }
.th-speciale .bg { background: linear-gradient(160deg, #3a1d6e, #7a1f2b 60%, #d9a845); }
.flake { position: absolute; top: -6%; z-index: 4; width: 5px; height: 5px; border-radius: 50%; background: #fff; opacity: 0.85;
  pointer-events: none; animation: snow 4s linear infinite; }
@keyframes snow { to { transform: translateY(1100%) translateX(8px); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .flake { animation: none; display: none; } }
</style>
