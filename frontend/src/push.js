// Notifiche push: iscrizione del telefono/browser. Tutto facoltativo: se non è supportato, non succede niente.
import { api } from './api'

export function pushSupport() {
  if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) {
    const ios = /iphone|ipad|ipod/i.test(navigator.userAgent)
    return ios ? 'ios-install' : 'unsupported' // su iPhone funzionano solo con l'app aggiunta alla Home
  }
  return 'ok'
}

function keyBytes(base64) {
  const pad = '='.repeat((4 - (base64.length % 4)) % 4)
  const raw = atob((base64 + pad).replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from(raw, (c) => c.charCodeAt(0))
}

// il service worker può non partire (browser particolari, prima apertura): non aspetto all'infinito
function swReady(ms = 6000) {
  return Promise.race([
    navigator.serviceWorker.ready,
    new Promise((_, reject) => setTimeout(() => reject(new Error('no-sw')), ms)),
  ])
}

export async function pushStatus() {
  if (pushSupport() !== 'ok') return { support: pushSupport(), on: false, key: null }
  const { key } = await api('/push/key')
  let reg
  try {
    reg = await swReady()
  } catch {
    return { support: 'no-sw', on: false, key }
  }
  const sub = await reg.pushManager.getSubscription()
  return { support: 'ok', key, on: !!sub && Notification.permission === 'granted', permission: Notification.permission }
}

export async function enablePush() {
  const { key } = await api('/push/key')
  if (!key) throw new Error('Le notifiche non sono ancora attive sul server')
  const permission = await Notification.requestPermission()
  if (permission !== 'granted') throw new Error('Permesso negato: puoi riattivarlo dalle impostazioni del telefono')
  const reg = await swReady()
  const sub = (await reg.pushManager.getSubscription()) ||
    (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(key) }))
  await api('/push/subscribe', { method: 'POST', body: sub.toJSON() })
}

export async function disablePush() {
  const reg = await swReady()
  const sub = await reg.pushManager.getSubscription()
  if (sub) {
    await api('/push/unsubscribe', { method: 'POST', body: { endpoint: sub.endpoint } })
    await sub.unsubscribe()
  }
}
