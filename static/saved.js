(() => {
  'use strict';
  const key = 'venti.saved.v1';
  const limit = 1000;
  let ids = [];
  let available = true;
  const feedback = document.querySelector('[data-save-feedback]');
  const tell = (message, error = false) => {
    if (!feedback) return;
    feedback.hidden = false;
    feedback.textContent = message;
    feedback.setAttribute('role', error ? 'alert' : 'status');
  };
  const read = () => {
    try {
      const raw = localStorage.getItem(key);
      const stored = raw === null ? { version: 1, ids: [] } : JSON.parse(raw);
      if (stored?.version !== 1 || !Array.isArray(stored.ids) || stored.ids.length > limit ||
          !stored.ids.every(id => typeof id === 'string' && /^[1-9]\d{0,14}$/.test(id))) throw new Error('Invalid agenda');
      ids = [...new Set(stored.ids)];
      available = true;
    } catch {
      available = false;
      tell('No pudimos acceder a tu agenda en este navegador. Tus datos guardados no se han cambiado.', true);
    }
    return [...ids];
  };
  const sync = () => {
    for (const button of document.querySelectorAll('[data-save-event]')) {
      const saved = ids.includes(button.dataset.saveEvent);
      button.hidden = false;
      button.disabled = !available;
      button.classList.toggle('is-saved', saved);
      button.setAttribute('aria-pressed', String(saved));
      button.setAttribute('aria-label', `${saved ? 'Quitar' : 'Guardar'} ${button.dataset.eventTitle} ${saved ? 'de' : 'en'} mi agenda`);
      const label = button.querySelector('[data-save-label]');
      if (label) label.textContent = saved ? 'Quitar de mi agenda' : 'Guardar en mi agenda';
    }
    for (const count of document.querySelectorAll('[data-saved-count]')) {
      count.textContent = ` (${ids.length})`;
      count.hidden = !ids.length || !available;
    }
  };
  const remap = aliases => {
    const current = read();
    if (!available) return;
    const next = [...new Set(current.map(id => aliases?.[id] || id))];
    if (JSON.stringify(current) === JSON.stringify(next)) return;
    try { localStorage.setItem(key, JSON.stringify({ version: 1, ids: next })); ids = next; }
    catch { tell('No pudimos actualizar tu agenda en este navegador.', true); }
  };
  window.VentiSaved = { read, sync, remap, available: () => available };
  document.addEventListener('click', event => {
    const button = event.target.closest('[data-save-event]');
    if (!button) return;
    read();
    if (!available) return sync();
    const id = button.dataset.saveEvent;
    if (!/^[1-9]\d{0,14}$/.test(id)) return;
    const wasSaved = ids.includes(id);
    if (!wasSaved && ids.length >= limit) return tell('Tu agenda está llena. Quita algún evento para guardar otro.', true);
    const next = wasSaved ? ids.filter(value => value !== id) : [...ids, id];
    try {
      localStorage.setItem(key, JSON.stringify({ version: 1, ids: next }));
      ids = next;
      tell(wasSaved ? 'Evento quitado de tu agenda.' : 'Evento guardado. Puedes verlo en Mi agenda.');
      sync();
      document.dispatchEvent(new CustomEvent('venti:saved-changed'));
    } catch {
      tell('No se pudo guardar el cambio. Revisa el espacio y los permisos de almacenamiento de tu navegador.', true);
    }
  });
  window.addEventListener('storage', event => {
    if (event.key !== key && event.key !== null) return;
    read(); sync();
    document.dispatchEvent(new CustomEvent('venti:saved-changed'));
  });
  window.addEventListener('pageshow', () => { read(); sync(); });
  document.addEventListener('venti:cards-rendered', sync);
  read(); sync();
})();
