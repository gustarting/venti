// Progressive enhancement. Search, filters and account actions also work without JS.
const header = document.querySelector('.site-header');
const menuToggle = header?.querySelector('.menu-toggle');
const navigation = document.getElementById('navigation-panel');
if (header && menuToggle && navigation) {
  const narrowNavigation = window.matchMedia('(max-width: 700px)');
  const setMenuOpen = (open) => {
    menuToggle.setAttribute('aria-expanded', String(open));
    navigation.hidden = narrowNavigation.matches && !open;
  };
  const syncNavigation = () => {
    // Keep all links available without JavaScript and after a viewport change.
    if (!narrowNavigation.matches && document.activeElement === menuToggle) {
      header.querySelector('.brand').focus();
    } else if (narrowNavigation.matches && navigation.contains(document.activeElement)) {
      menuToggle.hidden = false;
      menuToggle.focus();
    }
    menuToggle.hidden = !narrowNavigation.matches;
    setMenuOpen(false);
  };
  header.setAttribute('data-menu-enhanced', '');
  menuToggle.addEventListener('click', () => {
    setMenuOpen(menuToggle.getAttribute('aria-expanded') !== 'true');
  });
  header.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && menuToggle.getAttribute('aria-expanded') === 'true') {
      setMenuOpen(false);
      menuToggle.focus();
    }
  });
  document.addEventListener('click', (event) => {
    if (!header.contains(event.target)) setMenuOpen(false);
  });
  header.addEventListener('focusout', (event) => {
    if (!header.contains(event.relatedTarget)) setMenuOpen(false);
  });
  narrowNavigation.addEventListener('change', syncNavigation);
  window.addEventListener('pageshow', syncNavigation);
  syncNavigation();
}

const filters = document.getElementById('filters');
if (filters) {
  const query = filters.querySelector('[name="q"]');
  const clear = filters.querySelector('.clear-search');
  const pending = filters.querySelector('.filter-pending');
  const updateClear = () => { clear.hidden = !query.value; };
  query.addEventListener('input', updateClear);
  clear.addEventListener('click', () => { query.value = ''; updateClear(); query.focus(); });
  updateClear();
  filters.querySelector('.filter-disclosure').addEventListener('change', () => { pending.hidden = false; });
  filters.addEventListener('submit', () => {
    // Empty controls add no information to a shareable search URL.
    for (const field of filters.elements) {
      if (field.name && field.name !== 'city' && !field.value) field.disabled = true;
    }
    filters.setAttribute('aria-busy', 'true');
    filters.querySelector('.search-submit span').textContent = 'Buscando…';
  });
  window.addEventListener('pageshow', () => {
    filters.removeAttribute('aria-busy');
    filters.querySelector('.search-submit span').textContent = 'Buscar eventos';
    for (const field of filters.elements) field.disabled = false;
    updateClear();
  });
}
// Keep event information visible if a source removes or blocks its artwork.
const prepareArtwork = () => {
  for (const img of document.querySelectorAll('.event-image:not([data-fallback-ready])')) {
    img.setAttribute('data-fallback-ready', '');
    const fallback = () => { img.hidden = true; img.closest('.event-media')?.classList.remove('has-image'); };
    img.addEventListener('error', fallback);
    if (img.complete && !img.naturalWidth) fallback();
  }
};
prepareArtwork();
document.addEventListener('venti:cards-rendered', prepareArtwork);

// One entrance per event, grouped in threes in DOM order. Cards are never hidden:
// no JS, reduced motion and keyboard navigation all retain immediate access.
if ('IntersectionObserver' in window && 'animate' in Element.prototype) {
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const played = new WeakSet();
  const groups = new Map();
  const activeAnimations = new Map();
  const registerCards = () => {
    groups.clear();
    let groupNumber = 0;
    for (const [card, animation] of activeAnimations) if (!card.isConnected) animation.cancel();
    for (const grid of document.querySelectorAll('.event-grid')) {
      [...grid.querySelectorAll('.event-card')].forEach((card, index) => {
        if (index % 3 === 0) groupNumber += 1;
        groups.set(card, groupNumber);
      });
    }
  };
  registerCards();
  const observer = new IntersectionObserver((entries) => {
    const visible = new Set(entries.filter(entry => entry.isIntersecting).map(entry => entry.target));
    const positions = new Map();
    // Iterate the source order, independent of observer callback ordering.
    for (const [card, group] of groups) {
      if (!visible.has(card) || played.has(card)) continue;
      played.add(card);
      observer.unobserve(card);
      if (reducedMotion.matches || card.contains(document.activeElement)) continue;
      const position = positions.get(group) || 0;
      positions.set(group, position + 1);
      const animation = card.animate([
        { opacity: .6, transform: 'translateY(12px)' },
        { opacity: 1, transform: 'translateY(0)' },
      ], { duration: 440, delay: position * 70, easing: 'cubic-bezier(.16, 1, .3, 1)', fill: 'backwards' });
      activeAnimations.set(card, animation);
      const clearAnimation = () => activeAnimations.delete(card);
      animation.addEventListener('finish', clearAnimation, { once: true });
      animation.addEventListener('cancel', clearAnimation, { once: true });
    }
  }, { threshold: .08 });
  const syncMotion = () => {
    observer.disconnect();
    if (reducedMotion.matches) {
      for (const animation of activeAnimations.values()) animation.cancel();
      activeAnimations.clear();
    } else {
      for (const card of groups.keys()) {
        if (!played.has(card)) observer.observe(card);
      }
    }
  };
  document.addEventListener('focusin', (event) => {
    const card = event.target.closest('.event-card');
    if (card) {
      played.add(card);
      observer.unobserve(card);
      activeAnimations.get(card)?.cancel();
    }
  });
  document.addEventListener('venti:cards-rendered', () => { registerCards(); syncMotion(); });
  reducedMotion.addEventListener('change', syncMotion);
  syncMotion();
}
