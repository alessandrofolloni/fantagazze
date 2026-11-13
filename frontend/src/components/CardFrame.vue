<template>
  <!-- Cornici delle figurine, disegnate (vettoriali, nitide a ogni misura), sopra la carta:
       bronzo semplice · argento lucido con ricami · oro a più livelli con fregi · platino iridescente e animato. -->
  <svg class="card-frame" viewBox="0 0 300 420" aria-hidden="true">
    <defs>
      <linearGradient :id="`${id}-bz`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#6e4020" /><stop offset=".45" stop-color="#c88850" /><stop offset=".55" stop-color="#9c6234" /><stop offset="1" stop-color="#5c341a" />
      </linearGradient>
      <linearGradient :id="`${id}-ag`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#8d96a1" /><stop offset=".25" stop-color="#f7f9fb" /><stop offset=".45" stop-color="#aeb7c1" />
        <stop offset=".62" stop-color="#ffffff" /><stop offset=".8" stop-color="#9aa3ae" /><stop offset="1" stop-color="#e3e8ed" />
      </linearGradient>
      <linearGradient :id="`${id}-au`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#7a5200" /><stop offset=".2" stop-color="#f6d77a" /><stop offset=".38" stop-color="#b8860b" />
        <stop offset=".55" stop-color="#fff2b8" /><stop offset=".72" stop-color="#c9971c" /><stop offset="1" stop-color="#6e4a00" />
      </linearGradient>
      <linearGradient :id="`${id}-au2`" x1="0" y1="1" x2="0" y2="0">
        <stop offset="0" stop-color="#5c3d00" /><stop offset=".5" stop-color="#e9c35a" /><stop offset="1" stop-color="#fff6c8" />
      </linearGradient>
      <linearGradient :id="`${id}-pt`" x1="0" y1="0" x2="1" y2="0" gradientUnits="objectBoundingBox" spreadMethod="reflect">
        <stop offset="0" stop-color="#dfe9f2" /><stop offset=".18" stop-color="#ffffff" /><stop offset=".34" stop-color="#a7ecff" />
        <stop offset=".5" stop-color="#ffc6f0" /><stop offset=".66" stop-color="#fff4b0" /><stop offset=".82" stop-color="#b9c6ff" /><stop offset="1" stop-color="#dfe9f2" />
        <animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="1 0" dur="4s" repeatCount="indefinite" />
      </linearGradient>
      <radialGradient :id="`${id}-gem`" cx=".35" cy=".3" r=".8">
        <stop offset="0" stop-color="#ffffff" /><stop offset=".35" stop-color="#9fe6ff" /><stop offset=".7" stop-color="#7b5cff" /><stop offset="1" stop-color="#2a1d5c" />
      </radialGradient>
      <radialGradient :id="`${id}-ruby`" cx=".35" cy=".3" r=".8">
        <stop offset="0" stop-color="#ffd6dc" /><stop offset=".4" stop-color="#d8344b" /><stop offset="1" stop-color="#5a0a17" />
      </radialGradient>
      <!-- ricamo dell'argento: volute ripetute -->
      <pattern :id="`${id}-fil`" width="22" height="22" patternUnits="userSpaceOnUse">
        <path d="M0 11 C5 3 11 3 11 11 C11 19 17 19 22 11" fill="none" stroke="#ffffff" stroke-width="1.1" opacity=".75" />
        <path d="M0 11 C5 19 11 19 11 11 C11 3 17 3 22 11" fill="none" stroke="#5e6873" stroke-width=".7" opacity=".55" />
        <circle cx="11" cy="11" r="1.3" fill="#ffffff" opacity=".8" />
      </pattern>
      <!-- incisione dell'oro: damascato a rombi -->
      <pattern :id="`${id}-dam`" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <rect width="14" height="14" fill="none" />
        <path d="M0 7 H14 M7 0 V14" stroke="#5c3d00" stroke-width=".8" opacity=".35" />
        <circle cx="7" cy="7" r="1.6" fill="#fff6c8" opacity=".55" />
      </pattern>
      <!-- sfaccettature del platino -->
      <pattern :id="`${id}-fac`" width="18" height="18" patternUnits="userSpaceOnUse">
        <path d="M0 0 L9 9 L0 18 M18 0 L9 9 L18 18" fill="none" stroke="#ffffff" stroke-width=".8" opacity=".6" />
      </pattern>
      <filter :id="`${id}-glow`" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur stdDeviation="3" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
      </filter>
    </defs>

    <!-- ICON (stile leggende): perla e oro, incisioni finissime, gemme dorate agli angoli e un riflesso che scorre -->
    <g v-if="icon">
      <linearGradient :id="`${id}-ic`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#fffdf3" /><stop offset=".22" stop-color="#f2e4b8" /><stop offset=".45" stop-color="#c9a95a" />
        <stop offset=".6" stop-color="#fff6d8" /><stop offset=".8" stop-color="#b08a38" /><stop offset="1" stop-color="#f4e8c2" />
      </linearGradient>
      <linearGradient :id="`${id}-icg`" x1="0" y1="0" x2="1" y2="0" spreadMethod="reflect">
        <stop offset="0" stop-color="#fff" stop-opacity="0" /><stop offset=".47" stop-color="#fff" stop-opacity="0" />
        <stop offset=".5" stop-color="#fff" stop-opacity=".85" /><stop offset=".53" stop-color="#fff" stop-opacity="0" />
        <stop offset="1" stop-color="#fff" stop-opacity="0" />
        <animateTransform attributeName="gradientTransform" type="translate" from="-1 0" to="1 0" dur="3.6s" repeatCount="indefinite" />
      </linearGradient>
      <radialGradient :id="`${id}-icgem`" cx=".35" cy=".3" r=".8">
        <stop offset="0" stop-color="#fffbe8" /><stop offset=".4" stop-color="#e9c766" /><stop offset="1" stop-color="#7a5a14" />
      </radialGradient>
      <pattern :id="`${id}-icp`" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <path d="M0 6 H12 M6 0 V12" stroke="#8a6a22" stroke-width=".6" opacity=".32" /><circle cx="6" cy="6" r="1.1" fill="#fffbe8" opacity=".6" />
      </pattern>
      <rect x="2" y="2" width="296" height="416" rx="13" fill="none" stroke="#ffe9a8" stroke-width="5" opacity=".6" :filter="`url(#${id}-glow)`">
        <animate attributeName="opacity" values=".3;.8;.3" dur="2.8s" repeatCount="indefinite" />
      </rect>
      <path :d="band(15)" :fill="`url(#${id}-ic)`" fill-rule="evenodd" />
      <path :d="band(15)" :fill="`url(#${id}-icp)`" fill-rule="evenodd" />
      <path :d="band(15)" :fill="`url(#${id}-icg)`" fill-rule="evenodd" />
      <rect x="1.5" y="1.5" width="297" height="417" rx="13" fill="none" stroke="#6e531a" stroke-width="1.4" />
      <rect x="6.5" y="6.5" width="287" height="407" rx="10" fill="none" stroke="#fff3c8" stroke-width=".9" opacity=".9" />
      <rect x="15" y="15" width="270" height="390" rx="6" fill="none" stroke="#8a6a22" stroke-width="1.6" />
      <rect x="19" y="19" width="262" height="382" rx="4" fill="none" stroke="#fff3c8" stroke-width=".8" opacity=".85" />
      <g v-for="t in CORNERS" :key="t" :transform="t">
        <path d="M2 2 L32 2 L22 12 L12 22 L2 32 Z" fill="#fffbe8" opacity=".35" />
        <polygon points="14,4 24,14 14,24 4,14" :fill="`url(#${id}-icgem)`" stroke="#fff3c8" stroke-width="1" />
        <polygon points="14,8 17,14 14,20 11,14" fill="#fffbe8" opacity=".7" />
      </g>
      <polygon points="150,2 160,10 150,18 140,10" :fill="`url(#${id}-icgem)`" stroke="#fff3c8" stroke-width="1" />
      <polygon points="150,402 160,410 150,418 140,410" :fill="`url(#${id}-icgem)`" stroke="#fff3c8" stroke-width="1" />
      <circle v-for="b in ['0s', '-3s']" :key="b" r="2.6" fill="#fff8d8" :filter="`url(#${id}-glow)`">
        <animateMotion dur="6s" repeatCount="indefinite" :begin="b" path="M14 9 H286 Q291 9 291 14 V406 Q291 411 286 411 H14 Q9 411 9 406 V14 Q9 9 14 9 Z" />
      </circle>
    </g>

    <!-- NERO LUCENTE (Team of the Week): laccato nero con un riflesso che scorre e un filo bianco -->
    <g v-else-if="black">
      <linearGradient :id="`${id}-bk`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#000" /><stop offset=".3" stop-color="#2b2b2b" /><stop offset=".45" stop-color="#050505" />
        <stop offset=".7" stop-color="#3a3a3a" /><stop offset="1" stop-color="#000" />
      </linearGradient>
      <linearGradient :id="`${id}-gl`" x1="0" y1="0" x2="1" y2="0" spreadMethod="reflect">
        <stop offset="0" stop-color="#fff" stop-opacity="0" /><stop offset=".45" stop-color="#fff" stop-opacity="0" />
        <stop offset=".5" stop-color="#fff" stop-opacity=".75" /><stop offset=".55" stop-color="#fff" stop-opacity="0" />
        <stop offset="1" stop-color="#fff" stop-opacity="0" />
        <animateTransform attributeName="gradientTransform" type="translate" from="-1 0" to="1 0" dur="3.4s" repeatCount="indefinite" />
      </linearGradient>
      <rect x="2" y="2" width="296" height="416" rx="13" fill="none" stroke="#fff" stroke-width="4" opacity=".35" :filter="`url(#${id}-glow)`">
        <animate attributeName="opacity" values=".15;.5;.15" dur="2.6s" repeatCount="indefinite" />
      </rect>
      <path :d="band(16)" :fill="`url(#${id}-bk)`" fill-rule="evenodd" />
      <path :d="band(16)" :fill="`url(#${id}-gl)`" fill-rule="evenodd" />
      <rect x="1.5" y="1.5" width="297" height="417" rx="13" fill="none" stroke="#6b6b6b" stroke-width="1.4" />
      <rect x="16" y="16" width="268" height="388" rx="6" fill="none" stroke="#fff" stroke-width="1.6" opacity=".85" />
      <rect x="7" y="7" width="286" height="406" rx="10" fill="none" stroke="#d9a845" stroke-width="1" opacity=".7" />
      <g v-for="t in CORNERS" :key="t" :transform="t">
        <polygon points="14,4 24,14 14,24 4,14" fill="#111" stroke="#fff" stroke-width="1.2" />
        <polygon points="14,8 18,14 14,20 10,14" fill="#fff" opacity=".8" />
      </g>
    </g>

    <!-- BRONZO: semplice, opaco, un filo inciso -->
    <g v-else-if="rarity === 0">
      <path :d="band(10)" :fill="`url(#${id}-bz)`" fill-rule="evenodd" />
      <rect x="4.5" y="4.5" width="291" height="411" rx="11" fill="none" stroke="#3d220f" stroke-width="1" opacity=".55" />
      <rect x="10" y="10" width="280" height="400" rx="6" fill="none" stroke="#e7b585" stroke-width="1" opacity=".6" />
    </g>

    <!-- ARGENTO: lucido, con ricami e fregi agli angoli -->
    <g v-else-if="rarity === 1">
      <path :d="band(13)" :fill="`url(#${id}-ag)`" fill-rule="evenodd" />
      <path :d="band(13)" :fill="`url(#${id}-fil)`" fill-rule="evenodd" />
      <rect x="1.5" y="1.5" width="297" height="417" rx="13" fill="none" stroke="#6f7884" stroke-width="1.5" />
      <rect x="13" y="13" width="274" height="394" rx="6" fill="none" stroke="#ffffff" stroke-width="1.4" />
      <rect x="15.5" y="15.5" width="269" height="389" rx="5" fill="none" stroke="#5e6873" stroke-width=".8" opacity=".7" />
      <g v-for="t in CORNERS" :key="t" :transform="t">
        <path d="M6 6 C22 6 30 12 30 26 C28 18 22 14 14 15 C20 20 18 28 9 30 C11 21 9 13 6 6 Z" fill="#ffffff" stroke="#6f7884" stroke-width=".8" />
        <circle cx="8" cy="8" r="2.6" fill="#ffffff" stroke="#6f7884" stroke-width=".6" />
      </g>
    </g>

    <!-- ORO: cornice a più livelli, damascata, fregi agli angoli, corona in alto e bagliore -->
    <g v-else-if="rarity === 2">
      <rect x="2" y="2" width="296" height="416" rx="13" fill="none" stroke="#ffd54a" stroke-width="4" opacity=".55" :filter="`url(#${id}-glow)`" />
      <path :d="band(16)" :fill="`url(#${id}-au)`" fill-rule="evenodd" />
      <path :d="band(16)" :fill="`url(#${id}-dam)`" fill-rule="evenodd" />
      <path :d="band(7)" :fill="`url(#${id}-au2)`" fill-rule="evenodd" opacity=".85" />
      <rect x="1.5" y="1.5" width="297" height="417" rx="13" fill="none" stroke="#5c3d00" stroke-width="1.6" />
      <rect x="7" y="7" width="286" height="406" rx="9" fill="none" stroke="#fff6c8" stroke-width="1" opacity=".8" />
      <rect x="16" y="16" width="268" height="388" rx="6" fill="none" stroke="#fff2b8" stroke-width="1.6" />
      <rect x="19" y="19" width="262" height="382" rx="5" fill="none" stroke="#7a5200" stroke-width=".9" opacity=".8" />
      <g v-for="t in CORNERS" :key="t" :transform="t">
        <path d="M4 4 L40 4 C30 8 24 12 22 22 C18 14 12 12 4 14 Z" fill="#fff2b8" stroke="#6e4a00" stroke-width=".8" />
        <path d="M4 4 L4 40 C8 30 12 24 22 22 C14 18 12 12 14 4 Z" fill="#e9c35a" stroke="#6e4a00" stroke-width=".8" />
        <circle cx="13" cy="13" r="5" :fill="`url(#${id}-ruby)`" stroke="#6e4a00" stroke-width="1" />
        <circle cx="11.5" cy="11.5" r="1.4" fill="#fff" opacity=".9" />
      </g>
      <!-- corona in alto al centro e rombo in basso -->
      <path d="M118 0 L126 16 L138 6 L150 18 L162 6 L174 16 L182 0 Z" fill="#fff2b8" stroke="#6e4a00" stroke-width="1" />
      <circle cx="150" cy="10" r="3.4" :fill="`url(#${id}-ruby)`" />
      <path d="M150 404 L162 412 L150 420 L138 412 Z" fill="#fff2b8" stroke="#6e4a00" stroke-width="1" />
    </g>

    <!-- PLATINO: iridescente in movimento, sfaccettato, gemme e luci che corrono sul bordo -->
    <g v-else>
      <rect x="2" y="2" width="296" height="416" rx="13" fill="none" stroke="#bff0ff" stroke-width="5" opacity=".7" :filter="`url(#${id}-glow)`">
        <animate attributeName="opacity" values=".35;.9;.35" dur="2.2s" repeatCount="indefinite" />
      </rect>
      <path :d="band(16)" :fill="`url(#${id}-pt)`" fill-rule="evenodd" />
      <path :d="band(16)" :fill="`url(#${id}-fac)`" fill-rule="evenodd" />
      <rect x="1.5" y="1.5" width="297" height="417" rx="13" fill="none" stroke="#4b5a8a" stroke-width="1.4" />
      <rect x="16" y="16" width="268" height="388" rx="6" fill="none" stroke="#ffffff" stroke-width="1.8" />
      <rect x="16" y="16" width="268" height="388" rx="6" fill="none" stroke="#9fe6ff" stroke-width="2.4"
        stroke-dasharray="40 640" :filter="`url(#${id}-glow)`">
        <animate attributeName="stroke-dashoffset" from="0" to="-680" dur="3.2s" repeatCount="indefinite" />
      </rect>
      <g v-for="t in CORNERS" :key="t" :transform="t">
        <path d="M2 2 L34 2 L24 12 L12 24 L2 34 Z" fill="#ffffff" opacity=".35" />
        <polygon points="14,4 24,14 14,24 4,14" :fill="`url(#${id}-gem)`" stroke="#ffffff" stroke-width="1" />
        <polygon points="14,7 18,14 14,21 10,14" fill="#ffffff" opacity=".55" />
      </g>
      <polygon points="150,0 162,10 150,20 138,10" :fill="`url(#${id}-gem)`" stroke="#fff" stroke-width="1" />
      <polygon points="150,400 162,410 150,420 138,410" :fill="`url(#${id}-gem)`" stroke="#fff" stroke-width="1" />
      <!-- due luci che girano lungo la cornice -->
      <circle v-for="b in ['0s', '-2.5s']" :key="b" r="3.2" fill="#ffffff" :filter="`url(#${id}-glow)`">
        <animateMotion dur="5s" repeatCount="indefinite" :begin="b" path="M14 8 H286 Q292 8 292 14 V406 Q292 412 286 412 H14 Q8 412 8 406 V14 Q8 8 14 8 Z" />
      </circle>
    </g>
  </svg>
</template>

<script setup>
defineProps({ rarity: { type: Number, default: 0 }, black: Boolean, icon: Boolean })
let counter = 0
const id = `cf${Date.now().toString(36)}${(counter++).toString(36)}${Math.random().toString(36).slice(2, 6)}`
// angoli: il fregio è disegnato per l'angolo in alto a sinistra e poi specchiato
const CORNERS = ['', 'translate(300 0) scale(-1 1)', 'translate(0 420) scale(1 -1)', 'translate(300 420) scale(-1 -1)']
// fascia della cornice: rettangolo esterno meno quello interno, spessa t
function band(t) {
  const r = 14
  const ri = 6
  const outer = `M${r} 0 H${300 - r} Q300 0 300 ${r} V${420 - r} Q300 420 ${300 - r} 420 H${r} Q0 420 0 ${420 - r} V${r} Q0 0 ${r} 0 Z`
  const a = t
  const b = 300 - t
  const c = 420 - t
  const inner = `M${a + ri} ${a} H${b - ri} Q${b} ${a} ${b} ${a + ri} V${c - ri} Q${b} ${c} ${b - ri} ${c} H${a + ri} Q${a} ${c} ${a} ${c - ri} V${a + ri} Q${a} ${a} ${a + ri} ${a} Z`
  return `${outer} ${inner}`
}
</script>

<style scoped>
.card-frame { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; z-index: 4; overflow: visible; }
</style>
