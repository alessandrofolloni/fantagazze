import { createRouter, createWebHistory } from 'vue-router'
import { checkAchievements } from './achievements'
import { feature, store, refreshMe, tryProvaLogin } from './api'

const routes = [
  { path: '/login', component: () => import('./views/Login.vue'), meta: { guest: true } },
  { path: '/password-dimenticata', component: () => import('./views/ForgotPassword.vue'), meta: { guest: true } },
  { path: '/reimposta', component: () => import('./views/ResetPassword.vue'), meta: { public: true } },
  { path: '/privacy', component: () => import('./views/Privacy.vue'), meta: { public: true } },
  { path: '/account', component: () => import('./views/Account.vue') },
  { path: '/registrati', component: () => import('./views/Register.vue'), meta: { guest: true } },
  { path: '/', component: () => import('./views/Home.vue') },
  { path: '/partite', component: () => import('./views/Matches.vue') },
  { path: '/partite/:id', component: () => import('./views/MatchDetail.vue'), props: true },
  { path: '/scommesse', component: () => import('./views/MyBets.vue') },
  { path: '/classifica', component: () => import('./views/Leaderboard.vue') },
  { path: '/squadra', component: () => import('./views/Team.vue') },
  { path: '/squadra/confronta', component: () => import('./views/PlayerCompare.vue') },
  { path: '/squadra/:id', component: () => import('./views/PlayerDetail.vue'), props: true },
  { path: '/profilo', component: () => import('./views/Profile.vue') },
  { path: '/utenti/:id', component: () => import('./views/UserProfile.vue'), props: true },
  { path: '/obiettivi', component: () => import('./views/Achievements.vue') },
  { path: '/figurine', component: () => import('./views/Stickers.vue') },
  { path: '/figurine/speciali/:kind', component: () => import('./views/SpecialCards.vue') },
  { path: '/bustine', component: () => import('./views/Packs.vue') },
  { path: '/scambi', component: () => import('./views/Trades.vue') },
  { path: '/segnala', component: () => import('./views/Feedback.vue') },
  { path: '/scout', component: () => import('./views/ScoutMatches.vue'), meta: { scorer: true } },
  { path: '/scout/:id', component: () => import('./views/ScoutMatch.vue'), props: true, meta: { scorer: true } },
  { path: '/admin', redirect: '/admin/partite' },
  { path: '/admin/partite', component: () => import('./views/admin/AdminMatches.vue'), meta: { admin: true } },
  { path: '/admin/partite/:id', component: () => import('./views/admin/AdminMatch.vue'), props: true, meta: { admin: true } },
  { path: '/admin/giocatori', component: () => import('./views/admin/AdminPlayers.vue'), meta: { admin: true } },
  { path: '/admin/avversari', component: () => import('./views/admin/AdminOpponents.vue'), meta: { admin: true } },
  { path: '/admin/utenti', component: () => import('./views/admin/AdminUsers.vue'), meta: { admin: true } },
  { path: '/admin/espansioni', component: () => import('./views/admin/AdminExpansions.vue'), meta: { admin: true } },
  { path: '/admin/funzioni', component: () => import('./views/admin/AdminFeatures.vue'), meta: { admin: true } },
  { path: '/admin/novita', component: () => import('./views/admin/AdminChangelog.vue'), meta: { admin: true } },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

// App.vue chiama pageLeft.resolve() quando la pagina vecchia ha finito di sparire
export const pageLeft = { resolve: null }

const router = createRouter({
  history: createWebHistory(),
  routes,
  // si torna in cima (o dove si era, con "indietro") solo quando la pagina vecchia è già sparita: niente salti
  // durante l'animazione. Se non c'è animazione (stessa pagina) si scorre subito.
  scrollBehavior: (to, from, saved) => {
    if (to.path === from.path) return saved || false
    return new Promise((resolve) => {
      const done = () => resolve(saved || { top: 0 })
      const timer = setTimeout(done, 200)
      pageLeft.resolve = () => {
        clearTimeout(timer)
        done()
      }
    })
  },
})

router.beforeEach(async (to) => {
  if (!store.token) await tryProvaLogin()
  if (to.meta.public) return true
  if (to.meta.guest) return store.token ? '/' : true
  if (!store.token) return '/login'
  if (!store.user) {
    try {
      await refreshMe()
    } catch {
      return '/login'
    }
  }
  if (to.meta.admin && !store.user?.is_admin) return '/'
  if (to.meta.scorer && !(store.user?.can_scout && feature('scout'))) return '/'
  if (['/scommesse', '/classifica', '/obiettivi'].includes(to.path) && !feature('bets')) return '/'
  if ((['/figurine', '/bustine', '/scambi'].includes(to.path) || to.path.startsWith('/figurine/')) && !feature('stickers')) return '/'
  return true
})

// obiettivi sbloccati: controllo al cambio pagina (al massimo ogni 20 secondi)
router.afterEach(() => {
  checkAchievements()
})

// Dopo un aggiornamento dell'app i vecchi pezzi di pagina non esistono più: ricarico una volta.
router.onError((err, to) => {
  if (/dynamically imported module|Importing a module script failed/i.test(err?.message || '')) {
    window.location.assign(to.fullPath)
  }
})

export default router
