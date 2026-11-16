import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  // niente mappe del codice né messaggi di debug nell'app pubblicata: chi guarda il browser vede solo codice compresso
  build: { sourcemap: false },
  esbuild: { drop: ['console', 'debugger'] },
  plugins: [
    vue(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.png', 'apple-touch-icon.png'],
      manifest: {
        name: 'FantaGazze',
        short_name: 'FantaGazze',
        description: 'Le scommesse a punti della squadra',
        lang: 'it',
        theme_color: '#7a1f2b',
        background_color: '#7a1f2b',
        display: 'standalone',
        start_url: '/',
        icons: [
          { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: 'icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        navigateFallbackDenylist: [/^\/api\//],
        importScripts: ['push-handler.js'], // notifiche push (public/push-handler.js)
        runtimeCaching: [{ urlPattern: /\/api\//, handler: 'NetworkOnly' }],
      },
    }),
  ],
  server: {
    port: 5173,
    proxy: { '/api': 'http://127.0.0.1:5001' },
  },
})
