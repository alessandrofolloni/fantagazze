<template>
  <!-- Ritaglio della foto per la figurina: si trascina col dito e si ingrandisce (anche con due dita)
       finché nel riquadro c'è il mezzo busto, come nelle figurine dei calciatori. -->
  <div class="overlay" @click.self="$emit('cancel')">
    <div class="sheet">
      <h2 class="tight">Ritaglia la foto di {{ name }}</h2>
      <p class="small muted">Trascina e ingrandisci finché nel riquadro ci sono testa e spalle, con il viso in alto.</p>
      <div ref="frame" class="frame" @pointerdown="down" @pointermove="move" @pointerup="up" @pointercancel="up" @wheel.prevent="wheel">
        <img v-if="src" ref="img" :src="src" alt="" :style="imgStyle" draggable="false" @load="ready" />
        <div class="guide" aria-hidden="true"><span class="head" /></div>
      </div>
      <label class="small zoom">Zoom
        <input v-model.number="zoom" type="range" min="1" max="5" step="0.01" @input="clamp" />
      </label>
      <div class="row end">
        <button class="btn-light" @click="$emit('cancel')">Annulla</button>
        <button class="btn btn-yellow" :disabled="!loaded" @click="done">Usa questa foto</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onUnmounted, ref } from 'vue'

const props = defineProps({ file: File, name: String })
const emit = defineEmits(['done', 'cancel'])
const FW = 270
const FH = 360 // riquadro 3:4
const src = URL.createObjectURL(props.file)
onUnmounted(() => URL.revokeObjectURL(src))
const img = ref(null)
const frame = ref(null)
const loaded = ref(false)
const zoom = ref(1)
const ox = ref(0)
const oy = ref(0)
let nat = { w: 1, h: 1 }
const base = () => Math.max(FW / nat.w, FH / nat.h) // a zoom 1 la foto copre tutto il riquadro
const scale = () => base() * zoom.value

function ready() {
  nat = { w: img.value.naturalWidth, h: img.value.naturalHeight }
  const s = scale()
  ox.value = (FW - nat.w * s) / 2
  oy.value = 0 // il viso di solito è in alto
  loaded.value = true
  clamp()
}
function clamp() {
  const s = scale()
  ox.value = Math.min(0, Math.max(FW - nat.w * s, ox.value))
  oy.value = Math.min(0, Math.max(FH - nat.h * s, oy.value))
}
const imgStyle = computed(() => {
  zoom.value // dipendenze
  const s = loaded.value ? scale() : 0
  return { width: `${nat.w * s}px`, height: `${nat.h * s}px`, transform: `translate(${ox.value}px, ${oy.value}px)` }
})

// trascinamento e pinch
const pointers = new Map()
let last = null
let pinch = null
function down(e) {
  frame.value.setPointerCapture?.(e.pointerId)
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY })
  last = { x: e.clientX, y: e.clientY }
  if (pointers.size === 2) {
    const [a, b] = [...pointers.values()]
    pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), z: zoom.value }
  }
}
function zoomAround(newZoom, cx, cy) {
  const old = scale()
  zoom.value = Math.min(5, Math.max(1, newZoom))
  const s = scale()
  ox.value = cx - ((cx - ox.value) * s) / old
  oy.value = cy - ((cy - oy.value) * s) / old
  clamp()
}
function move(e) {
  if (!pointers.has(e.pointerId)) return
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY })
  if (pointers.size === 2 && pinch) {
    const [a, b] = [...pointers.values()]
    const r = frame.value.getBoundingClientRect()
    zoomAround(pinch.z * (Math.hypot(a.x - b.x, a.y - b.y) / pinch.d), (a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top)
    return
  }
  ox.value += e.clientX - last.x
  oy.value += e.clientY - last.y
  last = { x: e.clientX, y: e.clientY }
  clamp()
}
function up(e) {
  pointers.delete(e.pointerId)
  if (pointers.size < 2) pinch = null
  const p = [...pointers.values()][0]
  if (p) last = p
}
function wheel(e) {
  const r = frame.value.getBoundingClientRect()
  zoomAround(zoom.value * (e.deltaY < 0 ? 1.08 : 0.93), e.clientX - r.left, e.clientY - r.top)
}

function done() {
  const s = scale()
  const canvas = document.createElement('canvas')
  canvas.width = 600
  canvas.height = 800
  canvas.getContext('2d').drawImage(img.value, -ox.value / s, -oy.value / s, FW / s, FH / s, 0, 0, 600, 800)
  emit('done', canvas.toDataURL('image/jpeg', 0.9))
}
</script>

<style scoped>
.overlay { position: fixed; inset: 0; z-index: 60; background: rgb(0 0 0 / 0.55); display: flex; align-items: center; justify-content: center; padding: 12px; }
.sheet { width: 100%; max-width: 360px; background: var(--card); border-radius: 18px; padding: 16px; }
.tight { margin: 0 0 4px; }
.frame { position: relative; width: 270px; height: 360px; margin: 10px auto; overflow: hidden; border-radius: 12px; background: #222; touch-action: none; cursor: grab; user-select: none; }
.frame img { position: absolute; top: 0; left: 0; max-width: none; transform-origin: 0 0; pointer-events: none; }
.guide { position: absolute; inset: 0; pointer-events: none; border: 2px solid rgb(255 255 255 / 0.7); border-radius: 12px; }
.guide .head { position: absolute; left: 50%; top: 14%; width: 44%; height: 40%; transform: translateX(-50%); border: 2px dashed rgb(255 255 255 / 0.6); border-radius: 50%; }
.zoom { display: flex; align-items: center; gap: 10px; margin: 4px 0 12px; }
.zoom input { flex: 1; }
.end { justify-content: flex-end; gap: 8px; }
</style>
