(() => {
  'use strict';
  const isStatic = document.body.hasAttribute('data-static-site');
  const savedPage = document.querySelector('[data-saved-page]');
  const filters = document.getElementById('filters');
  if (!savedPage && !filters) return;
  const saved = window.VentiSaved;
  if (isStatic && filters) {
    // Without JavaScript the static form stays disabled; with it, typing works at once.
    const fields = filters.querySelector('[data-static-filter-fields]');
    if (fields) fields.disabled = false;
    filters.addEventListener('input', () => { filters.dataset.touched = ''; }, { once: true });
  }
  const plain = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const dateNumber = value => Date.parse(`${value}T00:00:00Z`) / 86400000;
  const dayString = number => new Date(number * 86400000).toISOString().slice(0, 10);
  const eventPath = value => typeof value === 'string' && /^\/eventos\/[a-zA-Z0-9_-]+\/$/.test(value);
  const httpsLink = value => {
    if (typeof value !== 'string' || !/^https:\/\//i.test(value) || /[\s\\]/.test(value)) return false;
    try {
      const url = new URL(value);
      return url.protocol === 'https:' && !url.username && !url.password && !url.port;
    } catch { return false; }
  };
  const imageLink = value => typeof value === 'string' &&
    (/^\/static\/event-images\/[\da-f]+-\d+(?:\.[\da-f]+)?\.webp$/.test(value) || httpsLink(value));
  const fetchJSON = async path => {
    const response = await fetch(path, { mode: 'same-origin', redirect: 'error', credentials: 'omit' });
    if (!response.ok || !/^application\/json\b/i.test(response.headers.get('Content-Type') || '')) {
      throw new Error('Respuesta de catálogo inválida');
    }
    return response.json();
  };
  const today = () => {
    const parts = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Lima', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date());
    const get = type => parts.find(part => part.type === type).value;
    return `${get('year')}-${get('month')}-${get('day')}`;
  };
  const setupSuggestions = () => {
    const input = filters.elements.namedItem('q');
    const list = document.getElementById('suggestions');
    const count = document.getElementById('suggestions-count');
    const shortDate = new Intl.DateTimeFormat('es-PE', {
      weekday: 'short', day: 'numeric', month: 'short', timeZone: 'America/Lima',
    });
    const fullDate = new Intl.DateTimeFormat('es-PE', {
      day: 'numeric', month: 'short', year: 'numeric', timeZone: 'America/Lima',
    });
    const cleanPart = (parts, type) => (parts.find(part => part.type === type)?.value || '').replace(/\.$/, '').toLowerCase();
    const formatSuggestionDate = (start, end, day) => {
      if (start <= day && end >= day) return { text: 'En curso', live: true };
      // Use midday UTC so the calendar date stays unchanged in America/Lima (UTC-5).
      const date = new Date(`${start}T12:00:00Z`);
      const diff = dateNumber(start) - dateNumber(day);
      if (diff <= 30) {
        const parts = shortDate.formatToParts(date);
        return { text: `${cleanPart(parts, 'weekday')} ${cleanPart(parts, 'day')} ${cleanPart(parts, 'month')}`, live: false };
      }
      const parts = fullDate.formatToParts(date);
      return { text: `${cleanPart(parts, 'day')} ${cleanPart(parts, 'month')} ${cleanPart(parts, 'year')}`, live: false };
    };
    const highlightTitle = (title, rawQuery) => {
      const fragment = document.createDocumentFragment();
      const text = String(title || '');
      const query = plain(rawQuery).trim();
      if (!query) {
        fragment.append(document.createTextNode(text));
        return fragment;
      }
      // Map each normalized UTF-16 unit back to its original range in title.
      let norm = '';
      const map = [];
      let offset = 0;
      for (const char of text) {
        const start = offset;
        const end = offset + char.length;
        offset = end;
        const stripped = char.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
        if (!stripped) {
          if (map.length) map[map.length - 1].end = end;
          continue;
        }
        for (let i = 0; i < stripped.length; i += 1) map.push({ start, end });
        norm += stripped;
      }
      const terms = norm.includes(query)
        ? [query]
        : [...new Set(query.split(/\s+/).filter(Boolean))];
      const ranges = [];
      for (const term of terms) {
        let from = 0;
        while (from <= norm.length - term.length) {
          const idx = norm.indexOf(term, from);
          if (idx === -1) break;
          ranges.push([map[idx].start, map[idx + term.length - 1].end]);
          from = idx + term.length;
        }
      }
      if (!ranges.length) {
        fragment.append(document.createTextNode(text));
        return fragment;
      }
      ranges.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
      const merged = [ranges[0]];
      for (let i = 1; i < ranges.length; i += 1) {
        const last = merged[merged.length - 1];
        if (ranges[i][0] <= last[1]) last[1] = Math.max(last[1], ranges[i][1]);
        else merged.push(ranges[i]);
      }
      let cursor = 0;
      for (const [start, end] of merged) {
        if (start > cursor) fragment.append(document.createTextNode(text.slice(cursor, start)));
        fragment.append(element('mark', 'suggestion-match', text.slice(start, end)));
        cursor = end;
      }
      if (cursor < text.length) fragment.append(document.createTextNode(text.slice(cursor)));
      return fragment;
    };
    const formatSuggestionTitle = title => String(title || '').replace(/\(\s*sesi(?:ó|o\u0301|o)n\s+gratuita\s*\)/gi, '(gratuita)');
    let index = [];
    let selected = -1;
    const close = () => {
      list.children[selected]?.removeAttribute('aria-selected');
      selected = -1;
      input.removeAttribute('aria-activedescendant');
      input.setAttribute('aria-expanded', 'false');
      list.hidden = true;
      list.replaceChildren();
      count.textContent = '';
    };
    const render = () => {
      close();
      const text = plain(input.value).trim();
      if (!text || !index.length) return;
      const words = text.split(/\s+/);
      const day = today();
      const rank = item => item.title.startsWith(text) ? 0 : item.title.includes(text) ? 1 : 2;
      const matches = index.filter(item => item.end >= day && words.every(word => item.search.includes(word)));
      matches.sort((a, b) => rank(a) - rank(b));
      count.textContent = matches.length === 1 ? '1 coincidencia' : `${matches.length} coincidencias`;
      if (!matches.length) return;
      list.replaceChildren(...matches.map(item => {
        const formatted = formatSuggestionDate(item.start, item.end, day);
        item.dateNode.textContent = formatted.text;
        item.dateNode.classList.toggle('is-live', formatted.live);
        item.titleNode.replaceChildren(highlightTitle(item.rawTitle, input.value));
        return item.link;
      }));
      list.hidden = false;
      list.scrollTop = 0;
      input.setAttribute('aria-expanded', 'true');
    };
    // Fetch once, independently of the much larger catalogue of event cards.
    fetchJSON(list.dataset.url)
      .then(items => {
        index = items.filter(item => eventPath(item?.url)).map((item, i) => {
          const link = element('a', 'suggestion');
          link.href = item.url;
          link.id = `suggestion-${i}`;
          link.tabIndex = -1;
          link.setAttribute('role', 'option');
          const dateNode = element('span', 'suggestion-date');
          const titleNode = element('span', 'suggestion-title');
          link.append(dateNode, titleNode);
          return {
            link,
            dateNode,
            titleNode,
            rawTitle: formatSuggestionTitle(item.title),
            start: item.start,
            end: item.end,
            title: plain(item.title),
            search: plain(item.search),
          };
        });
        if (document.activeElement === input) render();
      })
      .catch(() => { /* A failed index must not prevent a normal form search. */ });

    input.addEventListener('input', render);
    input.addEventListener('focus', render);
    input.addEventListener('blur', close);
    list.addEventListener('mousedown', event => event.preventDefault());
    filters.addEventListener('submit', close);
    window.addEventListener('popstate', close);
    window.addEventListener('pagehide', close);
    input.addEventListener('keydown', event => {
      if (event.isComposing) return;
      if (event.key === 'Escape' && !list.hidden) {
        event.preventDefault();
        close();
      } else if (event.key === 'Enter' && selected >= 0) {
        event.preventDefault();
        list.children[selected].click();
      } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
        if (list.hidden) render();
        if (list.hidden) return;
        event.preventDefault();
        list.children[selected]?.removeAttribute('aria-selected');
        const size = list.children.length;
        if (event.key === 'ArrowDown') selected = (selected + 1) % size;
        else selected = selected <= 0 ? size - 1 : selected - 1;
        const active = list.children[selected];
        active.setAttribute('aria-selected', 'true');
        input.setAttribute('aria-activedescendant', active.id);
        active.scrollIntoView({ block: 'nearest' });
      }
    });
  };
  if (filters) setupSuggestions();
  let dataset;
  let pending;
  const load = () => {
    if (dataset) return Promise.resolve(dataset);
    if (!pending) pending = fetchJSON(document.body.dataset.catalogUrl)
      .then(data => {
        if (data.version !== 2 || !Array.isArray(data.events)) throw new Error('catalog');
        data.events = data.events.filter(item => eventPath(item?.url) &&
          /^[1-9]\d{0,14}$/.test(item.id) && Array.isArray(item.display?.tags));
        dataset = data;
        return data;
      }).catch(error => { pending = undefined; throw error; });
    return pending;
  };
  const decorate = (item, agenda = false) => {
    // Clone the same template Django uses for the server-rendered agenda.
    const card = document.getElementById('catalogue-card').content.firstElementChild.cloneNode(true);
    const display = item.display;
    card.dataset.eventId = item.id;
    const media = card.querySelector('.event-media');
    media.dataset.kind = item.kind;
    const icon = media.querySelector('.media-fallback use');
    const symbol = item.kind === 'other' || !/^[a-z_]+$/.test(item.kind) ? 'calendar' : 'kind-' + item.kind;
    icon.setAttribute('href', icon.getAttribute('href').split('#')[0] + '#' + symbol);
    const kind = media.querySelector('.poster-kind');
    if (item.kind === 'other') kind.remove();
    else kind.textContent = display.kind;
    const image = media.querySelector('img');
    if (imageLink(display.image)) {
      media.classList.add('has-image');
      if (display.srcset && display.srcset.split(/,\s+/).every(candidate => {
        const match = candidate.match(/^(\S+) (\d+)w$/);
        return match && imageLink(match[1]);
      })) {
        image.sizes = '(max-width: 560px) calc(100vw - 40px), (max-width: 900px) calc((100vw - 72px) / 2), 400px';
        image.srcset = display.srcset;
      }
      image.src = display.image;
    } else image.remove();
    const mode = media.querySelector('.media-mode');
    const [pin, globe] = mode.querySelectorAll('svg');
    if (item.mode === 'online') pin.remove();
    else if (item.mode !== 'hybrid') globe.remove();
    mode.append(display.mode);
    const time = card.querySelector('time');
    time.dateTime = item.start;
    time.textContent = display.date;
    const bookmark = card.querySelector('[data-save-event]');
    bookmark.dataset.saveEvent = item.id;
    bookmark.dataset.eventTitle = item.title;
    bookmark.setAttribute('aria-label', `Guardar ${item.title} en mi agenda`);
    const title = card.querySelector('.card-title-link');
    title.href = item.url;
    title.textContent = item.title;
    card.querySelector('.organizer').textContent = display.organizer;
    if (item.mode === 'online') card.querySelector('.card-meta').remove();
    else card.querySelector('.card-meta span').textContent = display.location;
    card.querySelector('.card-tags').replaceChildren(...display.tags.map(tag => element('span', 'tag', tag)));
    const price = card.querySelector('.price');
    price.textContent = display.price;
    price.classList.toggle('free', item.price === 'free');
    const register = card.querySelector('.card-register');
    if (display.can_register && httpsLink(item.registration_url)) {
      register.href = item.registration_url;
      const label = display.open ? 'Inscribirme' : 'Ver convocatoria';
      register.replaceChildren(label + ' ', register.querySelector('svg'));
      register.setAttribute('aria-label', `${label} ${display.open ? 'en' : 'de'} ${item.title} (abre el sitio del organizador)`);
    } else register.remove();
    const day = today();
    const status = card.querySelector('.card-status');
    const live = card.querySelector('[data-live-day]');
    const happening = !['cancelled', 'postponed'].includes(item.status) && item.start <= day && item.end >= day;
    if (live) { live.hidden = !happening; live.textContent = item.start < day ? 'En curso' : 'Hoy'; }
    if (status) {
      if (display.range) {
        const range = element('span', 'pill event-date-range', display.range);
        range.title = display.range_hint;
        status.prepend(range);
      }
      if (item.status === 'tentative') status.append(element('span', 'pill yellow', 'Fecha tentativa'));
      if (display.registration) status.append(element('span', 'pill yellow', display.registration));
      if (item.status === 'cancelled') status.append(element('span', 'pill red', 'Cancelado'));
      else if (item.status === 'postponed') status.append(element('span', 'pill yellow', 'Reprogramado / por confirmar'));
      else if (agenda && item.end < day) status.append(element('span', 'pill neutral', 'Finalizado'));
      status.hidden = [...status.children].every(child => child.hidden);
    }
    return card;
  };
  const rendered = () => document.dispatchEvent(new CustomEvent('venti:cards-rendered'));
  const renderSaved = async () => {
    const ids = saved.read();
    const loading = savedPage.querySelector('[data-saved-loading]');
    const results = savedPage.querySelector('[data-saved-results]');
    const empty = savedPage.querySelector('[data-saved-empty]');
    const missing = savedPage.querySelector('[data-saved-missing]');
    if (!saved.available()) { loading.hidden = true; empty.hidden = true; results.replaceChildren(); return; }
    if (!ids.length) { loading.hidden = true; empty.hidden = false; missing.hidden = true; results.replaceChildren(); return; }
    try {
      const data = await load();
      const current = saved.read();
      const byId = new Map(data.events.map(item => [item.id, item]));
      const resolve = id => data.aliases?.[id] || id;
      const selected = [...new Set(current.map(resolve))].map(id => byId.get(id)).filter(Boolean);
      selected.sort((a, b) => a.start.localeCompare(b.start) || a.title.localeCompare(b.title));
      if (current.some(id => resolve(id) !== id)) saved.remap?.(data.aliases);
      results.replaceChildren(...selected.map(item => decorate(item, true)));
      empty.hidden = selected.length > 0;
      missing.hidden = selected.length === current.length;
      loading.hidden = true;
      savedPage.setAttribute('data-catalog-ready', '');
      rendered();
    } catch {
      loading.hidden = false;
      loading.textContent = 'No pudimos cargar los eventos. Recarga la página para intentarlo otra vez; tus guardados se conservan.';
      empty.hidden = true;
    }
  };
  const last = (params, name, fallback = '') => params.getAll(name).at(-1) ?? fallback;
  const normalizeCity = value => {
    const alias = { cuzco: 'Cusco', callao: 'Lima' }[plain(value).trim()];
    return alias || [...document.querySelectorAll('#city option')].find(option => plain(option.value) === plain(value).trim())?.value || value;
  };
  const selectedQuery = () => new URLSearchParams(location.search);
  const populate = params => {
    for (const field of filters.elements) {
      if (!field.name) continue;
      if (field.type === 'checkbox') field.checked = params.getAll(field.name).includes(field.value);
      else {
        const value = last(params, field.name, field.name === 'city' ? 'Lima' : field.name === 'view' ? 'month' : '');
        field.value = field.name === 'city' ? normalizeCity(value) : value;
      }
    }
  };
  const names = { q: 'Búsqueda', city: 'Ciudad', period: 'Fecha', duration: 'Duración', mode: 'Modalidad', price: 'Precio', kind: 'Tipo', currency: 'Moneda', topic: 'Tema' };
  const filterChips = params => {
    const target = document.querySelector('[data-filter-chips]');
    target.replaceChildren();
    const chips = element('div', 'active-filters');
    chips.setAttribute('aria-label', 'Filtros aplicados');
    chips.append(element('span', '', 'Tu búsqueda:'));
    let count = 0;
    for (const [name, value] of params) {
      if (!names[name] || !value) continue;
      let display = value;
      const field = filters.elements.namedItem(name);
      if (field?.tagName === 'SELECT') display = [...field.options].find(option => option.value === value)?.textContent || value;
      if (name === 'topic') display = [...filters.querySelectorAll('[name="topic"]')].find(input => input.value === value)?.parentElement.textContent.trim() || value;
      const remove = new URLSearchParams(params);
      remove.delete(name);
      if (name === 'topic') for (const other of params.getAll(name)) if (other !== value) remove.append(name, other);
      const label = `${names[name]}: ${display}`;
      const link = element('a', 'filter-chip', label);
      const close = document.querySelector('.clear-search svg');
      if (close) link.append(close.cloneNode(true));
      link.href = `${location.pathname}?${remove}#agenda`;
      link.setAttribute('aria-label', `Quitar ${label}`);
      chips.append(link);
      count += 1;
    }
    if (count) {
      const clear = element('a', 'clear-all', 'Limpiar todo');
      clear.href = `${location.pathname}#agenda`;
      chips.append(clear); target.append(chips);
    }
  };
  const renderFilters = async ({ animate = false } = {}) => {
    const loading = document.querySelector('[data-catalog-loading]');
    try {
      const data = await load();
      const params = selectedQuery();
      // The first render must not overwrite what the visitor typed while the catalogue loaded.
      if (document.body.hasAttribute('data-catalog-ready') || !('touched' in filters.dataset)) populate(params);
      const day = today();
      const city = normalizeCity(last(params, 'city', 'Lima'));
      const query = last(params, 'q');
      const topics = params.getAll('topic');
      const period = last(params, 'period');
      const duration = last(params, 'duration');
      const days = { today: 1, week: 7, month: 30 }[period];
      const mode = last(params, 'view', 'month') || 'month';
      const enumChoices = { mode: ['', 'onsite', 'online', 'hybrid'], price: ['', 'free', 'paid'], currency: ['', 'PEN'], period: ['', 'today', 'week', 'month'], duration: ['', 'ongoing'], view: ['', 'day', 'week', 'month'] };
      const valid = query.length <= 150 && city.length <= 100 &&
        Object.entries(enumChoices).every(([name, values]) => values.includes(last(params, name))) &&
        topics.every(value => [...filters.querySelectorAll('[name="topic"]')].some(input => input.value === value));
      const matches = valid ? data.events.filter(item => {
        if (item.end < day || ['cancelled', 'postponed'].includes(item.status)) return false;
        const longEvent = item.long_duration ?? (dateNumber(item.end) - dateNumber(item.start) + 1 > 7);
        if (longEvent !== (duration === 'ongoing')) return false;
        if (city && item.city !== city && !(item.city === '' && item.mode === 'online')) return false;
        if (topics.length && !topics.some(topic => item.topics.includes(topic))) return false;
        for (const name of ['mode', 'price', 'kind', 'currency']) if (last(params, name) && item[name] !== last(params, name)) return false;
        if (days && dateNumber(item.start) >= dateNumber(day) + days) return false;
        return plain(query).trim().split(/\s+/).every(word => plain(item.search).includes(word));
      }) : [];
      const results = document.querySelector('[data-event-results]');
      const groups = new Map();
      for (const item of matches) {
        let group = item.start < day ? day : item.start;
        if (mode === 'month') group = `${group.slice(0, 7)}-01`;
        if (mode === 'week') group = dayString(dateNumber(group) - (new Date(`${group}T00:00:00Z`).getUTCDay() + 6) % 7);
        if (!groups.has(group)) groups.set(group, []);
        groups.get(group).push(item);
      }
      if (animate) {
        results.setAttribute('data-animate', '');
        setTimeout(() => results.removeAttribute('data-animate'), 220);
      }
      results.replaceChildren();
      const now = Date.now();
      const closing = matches.filter(item => httpsLink(item.registration_url) && item.registration_deadline && Date.parse(item.registration_deadline) >= now && Date.parse(item.registration_deadline) < now + 7 * 86400000)
        .sort((a, b) => a.registration_deadline.localeCompare(b.registration_deadline)).slice(0, 3);
      if (closing.length) {
        const panel = element('div', 'closing-panel');
        panel.append(element('strong', '', 'Inscripciones que cierran pronto'));
        for (const item of closing) {
          const link = element('a', '', item.title);
          link.href = item.registration_url; link.target = '_blank'; link.rel = 'noopener noreferrer';
          link.append(element('span', '', new Intl.DateTimeFormat('es-PE', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Lima' }).format(new Date(item.registration_deadline))));
          panel.append(link);
        }
        results.append(panel);
      }
      for (const [group, items] of groups) {
        const date = new Date(`${group}T00:00:00Z`);
        const options = mode === 'month' ? { month: 'long', year: 'numeric' } : { weekday: mode === 'day' ? 'long' : undefined, day: 'numeric', month: 'long' };
        let label = new Intl.DateTimeFormat('es-PE', { ...options, timeZone: 'UTC' }).format(date);
        label = mode === 'week' ? `Semana del ${label}` : label[0].toUpperCase() + label.slice(1);
        const section = element('section', 'event-group'); section.setAttribute('aria-label', label);
        const heading = element('div', 'month-heading');
        heading.append(element('h3', '', label), element('span', '', `${items.length} evento${items.length === 1 ? '' : 's'}`));
        const grid = element('div', 'event-grid'); grid.append(...items.map(item => decorate(item)));
        section.append(heading, grid); results.append(section);
      }
      if (!matches.length) {
        const empty = element('div', 'empty-state');
        const filtered = [...params].some(([name, value]) => value && names[name]);
        if (!valid) empty.append(element('h3', '', 'Revisa los valores de los filtros.'), element('p', '', 'Alguno de los filtros de la dirección no es válido.'));
        else if (filtered) empty.append(element('h3', '', 'No encontramos eventos con esta búsqueda.'), element('p', '', 'Prueba con otro tema, otra ciudad o quita algún filtro.'));
        else empty.append(element('h3', '', 'No hay eventos próximos.'), element('p', '', 'Vuelve a revisar más tarde.'));
        if (!valid || filtered) {
          const clear = element('a', 'button', 'Quitar filtros'); clear.href = location.pathname;
          empty.append(clear);
        }
        results.append(empty);
      }
      const count = document.getElementById('results-count');
      const displayDay = new Intl.DateTimeFormat('es-PE', { day: 'numeric', month: 'long', timeZone: 'UTC' }).format(new Date(`${day}T00:00:00Z`));
      count.replaceChildren(element('strong', '', String(matches.length)), document.createTextNode(` evento${matches.length === 1 ? '' : 's'} · desde el `), element('strong', '', displayDay));
      filterChips(params);
      const fields = filters.querySelector('[data-static-filter-fields]'); if (fields) fields.disabled = false;
      for (const field of filters.elements) field.disabled = false;
      filters.removeAttribute('aria-busy');
      filters.querySelector('.search-submit span').textContent = 'Buscar eventos';
      filters.querySelector('.filter-pending').hidden = true;
      filters.querySelector('.clear-search').hidden = !filters.elements.namedItem('q').value;
      if (loading) loading.hidden = true;
      document.body.setAttribute('data-catalog-ready', '');
      rendered();
    } catch {
      if (loading) { loading.hidden = false; loading.textContent = 'No pudimos cargar los filtros. Recarga la página para intentarlo otra vez.'; }
    }
  };
  if (savedPage) {
    renderSaved();
    document.addEventListener('venti:saved-changed', renderSaved);
    window.addEventListener('pageshow', renderSaved);
  }
  if (isStatic && filters) {
    filters.addEventListener('submit', event => {
      event.preventDefault();
      const params = new URLSearchParams(new FormData(filters));
      history.pushState(null, '', `${location.pathname}?${params}#agenda`);
      renderFilters({ animate: true });
    });
    window.addEventListener('popstate', () => renderFilters({ animate: true }));
    // The first render is the direct call below; pageshow only matters when restored from the back/forward cache.
    window.addEventListener('pageshow', event => { if (event.persisted) renderFilters(); });
    renderFilters();
  }
})();
