(() => {
  'use strict';
  const isStatic = document.body.hasAttribute('data-static-site');
  const savedPage = document.querySelector('[data-saved-page]');
  const filters = document.getElementById('filters');
  if (!savedPage && (!isStatic || !filters)) return;
  const saved = window.VentiSaved;
  const plain = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const dateNumber = value => Date.parse(`${value}T00:00:00Z`) / 86400000;
  const dayString = number => new Date(number * 86400000).toISOString().slice(0, 10);
  const today = () => {
    const parts = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Lima', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date());
    const get = type => parts.find(part => part.type === type).value;
    return `${get('year')}-${get('month')}-${get('day')}`;
  };
  let dataset;
  let pending;
  const load = () => {
    if (dataset) return Promise.resolve(dataset);
    if (!pending) pending = fetch(document.body.dataset.catalogUrl, { credentials: 'same-origin' })
      .then(response => { if (!response.ok) throw new Error('catalog'); return response.json(); })
      .then(data => {
        if (data.version !== 1 || !Array.isArray(data.events)) throw new Error('catalog');
        dataset = data;
        return data;
      }).catch(error => { pending = undefined; throw error; });
    return pending;
  };
  const decorate = (item, agenda = false) => {
    const template = document.createElement('template');
    // This HTML is escaped by Django and comes from our same-origin public
    // catalogue. Query strings and browser storage never supply markup.
    template.innerHTML = item.card;
    const card = template.content.querySelector('.event-card');
    const day = today();
    const status = card.querySelector('.card-status');
    const live = card.querySelector('[data-live-day]');
    const happening = !['cancelled', 'postponed'].includes(item.status) && item.start <= day && item.end >= day;
    if (live) { live.hidden = !happening; live.textContent = item.start < day ? 'En curso' : 'Hoy'; }
    if (status) {
      if (item.status === 'cancelled') status.append(element('span', 'pill red', 'Cancelado'));
      else if (item.status === 'postponed') status.append(element('span', 'pill yellow', 'Reprogramado / por confirmar'));
      else if (agenda && item.end < day) status.append(element('span', 'pill neutral', 'Finalizado'));
      status.hidden = [...status.children].every(child => child.hidden);
    }
    if (agenda) {
      const heading = card.querySelector('h4');
      if (heading) {
        const replacement = element('h2');
        replacement.append(...heading.childNodes);
        heading.replaceWith(replacement);
      }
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
  const filterChips = params => {
    const target = document.querySelector('[data-filter-chips]');
    target.replaceChildren();
    const chips = element('div', 'active-filters');
    chips.setAttribute('aria-label', 'Filtros aplicados');
    chips.append(element('span', '', 'Tu búsqueda:'));
    const names = { q: 'Búsqueda', city: 'Ciudad', period: 'Fecha', mode: 'Modalidad', price: 'Precio', kind: 'Tipo', currency: 'Moneda', topic: 'Tema' };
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
  const renderFilters = async () => {
    const loading = document.querySelector('[data-catalog-loading]');
    try {
      const data = await load();
      const params = selectedQuery();
      populate(params);
      const day = today();
      const city = normalizeCity(last(params, 'city', 'Lima'));
      const query = last(params, 'q');
      const topics = params.getAll('topic');
      const period = last(params, 'period');
      const days = { today: 1, week: 7, month: 30 }[period];
      const mode = last(params, 'view', 'month') || 'month';
      const enumChoices = { mode: ['', 'onsite', 'online', 'hybrid'], price: ['', 'free', 'paid'], currency: ['', 'PEN'], period: ['', 'today', 'week', 'month'], view: ['', 'day', 'week', 'month'] };
      const valid = query.length <= 150 && city.length <= 100 &&
        Object.entries(enumChoices).every(([name, values]) => values.includes(last(params, name))) &&
        topics.every(value => [...filters.querySelectorAll('[name="topic"]')].some(input => input.value === value));
      const matches = valid ? data.events.filter(item => {
        if (item.end < day || ['cancelled', 'postponed'].includes(item.status)) return false;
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
      results.replaceChildren();
      const now = Date.now();
      const closing = matches.filter(item => item.registration_deadline && Date.parse(item.registration_deadline) >= now && Date.parse(item.registration_deadline) < now + 7 * 86400000)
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
        empty.append(element('h3', '', valid ? 'No encontramos eventos con esta búsqueda.' : 'Revisa los valores de los filtros.'), element('p', '', 'Prueba un tema más amplio, otra ciudad o quita algún filtro.'));
        const clear = element('a', 'button', 'Ver eventos en curso y próximos'); clear.href = location.pathname;
        empty.append(clear); results.append(empty);
      }
      const count = document.getElementById('results-count');
      const displayDay = new Intl.DateTimeFormat('es-PE', { day: 'numeric', month: 'long', timeZone: 'UTC' }).format(new Date(`${day}T00:00:00Z`));
      count.replaceChildren(element('strong', '', String(matches.length)), document.createTextNode(` evento${matches.length === 1 ? '' : 's'} encontrados desde `), element('strong', '', displayDay));
      filterChips(params);
      const fields = filters.querySelector('[data-static-filter-fields]'); if (fields) fields.disabled = false;
      for (const field of filters.elements) field.disabled = false;
      filters.removeAttribute('aria-busy');
      filters.querySelector('.search-submit span').textContent = 'Buscar eventos';
      filters.querySelector('.filter-pending').hidden = true;
      filters.querySelector('.clear-search').hidden = !last(params, 'q');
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
      renderFilters();
    });
    window.addEventListener('popstate', renderFilters);
    window.addEventListener('pageshow', renderFilters);
    renderFilters();
  }
})();
