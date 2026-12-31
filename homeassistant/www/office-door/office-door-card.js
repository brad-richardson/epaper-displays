// Office door card. No build, no libraries.
const NS = 'http://www.w3.org/2000/svg';
const url = (n) => new URL(n, import.meta.url).href;

const STATES = {
  free: { h: 'FREE', a: 'Free', img: url('free.png'), bg: '#1e8c46', fg: '#fff' },
  focus: { h: 'FOCUSING', a: 'Focus', img: url('focus.png'), bg: '#fad600', fg: '#18181a' },
  busy: { h: 'BUSY', a: 'Busy', img: url('busy.png'), bg: '#cd2323', fg: '#fff' },
  away: { h: 'AWAY', a: 'Away', img: url('away.png'), bg: '#2346aa', fg: '#fff' },
  unknown: { h: 'NOT SURE', a: 'Not sure', img: url('unknown.png'), bg: '#fff', fg: '#18181a' },
};
const KIND_FILL = { b: '#cd2323', f: '#fad600', a: '#2346aa' };
const DAY_START = 480, DAY_END = 1080; // 8:00-18:00 in minutes

let fontsTried = false;
function loadFonts() {
  if (fontsTried) return;
  fontsTried = true;
  for (const [file, weight] of [['BarlowCondensed-Black.ttf', '900'], ['BarlowCondensed-SemiBold.ttf', '600']]) {
    try {
      const face = new FontFace('Barlow Condensed', `url("${url(file)}")`, { weight });
      document.fonts.add(face);
      face.load();
    } catch { /* card still renders in fallback font */ }
  }
}

function el(tag, cls) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  return n;
}
function svgEl(tag, attrs) {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
  return n;
}

class OfficeDoorCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this._config = { entity: 'sensor.office_door_status', schedule: 'sensor.office_door_schedule' };
    this._lastStatus = undefined;
    this._lastSchedule = undefined;
    this._manual = false;
    this._timer = null;
    loadFonts();
    this._build();
  }

  _build() {
    const style = el('style');
    style.textContent = `
      :host { display: block; }
      .wrap { container-type: inline-size; width: 100%; }
      .card {
        display: flex; flex-direction: row; aspect-ratio: 5 / 3; overflow: hidden;
        border-radius: var(--ha-card-border-radius, 12px);
        border: 1px solid rgba(0,0,0,.18);
        font-family: "Barlow Condensed", "Arial Narrow", sans-serif; color: #18181a;
        background: #fff;
      }
      .scene { flex: 0 0 50%; min-width: 0; background: #fff; }
      .scene img { display: block; width: 100%; height: 100%; object-fit: contain; }
      .panel {
        flex: 1; min-width: 0; box-sizing: border-box; display: flex; flex-direction: column;
        align-items: center; text-align: center; padding: 4cqw 3.5cqw 2.5cqw;
        border-left: 1cqw solid #18181a;
      }
      .headline { font-weight: 900; font-size: 20cqw; line-height: 19cqw; white-space: nowrap; }
      .headline.long { font-size: 11cqw; }
      .sub { display: flex; align-items: center; gap: 1.5cqw; font-weight: 600; font-size: 6cqw; line-height: 1.1; white-space: nowrap; }
      .sub[hidden] { display: none; }
      .clock { width: 6cqw; height: 6cqw; flex: none; }
      .strip { margin-top: auto; width: 100%; }
      .strip svg { display: block; width: 100%; height: auto; overflow: visible; }
      .footer { font-weight: 600; font-size: 2.6cqw; line-height: 1; margin-top: 2cqw; }
      @container (max-width: 520px) {
        .card { flex-direction: column; aspect-ratio: auto; }
        .scene { flex: none; height: 72cqw; }
        .panel { padding: 3cqw 5cqw 4cqw; border-left: 0; border-top: 1.5cqw solid #18181a; }
        .headline { font-size: 32cqw; line-height: 30cqw; }
        .headline.long { font-size: 21cqw; line-height: 24cqw; }
        .sub { font-size: 10cqw; }
        .clock { width: 10cqw; height: 10cqw; }
        .strip { margin-top: 7cqw; }
        .footer { font-size: 4.6cqw; margin-top: 3cqw; }
      }`;

    const wrap = el('div', 'wrap');
    const card = el('div', 'card');
    card.setAttribute('role', 'img');

    const scene = el('div', 'scene');
    const img = el('img');
    img.alt = '';
    scene.append(img);

    const panel = el('div', 'panel');
    const headline = el('div', 'headline');

    const sub = el('div', 'sub');
    // Inline SVG clock; hands are rotated to the until time in _render.
    const clock = svgEl('svg', { class: 'clock', viewBox: '0 0 24 24', 'aria-hidden': 'true' });
    clock.append(
      svgEl('circle', { cx: 12, cy: 12, r: 9.5, fill: 'none', stroke: 'currentColor', 'stroke-width': 2 }),
      svgEl('line', { class: 'hour-hand', x1: 12, y1: 12, x2: 12, y2: 7, stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round' }),
      svgEl('line', { class: 'min-hand', x1: 12, y1: 12, x2: 12, y2: 4.5, stroke: 'currentColor', 'stroke-width': 1.6, 'stroke-linecap': 'round' }),
    );
    const label = el('span');
    sub.append(clock, label);

    // Inline SVG day strip, 8:00-18:00.
    const strip = el('div', 'strip');
    const stripSvg = svgEl('svg', { viewBox: '0 -16 600 96', 'aria-hidden': 'true' });
    stripSvg.append(svgEl('rect', { x: 0, y: 0, width: 600, height: 48, fill: '#fff' }));
    const eventsG = svgEl('g', { class: 'events' });
    const outline = svgEl('rect', { x: 0, y: 0, width: 600, height: 48, fill: 'none', stroke: '#18181a', 'stroke-width': 5 });
    const nowMark = svgEl('g');
    nowMark.append(
      svgEl('line', { y1: 0, y2: 48, stroke: '#18181a', 'stroke-width': 5 }),
      svgEl('path', { d: 'M-12 -18H12L0 0Z', fill: 'currentColor' }),
    );
    stripSvg.append(eventsG, outline, nowMark);
    for (const [x, anchor, txt] of [[0, 'start', '8a'], [120, 'middle', '10a'], [240, 'middle', '12p'], [360, 'middle', '2p'], [480, 'middle', '4p'], [600, 'end', '6p']]) {
      const t = svgEl('text', { x, y: 76, 'text-anchor': anchor, 'font-size': 28, 'font-weight': 600, fill: 'currentColor' });
      t.textContent = txt;
      stripSvg.append(t);
    }
    strip.append(stripSvg);

    const footer = el('div', 'footer');
    panel.append(headline, sub, strip, footer);
    card.append(scene, panel);
    wrap.append(card);
    this.shadowRoot.append(style, wrap);
    this._els = {
      card, img, panel, headline, sub, clock,
      hourHand: clock.querySelector('.hour-hand'),
      minHand: clock.querySelector('.min-hand'),
      label, eventsG, nowMark, footer,
    };
  }

  setConfig(config) {
    this._config = {
      entity: 'sensor.office_door_status',
      schedule: 'sensor.office_door_schedule',
      ...(config || {}),
    };
    this._lastStatus = undefined;
    this._lastSchedule = undefined;
    if (this._hass) {
      const h = this._hass;
      this._hass = null;
      this.hass = h; // force a render under the new config
    }
  }

  set hass(hass) {
    this._hass = hass;
    const status = hass?.states?.[this._config.entity];
    const schedule = hass?.states?.[this._config.schedule];
    if (status === this._lastStatus && schedule === this._lastSchedule) return;
    this._lastStatus = status;
    this._lastSchedule = schedule;
    this._render();
  }

  get hass() { return this._hass; }

  connectedCallback() {
    if (!this._timer) this._timer = setInterval(() => this._updateFooter(), 60000);
    if (this._lastStatus === undefined && this._hass) this._render();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._timer = null;
  }

  getCardSize() { return 4; }

  getGridOptions() {
    return { columns: 'full', rows: 'auto' };
  }

  _render() {
    const e = this._els;
    const st = this._lastStatus;
    const state = st && STATES[st.state] ? st.state : 'unknown';
    const info = STATES[state];
    const attrs = st?.attributes || {};
    const labelText = st ? (attrs.label || '') : 'No calendar yet';
    const until = st ? (attrs.until || '') : '';
    const timeline = Array.isArray(attrs.timeline) ? attrs.timeline : [];
    const now = typeof attrs.now === 'number' ? attrs.now : Number(attrs.now);
    this._manual = attrs.manual === true;

    e.img.src = info.img;
    e.panel.style.background = info.bg;
    e.panel.style.color = info.fg;
    e.headline.textContent = info.h;
    e.headline.classList.toggle('long', info.h.length > 5);
    e.label.textContent = labelText;
    e.sub.hidden = !labelText;

    // Clock shows the until time; hidden when there is none.
    const m = /(\d{1,2}):(\d{2})/.exec(until || '');
    e.clock.style.display = m ? '' : 'none';
    if (m) {
      const hh = (+m[1]) % 12, mm = +m[2];
      e.hourHand.setAttribute('transform', `rotate(${(hh + mm / 60) * 30} 12 12)`);
      e.minHand.setAttribute('transform', `rotate(${mm * 6} 12 12)`);
    }

    // Strip: clip events to 8:00-18:00, then the now marker.
    e.eventsG.replaceChildren();
    // Busiest kind last, so it shows on top where events overlap.
    const order = 'fba';
    for (const ev of [...timeline].sort((x, y) => order.indexOf(x[2]) - order.indexOf(y[2]))) {
      if (!Array.isArray(ev)) continue;
      const s = Math.max(+ev[0], DAY_START), en = Math.min(+ev[1], DAY_END);
      if (!(en > s)) continue;
      e.eventsG.append(svgEl('rect', {
        x: s - DAY_START, y: 0, width: en - s, height: 48, stroke: '#18181a', 'stroke-width': 3,
        fill: KIND_FILL[ev[2]] || KIND_FILL.b,
      }));
    }
    if (Number.isFinite(now) && now >= DAY_START && now <= DAY_END) {
      e.nowMark.setAttribute('transform', `translate(${now - DAY_START})`);
      e.nowMark.style.display = '';
    } else {
      e.nowMark.style.display = 'none';
    }

    e.card.setAttribute('aria-label', labelText ? `${info.a}. ${labelText}` : info.a);
    this._updateFooter();
  }

  _updateFooter() {
    const raw = this._lastSchedule?.state;
    let synced = 'never synced';
    if (raw && raw !== 'unknown' && raw !== 'unavailable') {
      const t = Date.parse(raw);
      if (!Number.isNaN(t)) {
        const sec = Math.max(0, Math.floor((Date.now() - t) / 1000));
        if (sec < 60) synced = 'synced just now';
        else if (sec < 3600) { const n = Math.floor(sec / 60); synced = `synced ${n} min ago`; }
        else if (sec < 86400) { const n = Math.floor(sec / 3600); synced = `synced ${n} hr ago`; }
        else { const n = Math.floor(sec / 86400); synced = `synced ${n} day${n === 1 ? '' : 's'} ago`; }
      }
    }
    this._els.footer.textContent = this._manual ? `set by hand · ${synced}` : synced;
  }
}

customElements.define('office-door-card', OfficeDoorCard);
window.customCards = window.customCards || [];
window.customCards.push({ type: 'office-door-card', name: 'Office Door', description: 'Office door status with day strip.' });
