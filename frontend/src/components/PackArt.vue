<template>
  <!-- La bustina: scudo dorato con riflessi, stemma e fascia scura con il nome, come i pacchetti dei videogiochi. -->
  <div class="pack-art" :class="{ idle }">
    <div class="shield">
      <div class="metal" />
      <i class="shine" />
      <img src="/brand/logo-tondo.png" alt="" class="crest" />
      <div class="band"><b>{{ title }}</b><span>{{ subtitle }}</span></div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  title: { type: String, default: 'FantaGazze' },
  subtitle: { type: String, default: 'Figurine' },
  idle: Boolean,
})
</script>

<style scoped>
.pack-art { width: 100%; aspect-ratio: 5 / 7; filter: drop-shadow(0 18px 28px rgb(0 0 0 / 0.45)); }
.pack-art.idle { animation: float 3.2s ease-in-out infinite; }
.shield {
  position: relative; width: 100%; height: 100%;
  clip-path: polygon(14% 0, 86% 0, 100% 9%, 100% 78%, 50% 100%, 0 78%, 0 9%);
  background: #1b1b1b; padding: 3.2%;
}
.metal {
  position: absolute; inset: 3.2%;
  clip-path: polygon(14% 0, 86% 0, 100% 9%, 100% 78%, 50% 100%, 0 78%, 0 9%);
  background:
    repeating-linear-gradient(125deg, rgb(255 255 255 / 0.05) 0 18px, transparent 18px 42px),
    linear-gradient(110deg, #8a6a12, #e8c65a 22%, #fff1b0 38%, #d4ad3c 52%, #a8801e 70%, #f3d77a 88%, #8a6a12);
}
.shine {
  position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(105deg, transparent 30%, rgb(255 255 255 / 0.7) 45%, transparent 58%);
  background-size: 250% 100%; animation: shine 3s ease-in-out infinite; mix-blend-mode: soft-light;
}
.crest { position: absolute; left: 50%; top: 14%; width: 46%; transform: translateX(-50%); border-radius: 50%;
  box-shadow: 0 0 0 4px #1b1b1b, 0 6px 14px rgb(0 0 0 / 0.35); }
.band {
  position: absolute; left: 0; right: 0; top: 64%; height: 17%; background: linear-gradient(#262626, #111);
  display: flex; flex-direction: column; align-items: center; justify-content: center; color: #e9c75e;
  box-shadow: 0 -2px 0 #e9c75e inset, 0 2px 0 #e9c75e inset;
}
.band b { font-size: clamp(1rem, 6vw, 1.6rem); font-weight: 900; letter-spacing: 0.04em; line-height: 1; }
.band span { font-size: clamp(0.55rem, 2.6vw, 0.75rem); font-weight: 800; letter-spacing: 0.3em; text-transform: uppercase; color: #cfcfcf; }
@keyframes float { 0%, 100% { transform: translateY(0) rotate(-1.5deg); } 50% { transform: translateY(-12px) rotate(1.5deg); } }
@keyframes shine { 0% { background-position: 160% 0; } 55%, 100% { background-position: -60% 0; } }
@media (prefers-reduced-motion: reduce) { .pack-art, .shine { animation: none !important; } }
</style>
