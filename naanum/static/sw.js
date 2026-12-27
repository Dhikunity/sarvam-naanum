// Shows Naanum's notifications, even when the app is closed. It never keeps pages, so a new version always shows.

self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('push', (event) => {
  let message = {};
  try { message = event.data.json(); } catch { /* it must still show something, or the browser stops allowing messages */ }
  event.waitUntil(self.registration.showNotification(message.title ?? 'Naanum', {
    body: message.body ?? '', tag: message.tag, data: message.url ?? '/', icon: '/static/icons/icon-192.png', badge: '/static/icons/badge-96.png',
  }));
});

// It opens beside what is already there, so a voice being recorded is never lost.
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const home = self.location.origin, page = new URL(event.notification.data ?? '/', home);
  event.waitUntil(self.clients.openWindow(page.origin === home ? page.href : `${home}/`));
});
