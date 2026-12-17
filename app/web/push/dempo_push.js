/*
 * DEMPO Web Push helper (Part 4.4, ALRT-08). The app calls these; each returns a JSON string {ok, error, ...} and never throws.
 *   DempoPush.supported()            -> true when this browser can do push
 *   DempoPush.current()              -> the endpoint of this browser's subscription, or ''
 *   DempoPush.subscribe(publicKey)   -> asks permission, subscribes, returns {ok, endpoint, p256dh, auth}
 *   DempoPush.unsubscribe()          -> removes the subscription, returns {ok, endpoint}
 */
(function () {
  const b64 = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const key = (text) => {
    const pad = '='.repeat((4 - (text.length % 4)) % 4);
    const raw = atob((text + pad).replace(/-/g, '+').replace(/_/g, '/'));
    return Uint8Array.from(raw, (c) => c.charCodeAt(0));
  };
  const supported = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
  const registration = async () => (await navigator.serviceWorker.getRegistration()) || (await navigator.serviceWorker.register('sw.js'));
  const done = (obj) => JSON.stringify(Object.assign({ ok: true, error: null }, obj));
  const fail = (e) => JSON.stringify({ ok: false, error: String((e && e.message) || e) });

  async function current() {
    try {
      if (!supported()) return '';
      const sub = await (await navigator.serviceWorker.ready).pushManager.getSubscription();
      return sub ? sub.endpoint : '';
    } catch (_) { return ''; }
  }

  async function subscribe(publicKey) {
    try {
      if (!supported()) throw new Error('This browser cannot receive push notifications.');
      const permission = await Notification.requestPermission();
      if (permission !== 'granted') throw new Error('Notifications are not allowed for this site.');
      await registration();
      const reg = await navigator.serviceWorker.ready;
      const sub = (await reg.pushManager.getSubscription()) ||
        (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key(publicKey) }));
      return done({ endpoint: sub.endpoint, p256dh: b64(sub.getKey('p256dh')), auth: b64(sub.getKey('auth')) });
    } catch (e) { return fail(e); }
  }

  async function unsubscribe() {
    try {
      const sub = await (await navigator.serviceWorker.ready).pushManager.getSubscription();
      const endpoint = sub ? sub.endpoint : '';
      if (sub) await sub.unsubscribe();
      return done({ endpoint });
    } catch (e) { return fail(e); }
  }

  window.DempoPush = { supported, current, subscribe, unsubscribe };
})();
