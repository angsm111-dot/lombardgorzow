/* Public, final SEZAM purchase prices. No admin API and no second margin. */
(function (root) {
  'use strict';
  const MAX_AGE = 15 * 60 * 1000;
  const number = value => typeof value === 'number' && Number.isFinite(value) && value >= 0;
  function validFeed(feed, time = Date.now()) {
    if (!feed || feed.status !== 'ok' || typeof feed.provider !== 'string' || /fallback|zapasowe/i.test(feed.provider)) return false;
    const date = Date.parse(feed.fetchedAt);
    return Number.isFinite(date) && time - date <= MAX_AGE && date - time <= 5 * 60 * 1000 &&
      !!feed.metals?.gold?.purities && !!feed.metals?.silver?.purities && !!feed.products;
  }
  function rows(feed, metal, kind, time = Date.now()) {
    if (!validFeed(feed, time) || !['gold', 'silver'].includes(metal)) return [];
    if (kind === 'metals') {
      return Object.entries(feed.metals[metal].purities).filter(([purity, row]) => /^\d+(?:[.,]\d+)?$/.test(purity) && row && row.active !== false && number(row.price)).sort(([a], [b]) => Number(a) - Number(b)).map(([purity, row]) => ({id: purity, name: `Próba ${purity}`, price: row.price, unit: 'zł/g', purity}));
    }
    if (!['coins', 'bars'].includes(kind)) return [];
    const group = `${metal}${kind === 'coins' ? 'Coins' : 'Bars'}`;
    return (Array.isArray(feed.products[group]) ? feed.products[group] : []).filter(p => p && p.active !== false && typeof p.id === 'string' && typeof p.name === 'string').map(p => ({id: p.id, name: p.name, price: number(p.price) ? p.price : null, unit: 'zł/szt.', grossWeight: p.grossWeight}));
  }
  function quote(unit, quantity, integer = false) {
    if (!number(unit) || !Number.isFinite(quantity) || quantity <= 0 || quantity > 1000000 || (integer && !Number.isInteger(quantity))) return null;
    const result = Math.round((unit * quantity + Number.EPSILON) * 100) / 100;
    return Number.isFinite(result) ? result : null;
  }
  const api = {MAX_AGE, validFeed, rows, quote};
  root.AuraPrices = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
