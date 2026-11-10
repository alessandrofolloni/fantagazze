<template>
  <Transition name="pop">
    <div v-if="current" class="overlay" @click.self="next">
      <div class="confetti" aria-hidden="true">
        <i v-for="n in 36" :key="n" :style="piece(n)" />
      </div>
      <div class="card-pop" :class="current.tier">
        <div class="kicker">{{ TIER_LABEL[current.tier] }} · obiettivo sbloccato!</div>
        <div class="medal"><span>{{ current.icon }}</span></div>
        <h2>{{ current.name }}</h2>
        <p>{{ current.desc }}</p>
        <div class="row actions">
          <router-link to="/obiettivi" class="btn btn-light" @click="next">Vedi tutti</router-link>
          <button class="grow btn-yellow" @click="next">{{ unlocks.queue.length > 1 ? `Avanti (${unlocks.queue.length - 1})` : 'Grande!' }}</button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup>
import { computed } from 'vue'
import { unlocks } from '../achievements'

const TIER_LABEL = { bronze: '🥉 Facile', silver: '🥈 Medio', gold: '🥇 Difficile', legendary: '💎 Leggendario' }
const COLORS = ['#d9a845', '#7a1f2b', '#2e9a5b', '#2f6fb3', '#e67e22', '#c0392b', '#9b59b6', '#f5c518']
const current = computed(() => unlocks.queue[0])
const next = () => unlocks.queue.shift()
// coriandoli: posizione, colore, ritardo e rotazione diversi per ogni pezzo
const piece = (n) => ({
  left: `${(n * 37) % 100}%`,
  background: COLORS[n % COLORS.length],
  animationDelay: `${(n % 12) * 0.08}s`,
  animationDuration: `${1.8 + (n % 5) * 0.25}s`,
  transform: `rotate(${n * 29}deg)`,
  width: `${6 + (n % 3) * 3}px`,
  height: `${10 + (n % 4) * 3}px`,
})
</script>

<style scoped>
.overlay { position: fixed; inset: 0; z-index: 80; background: rgb(10 5 8 / 0.65); display: grid; place-items: center; padding: 20px; overflow: hidden; }
.confetti { position: absolute; inset: 0; pointer-events: none; }
.confetti i { position: absolute; top: -20px; border-radius: 2px; animation: fall linear forwards; }
@keyframes fall { to { top: 105%; transform: rotate(720deg) translateX(30px); } }
.card-pop {
  position: relative;
  width: min(360px, 100%);
  border-radius: 24px;
  padding: 22px 20px 18px;
  text-align: center;
  color: #fff;
  box-shadow: 0 20px 60px rgb(0 0 0 / 0.45);
  animation: bounce 0.6s cubic-bezier(0.2, 1.4, 0.4, 1);
}
@keyframes bounce { from { transform: scale(0.4) rotate(-8deg); opacity: 0; } }
.bronze { background: linear-gradient(145deg, #8a4b22, #cd7f32 55%, #e8a76a); }
.silver { background: linear-gradient(145deg, #5d6673, #a9b4c2 55%, #e3e8ef); color: #1e2530; }
.gold { background: linear-gradient(145deg, #7a1f2b, #b8862b 50%, #f5c518); }
.legendary { background: linear-gradient(145deg, #3a1c71, #d76d77 50%, #ffaf7b); }
.kicker { font-size: 0.8rem; font-weight: 800; letter-spacing: 0.04em; text-transform: uppercase; opacity: 0.9; }
.medal {
  width: 110px; height: 110px; margin: 14px auto 10px; border-radius: 50%;
  display: grid; place-items: center;
  background: radial-gradient(circle at 35% 30%, rgb(255 255 255 / 0.65), rgb(255 255 255 / 0.12) 60%);
  box-shadow: 0 0 0 6px rgb(255 255 255 / 0.25), 0 0 40px rgb(255 255 255 / 0.45);
  animation: glow 1.6s ease-in-out infinite alternate;
}
.medal span { font-size: 3.6rem; animation: spin 0.9s ease-out; }
@keyframes glow { to { box-shadow: 0 0 0 8px rgb(255 255 255 / 0.35), 0 0 70px rgb(255 255 255 / 0.7); } }
@keyframes spin { from { transform: rotate(-200deg) scale(0.2); } }
h2 { margin: 4px 0 6px; font-size: 1.5rem; }
p { margin: 0 0 16px; opacity: 0.95; }
.actions { gap: 8px; }
.pop-enter-active, .pop-leave-active { transition: opacity 0.25s; }
.pop-enter-from, .pop-leave-to { opacity: 0; }
</style>
