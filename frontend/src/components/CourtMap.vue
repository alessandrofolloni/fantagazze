<template>
  <!-- Campo visto dall'alto: chi attacca sta sotto, la rete è in mezzo. Zone 1-6 dal punto di vista di chi ci gioca. -->
  <svg viewBox="0 0 90 196" class="court-map" :class="{ picking }" role="img" :aria-label="picking ? 'Scegli le zone' : 'Direzioni d\'attacco'">
    <text x="45" y="5" class="side-label">{{ topLabel }}</text>
    <g transform="translate(0 6)">
      <rect x="0" y="0" width="90" height="180" class="floor" />
      <g v-for="z in ZONES" :key="`t${z}`">
        <rect v-bind="cell(z, false)" class="zone" :class="{ target: picking && from }" @click="tap(z, false)" />
        <text :x="center(z, false)[0]" :y="center(z, false)[1] + 2" class="num">{{ z }}</text>
      </g>
      <g v-for="z in ZONES" :key="`b${z}`">
        <rect v-bind="cell(z, true)" class="zone" :class="{ sel: from === z, start: picking && !from }" @click="tap(z, true)" />
        <text :x="center(z, true)[0]" :y="center(z, true)[1] + 2" class="num">{{ z }}</text>
      </g>
      <line x1="0" y1="60" x2="90" y2="60" class="three" />
      <line x1="0" y1="120" x2="90" y2="120" class="three" />
      <line x1="-2" y1="90" x2="92" y2="90" class="net" />
      <g v-for="(a, i) in drawn" :key="i" :style="{ color: a.color }">
        <line :x1="a.x1" :y1="a.y1" :x2="a.x2" :y2="a.y2" class="arrow" />
        <polygon :points="a.head" class="head" />
      </g>
    </g>
    <text x="45" y="193" class="side-label">{{ bottomLabel }}</text>
  </svg>
</template>

<script setup>
import { computed, ref } from 'vue'

// arrows: [{ from, to, color }]; picking: si scelgono partenza (in basso) e arrivo (in alto) con due tocchi
const props = defineProps({
  arrows: { type: Array, default: () => [] },
  picking: Boolean,
  topLabel: { type: String, default: '' },
  bottomLabel: { type: String, default: '' },
})
const emit = defineEmits(['pick'])

const ZONES = [1, 2, 3, 4, 5, 6]
// colonna da sinistra a destra, vista dall'alto del foglio: chi sta sotto guarda in su, chi sta sopra in giù
const COL_BOTTOM = { 4: 0, 3: 1, 2: 2, 5: 0, 6: 1, 1: 2 }
const COL_TOP = { 2: 0, 3: 1, 4: 2, 1: 0, 6: 1, 5: 2 }
const front = (z) => [2, 3, 4].includes(z)

function cell(z, bottom) {
  const col = (bottom ? COL_BOTTOM : COL_TOP)[z]
  const y = bottom ? (front(z) ? 90 : 120) : front(z) ? 60 : 0
  // la seconda linea è più profonda (60) della prima (30), come i 3 metri sul campo vero
  return { x: col * 30, y, width: 30, height: front(z) ? 30 : 60 }
}
function center(z, bottom) {
  const c = cell(z, bottom)
  return [c.x + 15, c.y + c.height / 2]
}

const from = ref(null)
function tap(z, bottom) {
  if (!props.picking) return
  if (bottom) from.value = z
  else if (from.value) {
    emit('pick', { from: from.value, to: z })
    from.value = null
  }
}

const drawn = computed(() =>
  props.arrows.map((a) => {
    const [x1, y1] = center(a.from, true)
    const [x2, y2] = center(a.to, false)
    const ang = Math.atan2(y2 - y1, x2 - x1)
    const p = (d) => `${x2 - 5 * Math.cos(ang + d)},${y2 - 5 * Math.sin(ang + d)}`
    return { x1, y1, x2, y2, color: a.color, head: `${x2},${y2} ${p(0.45)} ${p(-0.45)}` }
  }),
)
</script>

<style scoped>
.court-map { width: 100%; max-width: 220px; display: block; margin: 0 auto; }
.court-map.picking { max-width: 260px; }
.floor { fill: #f2e6d3; stroke: #9a8c7a; stroke-width: 0.6; }
.zone { fill: transparent; stroke: #c9b9a3; stroke-width: 0.4; }
.picking .zone { cursor: pointer; }
.zone.start { fill: rgb(46 125 50 / 0.08); }
.zone.target { fill: rgb(198 40 40 / 0.08); }
.zone.sel { fill: rgb(46 125 50 / 0.35); }
.num { font-size: 7px; fill: #b3a38d; text-anchor: middle; pointer-events: none; }
.three { stroke: #b9a891; stroke-width: 0.5; stroke-dasharray: 2 2; pointer-events: none; }
.net { stroke: #333; stroke-width: 1.6; pointer-events: none; }
.arrow { stroke: currentColor; stroke-width: 1.4; pointer-events: none; }
.head { fill: currentColor; pointer-events: none; }
.side-label { font-size: 6px; text-anchor: middle; fill: var(--muted); font-weight: 700; }
</style>
