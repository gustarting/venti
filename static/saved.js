(() => {
  'use strict';
  const key = 'venti.saved.v1';
  const limit = 1000;
  const validId = id => typeof id === 'string' && /^[1-9]\d{0,14}$/.test(id);
  let ids = [];
  let available = true;
  const toast = document.querySelector('[data-save-feedback]');
  const toastMessage = toast?.querySelector('[data-toast-message]');
  const toastActions = toast?.querySelector('[data-toast-actions]');
  let autoHide;
  let fade;
  const hide = () => {
    if (!toast) return;
    toast.classList.remove('is-visible');
    // Longer than the 160 ms fade, so the element leaves the accessibility tree afterwards.
    fade = setTimeout(() => { toast.hidden = true; }, 220);
  };
  const schedule = (delay) => { clearTimeout(autoHide); autoHide = setTimeout(hide, delay); };
  const tell = (message, { error = false, action } = {}) => {
    if (!toast) return;
    clearTimeout(fade);
    toastMessage.textContent = message;
    toastActions.replaceChildren(...(action ? [action] : []));
    toast.dataset.tone = error ? 'error' : 'ok';
    toast.setAttribute('role', error ? 'alert' : 'status');
    for (const icon of toast.querySelectorAll('[data-toast-icon]')) {
      icon.hidden = icon.dataset.toastIcon !== (error ? 'error' : 'ok');
    }
    toast.hidden = false;
    // Two frames so the opacity transition runs from the hidden state.
    requestAnimationFrame(() => requestAnimationFrame(() => toast.classList.add('is-visible')));
    schedule(error ? 8000 : 5000);
  };
  // The message stays while the pointer or focus is on it, so an action can be reached.
  toast?.addEventListener('mouseenter', () => clearTimeout(autoHide));
  toast?.addEventListener('focusin', () => clearTimeout(autoHide));
  toast?.addEventListener('mouseleave', () => schedule(2500));
  toast?.addEventListener('focusout', () => schedule(2500));
  const linkAction = (label, href) => {
    const link = document.createElement('a');
    link.href = href;
    link.textContent = label;
    return link;
  };
  const buttonAction = (label, onClick) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.addEventListener('click', onClick);
    return button;
  };
  const read = () => {
    try {
      const raw = localStorage.getItem(key);
      const stored = raw === null ? { version: 1, ids: [] } : JSON.parse(raw);
      if (stored?.version !== 1 || !Array.isArray(stored.ids) || stored.ids.length > limit ||
          !stored.ids.every(validId)) throw new Error('Invalid agenda');
      ids = [...new Set(stored.ids)];
      available = true;
    } catch {
      available = false;
      tell('No pudimos acceder a tu agenda en este navegador. Tus datos guardados no se han cambiado.', { error: true });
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
  const write = (next) => {
    try {
      localStorage.setItem(key, JSON.stringify({ version: 1, ids: next }));
      ids = next;
      return true;
    } catch {
      tell('No se pudo guardar el cambio. Revisa el espacio y los permisos de almacenamiento de tu navegador.', { error: true });
      return false;
    }
  };
  const remap = aliases => {
    const current = read();
    if (!available) return;
    const next = [...new Set(current.map(id => validId(aliases?.[id]) ? aliases[id] : id))];
    if (JSON.stringify(current) === JSON.stringify(next)) return;
    try { localStorage.setItem(key, JSON.stringify({ version: 1, ids: next })); ids = next; }
    catch { tell('No pudimos actualizar tu agenda en este navegador.', { error: true }); }
  };
  const announceSaved = () => tell('Guardado en Mi agenda', { action: linkAction('Ver', toast?.dataset.savedUrl || '/guardados/') });
  const changed = () => { sync(); document.dispatchEvent(new CustomEvent('venti:saved-changed')); };
  window.VentiSaved = { read, sync, remap, available: () => available };
  document.addEventListener('click', event => {
    const button = event.target.closest('[data-save-event]');
    if (!button) return;
    read();
    if (!available) return sync();
    const id = button.dataset.saveEvent;
    if (!validId(id)) return;
    const wasSaved = ids.includes(id);
    if (!wasSaved && ids.length >= limit) return tell('Tu agenda está llena. Quita algún evento para guardar otro.', { error: true });
    if (!write(wasSaved ? ids.filter(value => value !== id) : [...ids, id])) return;
    changed();
    if (wasSaved) {
      // Undo re-adds only this event to what is stored now, so changes from another tab survive.
      const undo = () => {
        read();
        if (!available) return;
        if (!ids.includes(id)) {
          if (ids.length >= limit) return tell('Tu agenda está llena. Quita algún evento para guardar otro.', { error: true });
          if (!write([...ids, id])) return;
        }
        changed();
        announceSaved();
      };
      tell('Quitado de Mi agenda', { action: buttonAction('Deshacer', undo) });
    } else {
      button.classList.add('just-saved');
      setTimeout(() => button.classList.remove('just-saved'), 400);
      announceSaved();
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
