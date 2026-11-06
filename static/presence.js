// Browser presence is shared across routes and tabs by a signed HttpOnly cookie.
(() => {
  const widget = document.querySelector('[data-active-visitors]');
  if (!widget) return;
  const count = widget.querySelector('[data-presence-count]');
  const label = widget.querySelector('[data-presence-label]');
  const interval = Number(widget.dataset.refreshMs) || 10000;
  const numbers = new Intl.NumberFormat('es-PE');
  let timer;
  let controller;
  let suspended = false;

  const available = () => !suspended && document.visibilityState === 'visible';
  const csrfToken = () => {
    const prefix = widget.dataset.csrfCookie + '=';
    const cookie = document.cookie.split(';').map(value => value.trim()).find(value => value.startsWith(prefix));
    return cookie ? decodeURIComponent(cookie.slice(prefix.length)) : widget.dataset.csrfToken;
  };
  const disconnected = () => {
    count.textContent = '—';
    label.textContent = navigator.onLine ? 'Sin datos' : 'Sin conexión';
    widget.classList.remove('is-connected');
    widget.title = 'El recuento no está disponible. Se volverá a intentar automáticamente.';
    widget.hidden = false;
  };
  const refresh = async () => {
    if (!available() || controller) return;
    clearTimeout(timer);
    if (!navigator.onLine || !navigator.cookieEnabled) {
      disconnected();
      timer = setTimeout(refresh, interval);
      return;
    }
    controller = new AbortController();
    const timeout = setTimeout(() => controller?.abort(), 6000);
    try {
      const response = await fetch(widget.dataset.endpoint, {
        method: 'POST',
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        headers: { 'X-CSRFToken': csrfToken(), 'Content-Type': 'application/json' },
        body: '{}',
        signal: controller.signal,
      });
      if (!response.ok) throw new Error('Presence unavailable');
      const data = await response.json();
      if (!Number.isSafeInteger(data.active) || data.active < 0) throw new Error('Invalid presence count');
      if (!available()) return;
      const text = numbers.format(data.active);
      if (count.textContent !== text) count.textContent = text;
      if (label.textContent !== 'en línea') label.textContent = 'en línea';
      widget.classList.add('is-connected');
      widget.title = `Visitantes activos en todo Venti durante los últimos ${data.active_seconds} segundos. Actualización cada ${data.refresh_seconds} segundos.`;
      widget.hidden = false;
    } catch {
      if (available()) disconnected();
    } finally {
      clearTimeout(timeout);
      controller = null;
      if (available()) timer = setTimeout(refresh, interval);
    }
  };
  const pause = () => {
    clearTimeout(timer);
    controller?.abort();
  };
  document.addEventListener('visibilitychange', () => {
    if (available()) refresh(); else pause();
  });
  window.addEventListener('pagehide', () => { suspended = true; pause(); });
  window.addEventListener('pageshow', () => { suspended = false; refresh(); });
  window.addEventListener('online', refresh);
  window.addEventListener('offline', () => { pause(); if (available()) disconnected(); });
  refresh();
})();
