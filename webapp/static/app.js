/* Bubble VPN Mini App. Vanilla JS, no build step.
   Auth: every API call sends Telegram's signed initData; the server verifies it. */
(() => {
  'use strict';
  const tg = window.Telegram && window.Telegram.WebApp;
  const initData = (tg && tg.initData) || '';
  const $ = (s, r = document) => r.querySelector(s);
  const view = $('#view');
  const scroller = $('#scroller');   // the page itself doesn't scroll (see app.css)
  let state = null;
  let tab = 'home';
  let platform = detectPlatform();
  let prevTab = null;
  const TABS = ['home', 'plans', 'connect', 'profile'];
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---- Telegram chrome ------------------------------------------------------------
  if (tg) {
    tg.ready();
    tg.expand();
    try { tg.setHeaderColor('#dceeff'); tg.setBackgroundColor('#ffffff'); } catch (_) {}
    try { tg.disableVerticalSwipes && tg.disableVerticalSwipes(); } catch (_) {}
    tg.BackButton.onClick(() => closeSheet());
  }
  const haptic = (kind = 'light') => { try { tg.HapticFeedback.impactOccurred(kind); } catch (_) {} };
  const notify = (kind) => { try { tg.HapticFeedback.notificationOccurred(kind); } catch (_) {} };

  // ---- helpers ---------------------------------------------------------------------
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const icon = (id, cls = 'ic') => `<svg class="${cls}" aria-hidden="true"><use href="#i-${id}"/></svg>`;
  const plural = (n, a, b, c) => { const m10 = n % 10, m100 = n % 100; return m10 === 1 && m100 !== 11 ? a : m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14) ? b : c; };
  const date = (ts) => new Date(ts * 1000).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' });
  const gb = (bytes) => (bytes / 1024 ** 3).toFixed(bytes < 10 * 1024 ** 3 ? 1 : 0);

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      method: opts.method || 'GET',
      headers: { 'X-Init-Data': initData, 'Content-Type': 'application/json' },
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || (res.status === 401 ? 'Открой приложение из бота в Telegram' : 'Ошибка сети'));
    return data;
  }

  function toast(text) {
    const t = $('#toast');
    t.textContent = text;
    t.classList.remove('is-leaving');
    t.hidden = true;
    void t.offsetWidth;            // restart the entrance animation
    t.hidden = false;
    clearTimeout(toast.timer);
    clearTimeout(toast.hide);
    toast.timer = setTimeout(() => {
      t.classList.add('is-leaving');
      toast.hide = setTimeout(() => { t.hidden = true; t.classList.remove('is-leaving'); }, 220);
    }, 2600);
  }

  function detectPlatform() {
    const p = ((tg && tg.platform) || navigator.userAgent || '').toLowerCase();
    if (p.includes('ios') || p.includes('iphone') || p.includes('ipad')) return 'ios';
    if (p.includes('android')) return 'android';
    if (p.includes('mac')) return 'macos';
    if (p.includes('win') || p.includes('tdesktop')) return 'windows';
    return 'android';
  }

  // ---- screens -----------------------------------------------------------------------
  const ribbon = `
    <svg class="ribbon" viewBox="0 0 400 280" preserveAspectRatio="none" aria-hidden="true">
      <path d="M-20 210 C 60 40, 170 40, 210 150 S 360 250, 430 60" fill="none" stroke="#000" stroke-width="58" stroke-linecap="round"/>
      <path d="M-20 210 C 60 40, 170 40, 210 150 S 360 250, 430 60" fill="none" stroke="#4da2ff" stroke-width="56" stroke-linecap="round"/>
      <path d="M-14 196 C 62 34, 168 36, 206 140" fill="none" stroke="#dceeff" stroke-opacity=".55" stroke-width="7" stroke-linecap="round"/>
    </svg>`;

  function home() {
    const s = state.sub;
    let hero;
    if (s.active) {
      hero = `
        <section class="hero">${ribbon}
          <div class="sticker sticker--a">${icon('bolt')}</div>
          <div class="sticker sticker--b">${icon('check')}</div>
          <div class="sticker sticker--d">${icon('star')}</div>
          <div class="sticker sticker--c">VPN вкл</div>
          <p class="eyebrow">Осталось</p>
          <h1 class="display hero__num" data-count="${s.days_left}">${s.days_left}</h1>
          <p class="display hero__unit">${plural(s.days_left, 'день', 'дня', 'дней')}</p>
          <p class="hero__sub">Подписка активна до ${esc(date(s.expires_at))}</p>
        </section>`;
    } else {
      hero = `
        <section class="hero hero--off">${ribbon}
          <div class="sticker sticker--a">${icon('bolt')}</div>
          <div class="sticker sticker--d">${icon('star')}</div>
          <p class="eyebrow">Привет, ${esc(state.user.name)}</p>
          <h1 class="display hero__num">VPN<br>OFF</h1>
          <p class="hero__sub">${s.expires_at ? 'Подписка закончилась. Продли, и всё заработает снова.' : 'Быстрый VPN, который не блокируют. Подключение в один тап.'}</p>
        </section>`;
    }
    const usedPct = s.total_gb ? Math.min(100, (s.used_bytes / (s.total_gb * 1024 ** 3)) * 100) : 12;
    const stats = s.active ? `
      <section class="band stack">
        <div class="card">
          <div class="row" style="justify-content:space-between;align-items:baseline">
            <span class="eyebrow">Трафик</span>
            <span><b>${gb(s.used_bytes)} ГБ</b> <span class="muted">из ${s.total_gb ? s.total_gb + ' ГБ' : '∞'}</span></span>
          </div>
          <div class="meter" style="margin-top:12px" role="progressbar" aria-label="Использовано трафика" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(usedPct)}"><i data-w="${usedPct / 100}"></i></div>
        </div>
        <div class="kv">
          <div class="card card--lav"><span class="eyebrow">Устройств</span><b>${s.devices}</b></div>
          <div class="card card--mint"><span class="eyebrow">Протокол</span><b>VLESS</b></div>
        </div>
        <button class="btn btn--primary btn--block" data-go="connect">${icon('plug')}Подключить устройство</button>
        <button class="btn btn--ghost btn--block" data-go="plans">Продлить подписку</button>
      </section>` : '';
    const trial = !s.active && s.trial_available ? `
      <section class="band">
        <div class="card card--lav card--xl stack">
          <span class="eyebrow">Без карты · без подвоха</span>
          <p class="display" style="font-size:clamp(36px,12vw,48px)">${state.trial.days} ${plural(state.trial.days, 'день', 'дня', 'дней')}<br>даром</p>
          <p class="muted" style="margin:0">Пробный доступ на ${state.trial.gb} ГБ, одно устройство. Понравится, тогда и продлишь.</p>
          <button class="btn btn--primary btn--block" id="trialBtn">${icon('bolt')}Попробовать бесплатно</button>
        </div>
      </section>` : '';
    const buy = !s.active ? `
      <section class="band"><button class="btn ${s.trial_available ? 'btn--ghost' : 'btn--primary'} btn--block" data-go="plans">Выбрать тариф ${icon('arrow')}</button></section>` : '';
    return hero + stats + trial + buy;
  }

  const PLAN_COLORS = ['card--mint', 'card--lav', 'card--sun'];
  function plans() {
    const items = state.plans.map((p, i) => `
      <button class="plan ${PLAN_COLORS[i % 3]}" data-plan="${esc(p.id)}" aria-label="${esc(p.title)}: ${p.rub} рублей">
        ${p.badge ? `<span class="plan__badge">${esc(p.badge)}</span>` : ''}
        <div>
          <div class="plan__title">${esc(p.title)}</div>
          <div class="plan__days">${p.days}<small style="font:700 13px var(--font-ui)"> дн.</small></div>
          <div class="plan__meta">${p.gb ? p.gb + ' ГБ' : 'Безлимит'} · до ${p.devices || 3} устройств</div>
        </div>
        <div class="plan__price"><b>${p.rub} ₽</b><small>или ${p.stars} ★</small></div>
      </button>`).join('');
    return `
      <section class="band band--sky">
        <p class="eyebrow">Тарифы</p>
        <h1 class="display" style="font-size:clamp(44px,15vw,72px)">Выбери<br>срок</h1>
      </section>
      <section class="band stack" style="gap:20px">${items}
        <p class="muted" style="font-size:13px;margin:0">Неиспользованные дни сохраняются: продление добавляется к текущему сроку.</p>
      </section>`;
  }

  const APPS = {
    ios: { name: 'Happ', site: 'https://www.happ.su/', scheme: (u) => `happ://add/${u}` },
    android: { name: 'v2RayTun', site: 'https://v2raytun.com/', scheme: (u) => `v2raytun://import/${u}` },
    windows: { name: 'Hiddify', site: 'https://hiddify.com/', scheme: (u) => `hiddify://import/${u}` },
    macos: { name: 'Hiddify', site: 'https://hiddify.com/', scheme: (u) => `hiddify://import/${u}` },
  };
  const PLATFORMS = [['ios', 'iPhone'], ['android', 'Android'], ['windows', 'Windows'], ['macos', 'macOS']];

  function connect() {
    const s = state.sub;
    if (!s.active) {
      return `<section class="band band--sky"><p class="eyebrow">Подключение</p><h1 class="display" style="font-size:clamp(40px,13vw,60px)">Сначала<br>подписка</h1></section>
        <section class="band"><button class="btn btn--primary btn--block" data-go="${s.trial_available ? 'home' : 'plans'}">${s.trial_available ? 'Взять пробный период' : 'Выбрать тариф'} ${icon('arrow')}</button></section>`;
    }
    const app = APPS[platform];
    return `
      <section class="band band--sky">
        <p class="eyebrow">Подключение</p>
        <h1 class="display" style="font-size:clamp(44px,15vw,72px)">3 шага</h1>
      </section>
      <section class="band stack" style="gap:20px">
        <div class="seg" role="group" aria-label="Устройство">
          ${PLATFORMS.map(([k, v]) => `<button data-platform="${k}" aria-pressed="${k === platform}">${v}</button>`).join('')}
        </div>
        <div class="step"><div class="step__n">1</div><div>
          <b>Установи ${app.name}</b><p class="muted">Бесплатное приложение для VLESS.</p>
          <button class="btn btn--ghost" data-open="${app.site}">Скачать ${app.name} ${icon('arrow')}</button></div></div>
        <div class="step"><div class="step__n">2</div><div>
          <b>Добавь подписку</b><p class="muted">Нажми кнопку: ключ сам откроется в приложении.</p>
          <button class="btn btn--primary" id="addSub">${icon('plus')}Добавить в ${app.name}</button></div></div>
        <div class="step"><div class="step__n">3</div><div>
          <b>Включи VPN</b><p class="muted">В ${app.name} нажми большую кнопку подключения. Готово.</p></div></div>
        <div class="card stack">
          <span class="eyebrow">Не открылось? Скопируй ссылку</span>
          <div class="link-box"><code>${esc(s.url)}</code>
            <button class="round" id="copySub" aria-label="Скопировать ссылку">${icon('copy')}</button></div>
          <p class="muted" style="margin:0;font-size:13px">В приложении: «+» → «Импорт из буфера». Ссылка личная, не делись ею.</p>
        </div>
      </section>`;
  }

  function profile() {
    const pay = state.payments.length ? state.payments.map((p) => `
      <div><span>${esc(planTitle(p.plan))}<br><span class="muted" style="font-size:13px">${new Date(p.paid_at * 1000).toLocaleDateString('ru-RU')}</span></span>
      <b>${p.method === 'stars' ? p.amount + ' ★' : p.amount + ' ₽'}</b></div>`).join('')
      : '<div><span class="muted">Оплат пока нет</span></div>';
    return `
      <section class="band band--sky">
        <p class="eyebrow">Профиль</p>
        <h1 class="display" style="font-size:clamp(40px,13vw,64px);overflow-wrap:anywhere">${esc(state.user.name)}</h1>
        <p class="muted" style="margin:12px 0 0">ID ${state.user.id}</p>
      </section>
      <section class="band stack">
        <span class="eyebrow">История оплат</span>
        <div class="list">${pay}</div>
        <span class="eyebrow" style="margin-top:12px">Вопросы</span>
        <details><summary>VPN не подключается</summary><p>Проверь, что подписка активна, и удали старый профиль в приложении. Затем добавь его заново кнопкой на вкладке «Подключить».</p></details>
        <details><summary>Сколько устройств можно?</summary><p>Зависит от тарифа: до 3 устройств на месяц и 3 месяца, до 5 на год.</p></details>
        <details><summary>Вы храните логи?</summary><p>Нет. Мы не записываем, какие сайты ты открываешь.</p></details>
        <button class="btn btn--ghost btn--block" id="supportBtn2">${icon('chat')}Написать в поддержку</button>
      </section>`;
  }

  const planTitle = (id) => (state.plans.find((p) => p.id === id) || { title: id }).title;

  // ---- render / navigation -------------------------------------------------------------
  // mode: 'screen' = full entrance (tab change), 'swap' = only the changing part, 'none' = silent update
  // count: play the days counter (only on open and after payment, not on every tab switch)
  // New nodes start their CSS animations on insertion, so no forced reflow is needed.
  function render(mode = 'screen', { count = false } = {}) {
    const animate = mode !== 'none' && !reduce;
    // whole sections move as single layers: 2–4 composited blocks instead of 10+ small ones
    const dir = prevTab ? Math.sign(TABS.indexOf(tab) - TABS.indexOf(prevTab)) : 0;
    view.className = !animate ? '' : mode === 'swap' ? 'swap' : `anim${dir < 0 ? ' dir-l' : dir > 0 ? ' dir-r' : ''}`;
    view.innerHTML = { home, plans, connect, profile }[tab]();
    prevTab = tab;
    syncTabs();
    if (count && animate) view.querySelectorAll('[data-count]').forEach(countUp);
    view.querySelectorAll('.meter > i[data-w]').forEach((el) => {
      if (mode === 'screen' && !reduce) requestAnimationFrame(() => requestAnimationFrame(() => el.style.setProperty('--w', el.dataset.w)));
      else { el.style.transition = 'none'; el.style.setProperty('--w', el.dataset.w); }
    });
  }

  function syncTabs() {
    const i = TABS.indexOf(tab);
    $('.tabs__pill').style.transform = `translateX(calc(${i} * (100% + 4px)))`;
    document.querySelectorAll('.tab').forEach((b) => {
      b.classList.toggle('is-active', b.dataset.tab === tab);
      b.setAttribute('aria-current', b.dataset.tab === tab ? 'page' : 'false');
    });
  }

  // 0 → N with an exponential ease-out, ~0.9 s
  function countUp(el) {
    const to = Number(el.dataset.count);
    if (!(to > 1)) return;
    const t0 = performance.now();
    let shown = -1;
    const step = (t) => {
      const k = Math.min(1, (t - t0) / 700);
      const v = Math.round(to * (k === 1 ? 1 : 1 - 2 ** (-10 * k)));
      if (v !== shown) { el.textContent = v; shown = v; }   // touch layout only when the digit changes
      if (k < 1) requestAnimationFrame(step);
    };
    el.textContent = '0';
    requestAnimationFrame(step);
  }

  // sticker confetti in the palette colours after a successful payment
  function celebrate() {
    if (reduce) return;
    const colors = ['#ffd731', '#55db9c', '#e9ccff', '#fb4903', '#5c4ade', '#4da2ff'];
    const box = document.createElement('div');
    box.className = 'confetti';
    document.body.append(box);
    for (let n = 0; n < 40; n++) {
      const p = document.createElement('i');
      const size = 12 + Math.random() * 14;
      p.style.width = `${size}px`;
      p.style.height = `${Math.random() < 0.4 ? size : size * 0.55}px`;
      p.style.background = colors[n % colors.length];
      p.style.borderRadius = Math.random() < 0.5 ? '50%' : '4px';
      box.append(p);
      const a = (-90 + (Math.random() - 0.5) * 140) * Math.PI / 180;
      const v = 220 + Math.random() * 260;
      const x = Math.cos(a) * v, y = Math.sin(a) * v, r = (Math.random() - 0.5) * 720;
      p.animate([
        { transform: 'translate(-50%, 0) scale(.3)', opacity: 1 },
        { transform: `translate(calc(-50% + ${x}px), ${y}px) rotate(${r / 2}deg) scale(1)`, opacity: 1, offset: 0.35 },
        { transform: `translate(calc(-50% + ${x * 1.3}px), ${y + 640}px) rotate(${r}deg) scale(.9)`, opacity: 0 },
      ], { duration: 1500 + Math.random() * 700, easing: 'cubic-bezier(.2,.6,.4,1)', fill: 'forwards' });
    }
    setTimeout(() => box.remove(), 2400);
  }

  function go(next) {
    if (next === tab) return;
    tab = next;
    haptic();
    syncTabs();                               // the pill starts moving on the compositor right away
    scroller.scrollTo(0, 0);
    cancelAnimationFrame(go.raf);
    go.raf = requestAnimationFrame(() => render());
  }

  document.addEventListener('click', async (ev) => {
    const el = ev.target.closest('button, [data-go]');
    if (!el) return;
    if (el.dataset.tab) return go(el.dataset.tab);
    if (el.dataset.go) return go(el.dataset.go);
    if (el.dataset.plan) return openPlan(el.dataset.plan);
    if (el.dataset.platform) { if (platform === el.dataset.platform) return; platform = el.dataset.platform; haptic(); return render('swap'); }
    if (el.dataset.open) return openLink(el.dataset.open);
    if (el.dataset.method) return pay(el.dataset.planId, el.dataset.method, el);
    switch (el.id) {
      case 'trialBtn': return takeTrial(el);
      case 'copySub': return copy(state.sub.url, el);
      case 'addSub': return addSub();
      case 'supportBtn': case 'supportBtn2': return support();
      case 'sheetClose': return closeSheet();
    }
  });
  $('#scrim').addEventListener('click', () => closeSheet());

  function openLink(url) {
    if (tg && url.startsWith('https://t.me/')) return tg.openTelegramLink(url);
    if (tg) return tg.openLink(url);
    window.open(url, '_blank', 'noopener');
  }

  async function copy(text, btn) {
    try {
      await navigator.clipboard.writeText(text);
      notify('success');
      if (btn) {
        btn.innerHTML = icon('check', 'ic is-done');
        clearTimeout(copy.t);
        copy.t = setTimeout(() => { btn.innerHTML = icon('copy'); }, 1600);
      }
      toast('Ссылка скопирована');
    } catch (_) {
      toast('Не удалось скопировать. Выдели ссылку вручную');
    }
  }

  function addSub() {
    const app = APPS[platform];
    haptic('medium');
    const url = app.scheme(state.sub.url);
    // custom schemes can't be opened from inside some WebViews: open them via the browser
    if (tg) tg.openLink(url); else location.href = url;
    setTimeout(() => toast(`Если ${app.name} не открылся, скопируй ссылку ниже`), 1200);
  }

  function support() {
    if (state && state.support) openLink(`https://t.me/${state.support}`);
    else toast('Поддержка: напиши в бота');
  }

  async function takeTrial(btn) {
    btn.disabled = true;
    try {
      state = await api('/api/trial', { method: 'POST' });
      notify('success');
      toast('Пробный доступ включён!');
      tab = 'connect';
      render();
    } catch (e) {
      toast(e.message);
      btn.disabled = false;
    }
  }

  // ---- purchase sheet -----------------------------------------------------------------------
  const METHODS = {
    stars: { name: 'Telegram Stars', icon: 'star', bg: 'var(--sun)', price: (p) => `${p.stars} ★` },
    sbp: { name: 'СБП', icon: 'bolt', bg: 'var(--mint)', price: (p) => `${p.rub} ₽` },
    crypto: { name: 'Крипта (CryptoBot)', icon: 'coin', bg: 'var(--lavender)', price: (p) => `${p.rub} ₽` },
  };

  function openPlan(id) {
    const p = state.plans.find((x) => x.id === id);
    if (!p) return;
    haptic();
    openSheet(`
      <div class="sheet__head"><h2 class="h2" id="sheetTitle">${esc(p.title)} · ${p.days} дн.</h2>
        <button class="round" id="sheetClose" aria-label="Закрыть">${icon('x')}</button></div>
      <p class="muted" style="margin:0 0 16px">${p.gb ? p.gb + ' ГБ' : 'Безлимитный трафик'}, до ${p.devices || 3} устройств. Как оплатишь?</p>
      ${state.methods.map((m) => `
        <button class="method" data-method="${m}" data-plan-id="${esc(p.id)}">
          <span class="method__ic" style="background:${METHODS[m].bg}">${icon(METHODS[m].icon)}</span>
          <span>${METHODS[m].name}</span><span>${METHODS[m].price(p)}</span>
        </button>`).join('')}
      ${state.demo ? '<p class="muted" style="font-size:13px;margin:16px 0 0">Демо-режим: оплата по СБП и криптой имитируется.</p>' : ''}`);
  }

  function openSheet(html) {
    const sheet = $('#sheet'), scrim = $('#scrim');
    sheet.getAnimations().forEach((a) => a.cancel());
    scrim.getAnimations().forEach((a) => a.cancel());
    sheet.classList.remove('is-closing');
    scrim.classList.remove('is-closing');
    sheet.style.transform = '';
    scrim.style.opacity = '';
    sheet.innerHTML = '<div class="sheet__grab" aria-hidden="true"></div>' + html;
    sheet.querySelectorAll('.method').forEach((m, i) => m.style.setProperty('--i', i));
    sheet.hidden = false;
    scrim.hidden = false;
    if (tg) tg.BackButton.show();
    sheet.querySelector('button')?.focus({ preventScroll: true });
  }

  function closeSheet() {
    const sheet = $('#sheet'), scrim = $('#scrim');
    if (sheet.hidden || sheet.classList.contains('is-closing')) return;
    if (tg) tg.BackButton.hide();
    const end = () => {
      sheet.hidden = true;
      scrim.hidden = true;
      sheet.classList.remove('is-closing');
      scrim.classList.remove('is-closing');
      sheet.style.transform = '';
      scrim.style.opacity = '';
    };
    if (reduce) return end();
    sheet.classList.add('is-closing');
    scrim.classList.add('is-closing');
    const from = getComputedStyle(sheet).transform;
    sheet.animate([{ transform: from === 'none' ? 'translateY(0)' : from }, { transform: 'translateY(100%)' }],
      { duration: 280, easing: 'cubic-bezier(.4,0,.9,.6)', fill: 'forwards' });
    scrim.animate([{ opacity: getComputedStyle(scrim).opacity }, { opacity: 0 }], { duration: 280, fill: 'forwards' })
      .onfinish = end;
  }

  // swipe the sheet down to dismiss; it springs back if the swipe is short
  (() => {
    const sheet = $('#sheet'), scrim = $('#scrim');
    let drag = null;
    sheet.addEventListener('touchstart', (e) => {
      if (sheet.scrollTop > 0 || sheet.classList.contains('is-closing')) return;
      drag = { y: e.touches[0].clientY, dy: 0, t: performance.now() };
      sheet.style.transition = 'none';
    }, { passive: true });
    sheet.addEventListener('touchmove', (e) => {
      if (!drag) return;
      drag.dy = Math.max(0, e.touches[0].clientY - drag.y);
      sheet.style.transform = `translateY(${drag.dy}px)`;
      scrim.style.opacity = String(Math.max(0, 1 - drag.dy / 420));
    }, { passive: true });
    sheet.addEventListener('touchend', () => {
      if (!drag) return;
      const v = drag.dy / Math.max(1, performance.now() - drag.t);
      const far = drag.dy > 110 || (v > 0.5 && drag.dy > 30);
      drag = null;
      if (far) { haptic('light'); return closeSheet(); }
      sheet.style.transition = 'transform .5s var(--spring)';
      sheet.style.transform = '';
      scrim.style.opacity = '';
    });
  })()

  async function pay(planId, method, btn) {
    btn.disabled = true;
    try {
      const order = await api('/api/order', { method: 'POST', body: { plan: planId, method } });
      if (order.demo) {
        await api(`/api/order/${order.id}/demo`, { method: 'POST' });
        return done();
      }
      if (method === 'stars') {
        tg.openInvoice(order.url, (status) => {
          if (status === 'paid') waitPaid(order.id);
          else if (status === 'failed') toast('Оплата не прошла');
          btn.disabled = false;
        });
        return;
      }
      openLink(order.url);
      closeSheet();
      toast('После оплаты подписка продлится автоматически');
      waitPaid(order.id);
    } catch (e) {
      toast(e.message);
      btn.disabled = false;
    }
  }

  async function waitPaid(id) {
    for (let i = 0; i < 90; i++) {
      await new Promise((r) => setTimeout(r, i < 10 ? 2000 : 5000));
      try {
        const r = await api(`/api/order/${id}`);
        if (r.status === 'paid') return done();
        if (r.status === 'cancelled' || r.status === 'expired') return;
      } catch (_) { /* keep polling */ }
    }
  }

  async function done() {
    closeSheet();
    notify('success');
    state = await api('/api/me');
    tab = 'home';
    render('screen', { count: true });
    celebrate();
    toast('Оплачено! Подписка продлена');
  }

  // ---- boot ---------------------------------------------------------------------------------
  async function boot() {
    try {
      state = await api('/api/me');
      $('#brand').textContent = state.brand;
      if (state.sub.active && location.hash === '#connect') tab = 'connect';
      render('screen', { count: true });
    } catch (e) {
      view.innerHTML = `<section class="band"><div class="card card--lav stack"><b>Не получилось загрузить</b>
        <p class="muted" style="margin:0">${esc(e.message)}</p>
        <button class="btn btn--primary" onclick="location.reload()">Повторить</button></div></section>`;
    }
  }
  boot();
})();
