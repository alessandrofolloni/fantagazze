<template>
  <!-- Campo visto dall'alto: chi attacca o batte sta sotto, la rete è in mezzo. Le frecce si trascinano col dito:
       da dove parte la palla a dove arriva, lunghe quanto serve (anche fuori dalle linee). -->
  <svg ref="svg" viewBox="-14 -16 118 212" class="court-map" :class="{ picking }" role="img"
    :aria-label="picking ? 'Trascina la freccia' : 'Direzioni'"
    @pointerdown="down" @pointermove="move" @pointerup="up" @pointercancel="cancel">
    <text x="45" y="-8" class="side-label">{{ topLabel }}</text>
    <rect x="-14" y="-16" width="118" height="212" class="out" />
    <rect x="0" y="0" width="90" height="180" class="floor" />
    <line x1="0" y1="60" x2="90" y2="60" class="three" />
    <line x1="0" y1="120" x2="90" y2="120" class="three" />
    <line x1="30" y1="0" x2="30" y2="180" class="guide" />
    <line x1="60" y1="0" x2="60" y2="180" class="guide" />
    <g v-for="z in ZONE_LABELS" :key="`${z.n}${z.y}`">
      <text :x="z.x" :y="z.y" class="num">{{ z.n }}</text>
    </g>
    <line x1="-4" y1="90" x2="94" y2="90" class="net" />
    <g v-for="(a, i) in drawn" :key="i" :style="{ color: a.color }" :class="{ live: a.live }">
      <circle :cx="a.x1" :cy="a.y1" r="1.6" class="dot" />
      <line :x1="a.x1" :y1="a.y1" :x2="a.x2" :y2="a.y2" class="arrow" />
      <polygon :points="a.head" class="head" />
    </g>
    <text x="45" y="192" class="side-label">{{ bottomLabel }}</text>
  </svg>
</template>

<script setup>
import { computed, ref } from 'vue'

// arrows: [{ fx, fy, tx, ty, color }] con punti da 0 a 1 sul campo intero (0 = fondo in alto, 0.5 = rete);
// le frecce vecchie a zone ({ from, to }) si disegnano dal centro delle zone.
// picking: si trascina una freccia; a dito alzato esce "pick" con { fx, fy, tx, ty }.
const props = defineProps({
  arrows: { type: Array, default: () => [] },
  picking: Boolean,
  topLabel: { type: String, default: '' },
  bottomLabel: { type: String, default: '' },
})
const emit = defineEmits(['pick'])

// numeri delle zone: sotto vista da chi attacca (4 3 2 a rete, 5 6 1 dietro), sopra vista da chi riceve
const ZONE_LABELS = [
  ...[[4, 0, 105], [3, 1, 105], [2, 2, 105], [5, 0, 150], [6, 1, 150], [1, 2, 150]],
  ...[[2, 0, 77], [3, 1, 77], [4, 2, 77], [1, 0, 32], [6, 1, 32], [5, 2, 32]],
].map(([n, col, y]) => ({ n, x: col * 30 + 15, y }))
const X_BOTTOM = { 4: 1 / 6, 5: 1 / 6, 3: 0.5, 6: 0.5, 2: 5 / 6, 1: 5 / 6 }
const X_TOP = { 2: 1 / 6, 1: 1 / 6, 3: 0.5, 6: 0.5, 4: 5 / 6, 5: 5 / 6 }
const zoneCenter = (z, bottom) => {
  const front = [2, 3, 4].includes(z)
  return bottom ? [X_BOTTOM[z], front ? 0.5 + 1 / 12 : 0.8] : [X_TOP[z], front ? 0.5 - 1 / 12 : 0.2]
}
function coordsOf(a) {
  if (a.fx != null) return [a.fx, a.fy, a.tx, a.ty]
  const [fx, fy] = zoneCenter(a.from, true)
  const [tx, ty] = zoneCenter(a.to, false)
  return [fx, fy, tx, ty]
}

function toSvg(a, live = false) {
  const [fx, fy, tx, ty] = coordsOf(a)
  const x1 = fx * 90
  const y1 = fy * 180
  const x2 = tx * 90
  const y2 = ty * 180
  const ang = Math.atan2(y2 - y1, x2 - x1)
  const p = (d) => `${x2 - 5 * Math.cos(ang + d)},${y2 - 5 * Math.sin(ang + d)}`
  return { x1, y1, x2, y2, color: a.color, live, head: `${x2},${y2} ${p(0.45)} ${p(-0.45)}` }
}

// trascinamento
const svg = ref(null)
const drag = ref(null) // { fx, fy, tx, ty }
const LIMIT = [-0.18, 1.18]
const clamp = (v) => Math.min(LIMIT[1], Math.max(LIMIT[0], v))
function point(ev) {
  const pt = svg.value.createSVGPoint()
  pt.x = ev.clientX
  pt.y = ev.clientY
  const p = pt.matrixTransform(svg.value.getScreenCTM().inverse())
  return [clamp(p.x / 90), clamp(p.y / 180)]
}
function down(ev) {
  if (!props.picking) return
  ev.preventDefault()
  svg.value.setPointerCapture?.(ev.pointerId)
  const [x, y] = point(ev)
  drag.value = { fx: x, fy: y, tx: x, ty: y }
}
function move(ev) {
  if (!props.picking || !drag.value) return
  const [x, y] = point(ev)
  drag.value = { ...drag.value, tx: x, ty: y }
}
function up(ev) {
  if (!props.picking || !drag.value) return
  move(ev)
  const d = drag.value
  drag.value = null
  // un tocco senza trascinare non vale: serve una freccia
  if (Math.hypot(d.tx - d.fx, (d.ty - d.fy) * 2) < 0.06) return
  const r = (v) => Math.round(v * 1000) / 1000
  emit('pick', { fx: r(d.fx), fy: r(d.fy), tx: r(d.tx), ty: r(d.ty) })
}
const cancel = () => (drag.value = null)

const drawn = computed(() => {
  const list = props.arrows.map((a) => toSvg(a))
  if (drag.value) list.push(toSvg({ ...drag.value, color: '#1565c0' }, true))
  return list
})
</script>

<style scoped>
.court-map { width: 100%; max-width: 240px; display: block; margin: 0 auto; user-select: none; -webkit-user-select: none; }
.court-map.picking { max-width: 300px; touch-action: none; cursor: crosshair; }
.out { fill: transparent; }
.floor { fill: #f2e6d3; stroke: #9a8c7a; stroke-width: 0.8; }
.guide { stroke: #d8cab6; stroke-width: 0.4; }
.num { font-size: 7px; fill: #b3a38d; text-anchor: middle; pointer-events: none; }
.three { stroke: #b9a891; stroke-width: 0.5; stroke-dasharray: 2 2; pointer-events: none; }
.net { stroke: #333; stroke-width: 1.6; pointer-events: none; }
.arrow { stroke: currentColor; stroke-width: 1.4; pointer-events: none; }
.live .arrow { stroke-width: 2; }
.head, .dot { fill: currentColor; pointer-events: none; }
.side-label { font-size: 6px; text-anchor: middle; fill: var(--muted); font-weight: 700; }
</style>
