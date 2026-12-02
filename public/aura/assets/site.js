(function () {
  'use strict';
  const DATA = JSON.parse(document.querySelector('#site-data').textContent);
  const config = DATA.business;
  const money = new Intl.NumberFormat('pl-PL', {style: 'currency', currency: 'PLN'});
  const dateLabel = value => new Intl.DateTimeFormat('pl-PL', {dateStyle: 'medium', timeZone: 'Europe/Warsaw'}).format(new Date(value));
  const normalize = value => String(value).toLocaleLowerCase('pl').replace(/ł/g, 'l').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const ownScript = document.currentScript;
  const scriptUrl = ownScript?.src;
  const rootUrl = scriptUrl ? new URL('../', scriptUrl) : new URL(ownScript?.dataset.auraRoot || '.', location.href);
  const url = value => /^(https:|data:image\/)/.test(value) ? value : new URL(value, rootUrl).href;
  const el = (tag, text, attrs = {}) => {
    const node = document.createElement(tag);
    if (text !== null && text !== undefined) node.textContent = text;
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
    return node;
  };
  let cleanups = [], cachedPrices = null;

  function themeUI() {
    const theme = document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
    const design = window.AuraDesign.current;
    // Both home compositions are available for comparison, with a single H1.
    // Swap only the heading tag; keep its children and attributes intact.
    const composition = {'contrast-indigo':'contrast','contrast-statuario':'contrast','indigo-aurum':'indigo','indigo-platinum':'indigo','indigo-graphite':'indigo'}[design] || design;
    const activeHome = theme === 'light' && ['contrast','indigo'].includes(composition) ? composition : 'classic';
    document.querySelectorAll('[data-home-heading]').forEach(heading => {
      const active = heading.dataset.homeHeading === activeHome;
      const tag = active ? 'H1' : 'H2';
      if (heading.tagName === tag) return;
      const replacement = document.createElement(tag);
      for (const attribute of heading.attributes) replacement.setAttribute(attribute.name, attribute.value);
      replacement.append(...heading.childNodes);
      heading.replaceWith(replacement);
    });
    const descriptions = {
      aura: 'AURA · Lawenda, turkus i złoto.',
      pearl: 'Perła · Opalizująca biel, mglisty błękit i platyna.',
      mineral: 'Minerał · Szałwia, jasny kamień i szampańskie złoto.',
      silk: 'Jedwab · Kość słoniowa, pudrowy róż i szczotkowana miedź.',
      aurevia: 'Aurevia · Granat, kobalt i biel z ciepłym złotem.',
      contrast: 'AURA + · Mocniejszy kontrast. Nowy układ całej witryny.',
      indigo: 'Indygo · Niebieski fiolet, biel i monochromatyczne fotografie.',
      'aura-indigo': 'AURA Indygo · Układ AURY, gradienty turkusu, niebieskiego i fioletu.',
      'contrast-indigo': 'AURA+ Indygo · Układ AURY+, paleta Indygo i jasne powierzchnie.',
      'aura-carrara': 'AURA Carrara · Biały marmur, ciepłe złoto i delikatne srebro.',
      'contrast-statuario': 'AURA+ Statuario · Szaro-biały marmur, platynowe srebro i złote detale.',
      'indigo-aurum': 'Indygo Aurum · Kremowe gradienty, polerowane złoto i srebrne detale.',
      'indigo-platinum': 'Indygo Platinum · Chłodna biel, chrom i stonowane srebrne gradienty.',
      'indigo-graphite': 'Indygo Graphite · Grafitowa stal, złoto i jasne, czytelne powierzchnie.'
    };
    document.querySelectorAll('[data-theme-choice]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.themeChoice === theme));
    });
    document.querySelectorAll('[data-design-choice]').forEach(button => {
      button.setAttribute('aria-pressed', String(theme === 'light' && button.dataset.designChoice === design));
    });
    const description = document.querySelector('[data-design-description]');
    if (description) description.textContent = theme === 'dark' ? 'Ciemna AURA · Wybierz powyżej jedną z jasnych odsłon.' : descriptions[design];
    const browserColor = theme === 'dark' ? '#171326' : {aura:'#f8f6fc',pearl:'#f8f9fa',mineral:'#f5f4ed',silk:'#fbf6f1',aurevia:'#fbfbfa',contrast:'#f8f6fc',indigo:'#5b55ff','aura-indigo':'#5659e9','contrast-indigo':'#5659e9','aura-carrara':'#f8f8f6','contrast-statuario':'#f3f4f4','indigo-aurum':'#f7f4ed','indigo-platinum':'#eef1f3','indigo-graphite':'#3e4a54'}[design];
    document.querySelector('meta[name=theme-color]')?.setAttribute('content', browserColor);
    // Carry the choice in links as well, so switching pages still works when
    // the browser blocks storage. Fragment-only links keep their scroll target.
    document.querySelectorAll('a[data-route]').forEach(link => {
      const href = link.getAttribute('href');
      if (!href || href.startsWith('#')) return;
      const address = new URL(href, location.href);
      if (address.origin !== location.origin) return;
      address.searchParams.set('theme', theme);
      address.searchParams.set('design', design);
      link.href = address.href;
    });
  }
  document.querySelectorAll('[data-theme-choice]').forEach(button => {
    button.addEventListener('click', () => window.AuraTheme.set(button.dataset.themeChoice));
  });
  document.addEventListener('aura:themechange', themeUI);
  document.querySelectorAll('[data-design-choice]').forEach(button => {
    button.addEventListener('click', () => window.AuraDesign.set(button.dataset.designChoice));
  });
  document.addEventListener('aura:designchange', themeUI);

  function loan() {
    const form = document.querySelector('[data-loan-calculator]');
    if (!form) return;
    const amount = form.querySelector('[name=amount]');
    const output = form.querySelector('[data-loan-result]');
    const update = () => {
      const selected = form.querySelector('[name=period]:checked');
      form.querySelectorAll('[data-loan-preset]').forEach(b => b.setAttribute('aria-pressed', String(Number(b.dataset.loanPreset) === amount.valueAsNumber)));
      output.replaceChildren();
      if (!amount.validity.valid || !selected || !Number.isFinite(amount.valueAsNumber)) {
        output.append(el('p', `Podaj kwotę od ${config.loan.min} do ${config.loan.max.toLocaleString('pl-PL')} zł, z dokładnością do grosza.`, {class: 'field-error'}));
        return;
      }
      const cents = Math.round(amount.valueAsNumber * 100);
      const fee = Math.round(cents * Number(selected.value));
      const detail = el('div', null, {class: 'loan-result-lines'});
      for (const [label, value] of [['Kwota pożyczki', cents], ['Opłata', fee]]) {
        const row = el('div'); row.append(el('span', label), el('strong', money.format(value / 100))); detail.append(row);
      }
      output.append(detail, el('span', `Łącznie do spłaty · ${selected.dataset.days} dni`, {class: 'loan-total-label'}), el('strong', money.format((cents + fee) / 100), {class: 'loan-total'}));
      if (cents >= config.loan.negotiation_from * 100) output.append(el('p', 'Zapytaj o możliwość indywidualnego ustalenia opłat.', {class: 'negotiation-note'}));
    };
    form.addEventListener('input', update);
    form.addEventListener('change', update);
    form.addEventListener('submit', event => {event.preventDefault(); update();});
    form.querySelectorAll('[data-loan-preset]').forEach(button => button.addEventListener('click', () => {amount.value = button.dataset.loanPreset; update();}));
    update();
  }

  function prices() {
    const host = document.querySelector('[data-price-workspace]');
    if (!host) return;
    const api = window.AuraPrices;
    const status = host.querySelector('[data-price-status]');
    const tbody = host.querySelector('[data-price-rows]');
    const search = host.querySelector('[data-price-search]');
    const select = host.querySelector('[data-price-item]');
    const weight = host.querySelector('[data-price-weight]');
    const quantity = host.querySelector('[data-price-quantity]');
    const output = host.querySelector('[data-price-result]');
    let metal = 'gold', kind = 'metals', feed = cachedPrices, requesting = false;
    const labels = {metals: 'biżuteria i złom', coins: 'monety', bars: 'sztabki'};
    const currentRows = () => api.rows(feed, metal, kind);
    function calculate() {
      output.replaceChildren();
      if (!api.validFeed(feed)) {output.append(el('p', 'Bieżąca cena wymaga potwierdzenia. Zapytaj o wycenę.')); return;}
      const item = currentRows().find(row => row.id === select.value);
      const input = kind === 'metals' ? weight : quantity;
      if (!item || item.price === null) {output.append(el('p', 'Dla tej pozycji przygotujemy wycenę indywidualną.')); return;}
      const total = input.validity.valid ? api.quote(item.price, input.valueAsNumber, kind !== 'metals') : null;
      if (total === null) {output.append(el('p', kind === 'metals' ? 'Wpisz prawidłową masę przedmiotu.' : 'Podaj liczbę sztuk jako dodatnią liczbę całkowitą.')); return;}
      output.append(el('span', 'Orientacyjna wartość skupu'), el('strong', money.format(total)), el('small', `${item.name} · ${money.format(item.price)} / ${kind === 'metals' ? 'g' : 'szt.'}`));
    }
    function render() {
      if (!host.isConnected) return;
      host.querySelector('[data-price-heading]').textContent = `${metal === 'gold' ? 'Złoto' : 'Srebro'} — ${labels[kind]}`;
      host.querySelector('[data-price-column]').textContent = kind === 'metals' ? 'Próba' : kind === 'coins' ? 'Moneta' : 'Sztabka';
      host.querySelector('[data-item-label]').textContent = kind === 'metals' ? 'Próba' : kind === 'coins' ? 'Moneta' : 'Waga jednej sztabki / gramatura';
      host.querySelector('[data-weight-field]').hidden = kind !== 'metals';
      host.querySelector('[data-quantity-field]').hidden = kind === 'metals';
      const previous = select.value, rows = currentRows();
      select.replaceChildren();
      rows.forEach(row => select.append(el('option', row.name, {value: row.id})));
      select.append(el('option', kind === 'metals' ? 'Inna próba — zapytaj' : kind === 'coins' ? 'Inna moneta — zapytaj' : 'Inna gramatura — zapytaj', {value: 'inquiry'}));
      if (previous === 'inquiry' || rows.some(row => row.id === previous)) select.value = previous;
      const matches = rows.filter(row => normalize(row.name).includes(normalize(search.value)));
      tbody.replaceChildren();
      for (const row of matches) {
        const tr = el('tr');
        if (row.id === select.value) tr.classList.add('is-selected');
        tr.append(el('td', row.name), el('td', row.price === null ? 'Zapytaj o wycenę' : `${money.format(row.price)} / ${kind === 'metals' ? 'g' : 'szt.'}`));
        const cell = el('td');
        const button = el('button', 'Wybierz', {type: 'button', 'aria-label': `Wybierz: ${row.name}`});
        button.addEventListener('click', () => {select.value = row.id; render(); calculate();});
        cell.append(button); tr.append(cell); tbody.append(tr);
      }
      if (!matches.length) {
        const tr = el('tr');
        tr.append(el('td', api.validFeed(feed) ? 'Brak pozycji dla tego wyboru. Zapytaj o wycenę indywidualną.' : 'Nie możemy teraz potwierdzić bieżących cen. Skontaktuj się z SEZAMEM lub spróbuj ponownie.', {colspan: '3', class: 'price-empty'})); tbody.append(tr);
      }
      host.querySelectorAll('[data-metal]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.metal === metal)));
      host.querySelectorAll('[data-kind]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.kind === kind)));
      calculate();
    }
    const syncSelection = () => {render(); calculate();};
    host.querySelectorAll('[data-metal]').forEach(button => button.addEventListener('click', () => {metal = button.dataset.metal; search.value = ''; syncSelection();}));
    host.querySelectorAll('[data-kind]').forEach(button => button.addEventListener('click', () => {kind = button.dataset.kind; search.value = ''; syncSelection();}));
    search.addEventListener('input', render);
    select.addEventListener('change', render);
    weight.addEventListener('input', calculate);
    quantity.addEventListener('input', calculate);
    host.querySelector('form').addEventListener('submit', event => {event.preventDefault(); calculate();});
    async function refresh() {
      if (requesting || !host.isConnected) return;
      requesting = true;
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 8000);
      try {
        const response = await fetch(config.price_api, {cache: 'no-store', credentials: 'omit', signal: controller.signal});
        if (!response.ok) throw new Error('source_unavailable');
        const next = await response.json();
        if (!api.validFeed(next)) throw new Error('source_stale');
        feed = cachedPrices = next;
        status.textContent = `Ceny skupu SEZAM · aktualizacja ${dateLabel(feed.fetchedAt)}, ${new Intl.DateTimeFormat('pl-PL', {timeStyle: 'short', timeZone: 'Europe/Warsaw'}).format(new Date(feed.fetchedAt))}`;
        status.dataset.state = 'ready';
      } catch {
        status.textContent = api.validFeed(feed) ? `Ostatni poprawny odczyt: ${dateLabel(feed.fetchedAt)}. Sprawdź aktualność ceny przed transakcją.` : 'Nie udało się potwierdzić aktualnego cennika. Zapytaj o bieżące ceny telefonicznie lub na WhatsApp.';
        status.dataset.state = 'unavailable';
      } finally {clearTimeout(timeout); requesting = false; render();}
    }
    render(); refresh();
    const timer = setInterval(refresh, 60000);
    const expiry = setInterval(() => {if (feed && !api.validFeed(feed)) {status.textContent = 'Odczyt cen stracił aktualność. Odświeżamy cennik; wycena wymaga bieżącej stawki.'; render();}}, 15000);
    cleanups.push(() => {clearInterval(timer); clearInterval(expiry);});
  }

  function catalog() {
    const controls = document.querySelector('[data-offer-controls]');
    if (!controls) return;
    let catalog = DATA.catalog;
    let items = catalog.items;
    const grid = document.querySelector('[data-offer-grid]');
    const count = document.querySelector('[data-offer-count]');
    const more = document.querySelector('[data-offer-more]');
    const empty = document.querySelector('[data-offer-empty]');
    let limit = 12;
    const status = document.querySelector('[data-catalog-status]');
    function metadata() {
      const previous = controls.elements.category.value;
      const categories = [...new Set(items.map(i => i.category))].sort((a,b)=>a.localeCompare(b,'pl'));
      controls.elements.category.replaceChildren(el('option','Wszystkie kategorie',{value:'all'}),...categories.map(c=>el('option',c,{value:c})));
      if (categories.includes(previous)) controls.elements.category.value = previous;
      status.textContent = catalog.status === 'ready' ? `Katalog SEZAM · odczyt ${dateLabel(catalog.checked_on)}` : catalog.checked_on ? `Ostatni dostępny katalog SEZAM · stan na ${dateLabel(catalog.checked_on)}. Aktualną cenę i dostępność potwierdzisz w ogłoszeniu OLX.` : 'Aktualną ofertę sprawdzisz bezpośrednio w SEZAMIE lub na OLX.';
      const priced = items.some(i=>i.current && typeof i.price==='number');
      controls.querySelectorAll('[name=sort] option[value^=price]').forEach(o=>{o.disabled=!priced;});
      if (!priced && controls.elements.sort.value.startsWith('price')) controls.elements.sort.value = 'name';
    }
    function card(item) {
      const article = el('article', null, {class: 'offer-card'});
      const photo = el('a', null, {class: 'offer-photo', href: item.url, target: '_blank', rel: 'noopener noreferrer', 'aria-label': `Otwórz ogłoszenie: ${item.title}`});
      if (item.image) {const img = el('img', null, {src: url(item.image), alt: item.title, loading: 'lazy'}); img.addEventListener('error', () => {img.remove(); photo.classList.add('no-photo');}); photo.append(img);} else photo.classList.add('no-photo');
      const badge = el('span', 'Zobacz na OLX ');
      const arrow = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      arrow.setAttribute('viewBox','0 0 24 24'); arrow.setAttribute('class','icon-arrow'); arrow.setAttribute('fill','none'); arrow.setAttribute('stroke','currentColor'); arrow.setAttribute('stroke-width','1.6'); arrow.setAttribute('aria-hidden','true');
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path'); path.setAttribute('d','M5 19 19 5M5 5h14v14'); arrow.append(path); badge.append(arrow); photo.append(badge);
      const copy = el('div', null, {class: 'offer-copy'});
      copy.append(el('p', item.category, {class: 'eyebrow'}));
      const h = el('h2'); h.append(el('a', item.title, {href: item.url, target: '_blank', rel: 'noopener noreferrer'})); copy.append(h);
      copy.append(el('strong', item.current && typeof item.price === 'number' ? money.format(item.price) : 'Zapytaj o cenę', {class: 'offer-price'}));
      copy.append(el('p', item.current ? 'Dostępność potwierdzisz w ogłoszeniu.' : 'Potwierdź aktualną dostępność.', {class: 'offer-availability'}));
      article.append(photo, copy); return article;
    }
    function render() {
      let matches = items.filter(i => (controls.elements.category.value === 'all' || i.category === controls.elements.category.value) && normalize(i.title + ' ' + i.description).includes(normalize(controls.elements.search.value)));
      const sort = controls.elements.sort.value;
      matches.sort(sort === 'price-asc' ? (a,b) => (a.price ?? Infinity) - (b.price ?? Infinity) : sort === 'price-desc' ? (a,b) => (b.price ?? -Infinity) - (a.price ?? -Infinity) : (a,b) => a.title.localeCompare(b.title,'pl'));
      grid.replaceChildren(...matches.slice(0,limit).map(card));
      count.textContent = `Wyników: ${matches.length}`;
      empty.hidden = matches.length !== 0;
      more.hidden = matches.length <= limit;
    }
    controls.addEventListener('submit', event => event.preventDefault());
    controls.addEventListener('input', () => {limit = 12; render();});
    controls.addEventListener('change', () => {limit = 12; render();});
    controls.addEventListener('reset', () => setTimeout(() => {limit = 12; render();},0));
    more.addEventListener('click', () => {limit += 12; render();});
    metadata(); render();
    if (config.catalog_api && location.protocol !== 'file:' && !window.AURA_ROUTES) {
      let pending = false;
      const refresh = async () => {
        if (pending || !grid.isConnected) return;
        pending = true;
        const controller = new AbortController(); const timeout = setTimeout(()=>controller.abort(),8000);
        try {
          const response = await fetch(new URL(config.catalog_api,rootUrl),{cache:'no-store',credentials:'omit',signal:controller.signal});
          if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) throw new Error('unavailable');
          const next = await response.json();
          if (next.source!=='sezam.com.pl' || !['ready','stale'].includes(next.status) || !Array.isArray(next.items) || next.items.length>50000 || !Number.isFinite(Date.parse(next.checked_on))) throw new Error('invalid');
          for (const item of next.items) {
            const source = new URL(item.url);
            if (typeof item.id!=='string' || typeof item.title!=='string' || typeof item.category!=='string' || source.protocol!=='https:' || source.hostname!=='www.olx.pl' || source.username || source.password || !source.pathname.includes('/oferta/')) throw new Error('invalid');
            if (item.price!==null && (typeof item.price!=='number' || !Number.isFinite(item.price) || item.price<0)) throw new Error('invalid');
            if (item.image!==null && (typeof item.image!=='string' || !item.image.startsWith('/assets/') || item.image.includes('..'))) throw new Error('invalid');
          }
          catalog=next;items=next.items;metadata();render();
        } catch { /* Keep the last good catalogue, its original date and its filters. */ }
        finally {clearTimeout(timeout);pending=false;}
      };
      refresh();const timer=setInterval(refresh,60000);cleanups.push(()=>clearInterval(timer));
    }
  }

  function blog() {
    const buttons = [...document.querySelectorAll('[data-blog-category]')];
    const input = document.querySelector('[data-blog-search]');
    if (!input || !buttons.length) return;
    let category = 'Wszystkie';
    function render() {
      let count = 0;
      document.querySelectorAll('[data-blog-card]').forEach(card => {
        card.hidden = !((category === 'Wszystkie' || card.dataset.category === category) && normalize(card.dataset.search).includes(normalize(input.value)));
        if (!card.hidden) count++;
      });
      document.querySelector('[data-blog-count]').textContent = `Artykułów: ${count}`;
      document.querySelector('[data-blog-empty]').hidden = count > 0;
      buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.blogCategory === category)));
    }
    buttons.forEach(button => button.addEventListener('click', () => {category = button.dataset.blogCategory; render();}));
    input.addEventListener('input', render);
  }

  function maps() {
    const button = document.querySelector('[data-load-map]');
    if (!button) return;
    button.addEventListener('click', () => {
      const frame = el('iframe', null, {title: 'Mapa — Lombard SEZAM, Pocztowa 11, Gorzów Wielkopolski', src: button.dataset.mapUrl, loading: 'lazy', referrerpolicy: 'strict-origin-when-cross-origin'});
      frame.allowFullscreen = true;
      document.querySelector('[data-map-container]').replaceChildren(frame);
    });
  }

  function initPage() {cleanups.forEach(fn => fn()); cleanups = []; themeUI(); loan(); prices(); catalog(); blog(); maps();}
  document.querySelectorAll('.mobile-menu').forEach(menu => {
    menu.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {menu.open = false;}));
    menu.addEventListener('keydown', event => {if (event.key === 'Escape') {menu.open = false; menu.querySelector('summary').focus();}});
  });

  if (window.AURA_ROUTES) {
    let currentRoute = 'index.html';
    function renderRoute() {
      if (location.hash && !location.hash.startsWith('#/')) return;
      const [route, anchor] = (location.hash.slice(2) || 'index.html').split('#');
      const content = window.AURA_ROUTES[route];
      if (!content) return;
      currentRoute = route;
      document.title = content.title;
      document.querySelector('meta[name=description]').content = content.description;
      document.querySelector('main').innerHTML = content.main;
      document.querySelector('main').dataset.page = route;
      document.querySelectorAll('.nav-links a,.mobile-menu nav a').forEach(a => {
        const active = a.dataset.route === route || (route.startsWith('blog/') && a.dataset.route === 'blog.html');
        if (active) a.setAttribute('aria-current','page'); else a.removeAttribute('aria-current');
      });
      initPage();
      if (anchor) requestAnimationFrame(() => document.getElementById(anchor)?.scrollIntoView());
      else window.scrollTo({top:0,behavior:'instant'});
    }
    document.addEventListener('click', event => {
      const a = event.target.closest('a[data-route]');
      if (!a || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
      event.preventDefault();
      const target = a.getAttribute('href').startsWith('#') ? currentRoute + a.getAttribute('href') : a.dataset.route;
      const next = '#/' + target;
      if (location.hash === next) renderRoute(); else location.hash = next;
    });
    window.addEventListener('hashchange', renderRoute);
    renderRoute();
  } else initPage();
})();
