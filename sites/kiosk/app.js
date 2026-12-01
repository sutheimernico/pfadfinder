// Shared helpers: state in localStorage under the single key "kiosk".
var Kiosk = (function () {
  function load() {
    try { return JSON.parse(localStorage.getItem('kiosk') || '{}'); } catch (e) { return {}; }
  }
  function save(s) { localStorage.setItem('kiosk', JSON.stringify(s)); }
  // Append-only event log (separate key) so checks can require the path, not just the end state.
  function log(ev) {
    var l;
    try { l = JSON.parse(localStorage.getItem('kiosk.log') || '[]'); } catch (e) { l = []; }
    ev.ts = Date.now();
    l.push(ev);
    localStorage.setItem('kiosk.log', JSON.stringify(l));
  }
  function cart() { return load().cart || []; }
  function money(v) { return v.toFixed(2).replace('.', ',') + ' EUR'; }
  function product(id) {
    return window.KIOSK_PRODUCTS.filter(function (p) { return p.id === Number(id); })[0];
  }
  function params() { return new URLSearchParams(location.search); }
  function esc(t) {
    return String(t).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }
  function header() {
    var n = cart().reduce(function (a, i) { return a + i.qty; }, 0);
    var el = document.getElementById('site-header');
    if (!el) return;
    el.innerHTML = '<div class="bar"><a class="brand" href="index.html">Kiosk</a>' +
      '<nav><a href="index.html">Shop</a> <a href="cart.html">Cart (' + n + ')</a></nav></div>';
  }
  document.addEventListener('DOMContentLoaded', header);
  return { load: load, save: save, log: log, cart: cart, money: money, product: product, params: params,
    esc: esc, header: header };
})();
