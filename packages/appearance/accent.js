/* eslint-env browser */
/** Shared by both Next apps and the self-contained pilot exports. No server or account state. */
(() => {
  if (typeof window === 'undefined' || customElements.get('mdhaps-accent')) return;

  const accentPreference = 'mdhaps.accent.v1';
  const project = document.documentElement.getAttribute('data-project-accent');
  const fallback = /^#[0-9a-f]{6}$/i.test(project) ? project.toLowerCase() : '#19bdd0';
  const presets = [
    '#ff612f',
    '#eea305',
    '#ef4458',
    '#df3482',
    '#ad5632',
    '#2274ee',
    '#19bdd0',
    '#00b888',
    '#84c429',
    '#60758c',
  ];
  const messages = {
    ru: [
      'Выбрать акцентный цвет',
      'Акцентный цвет',
      'Свой цвет',
      'По умолчанию',
      'Оранжевый Янтарный Коралловый Розовый Терракотовый Синий Бирюзовый Изумрудный Лаймовый Сланцевый',
    ],
    en: [
      'Choose accent color',
      'Accent color',
      'Custom color',
      'Reset',
      'Orange Amber Coral Pink Terracotta Blue Cyan Emerald Lime Slate',
    ],
    de: ['Akzentfarbe wählen', 'Akzentfarbe', 'Eigene Farbe', 'Zurücksetzen'],
    es: ['Elegir color de acento', 'Color de acento', 'Personalizado', 'Restablecer'],
    fr: ['Choisir la couleur d’accent', 'Couleur d’accent', 'Personnaliser', 'Réinitialiser'],
    pt: ['Escolher cor de destaque', 'Cor de destaque', 'Personalizar', 'Redefinir'],
    zh: ['选择强调色', '强调色', '自定义颜色', '恢复默认'],
    ja: ['アクセントカラーを選択', 'アクセントカラー', 'カスタムカラー', 'リセット'],
    ar: ['اختيار لون التمييز', 'لون التمييز', 'لون مخصص', 'إعادة تعيين'],
    hi: ['एक्सेंट रंग चुनें', 'एक्सेंट रंग', 'पसंदीदा रंग', 'रीसेट'],
  };
  const valid = (value) => typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value);

  function stored() {
    try {
      const value = localStorage.getItem(accentPreference);
      if (valid(value)) return value.toLowerCase();
    } catch {
      /* Local files and privacy settings can block storage. */
    }
    return fallback;
  }

  function mix(rgb, target, weight) {
    return rgb.map((channel) => Math.round(channel * (1 - weight) + target * weight));
  }

  function luminance(rgb) {
    return rgb.reduce((sum, channel, i) => {
      const c = channel / 255;
      return (
        sum +
        [0.2126, 0.7152, 0.0722][i] * (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
      );
    }, 0);
  }

  // Keep the exact selected swatch, with separate derived shades for links and controls.
  function apply(value) {
    const rgb = value
      .slice(1)
      .match(/../g)
      .map((part) => parseInt(part, 16));
    const on = luminance(rgb) > 0.179 ? '#000000' : '#ffffff';
    let light = rgb;
    let dark = rgb;
    while (luminance(light) > 0.125) light = mix(light, 0, 0.06);
    while (luminance(dark) < 0.46) dark = mix(dark, 255, 0.08);
    const style = document.documentElement.style;
    style.setProperty('--brand', value);
    style.setProperty('--brand-on', on);
    style.setProperty('--brand-rgb', rgb.join(' '));
    style.setProperty('--brand-text-rgb', light.join(' '));
    style.setProperty('--brand-dark-rgb', dark.join(' '));
    style.setProperty('--brand-hover-rgb', mix(light, 0, 0.17).join(' '));
    style.setProperty('--brand-dark-hover-rgb', mix(dark, 255, 0.24).join(' '));
    const mid =
      luminance(rgb) > 0.7 ? mix(rgb, 0, 0.25) : luminance(rgb) < 0.07 ? mix(rgb, 255, 0.32) : rgb;
    const variants = {
      ink: mix(mid, 0, 0.65),
      mid: mix(mid, 0, 0.27),
      light: mix(mid, 255, 0.51),
      pale: mix(mid, 255, 0.86),
      text: light,
    };
    for (const [label, color] of Object.entries(variants)) {
      style.setProperty('--brand-' + label, 'rgb(' + color.join(' ') + ')');
    }
    active = value;
    document.querySelectorAll('mdhaps-accent').forEach((picker) => picker.sync?.());
  }
  let guest = stored();
  let active = guest;
  apply(active);
  function choose(value) {
    if (value !== null && !valid(value)) return;
    const color = value?.toLowerCase() ?? null;
    apply(color ?? fallback);
    if (AccentPicker.onPick) AccentPicker.onPick(color);
    else AccentPicker.saveGuest(active);
  }
  window.addEventListener('storage', (event) => {
    if (event.key !== accentPreference && event.key !== null) return;
    guest = stored();
    if (AccentPicker.onGuestChange) AccentPicker.onGuestChange();
    else apply(guest);
  });

  const markup = `
    <style>
      :host { display:inline-block; width:40px; height:40px; flex-shrink:0; color:inherit; vertical-align:middle; }
      * { box-sizing:border-box; }
      button,input { color:inherit; background:none; border:0; font:inherit; min-width:0; }
      button { cursor:pointer; padding:0; }
      button:focus-visible,input:focus-visible { outline:2px solid currentColor; outline-offset:3px; }
      .trigger { display:grid; place-items:center; border-radius:100%; width:36px; height:36px; margin:2px; background:conic-gradient(from 90deg,#f4552c,#fdb328,#b5e528,#1fca95,#17c5dc,#307af1,#6d6ce8,#fb5487,#f4552c); }
      .trigger::before { content:''; box-sizing:border-box; display:block; width:25px; height:25px; border-radius:100%; border:3px solid light-dark(white,#15191e); background:var(--brand); }
      .trigger:hover { box-shadow:0 0 0 2px color-mix(in srgb,var(--brand),transparent 68%); }
      .menu { position:fixed; inset:auto; margin:0; z-index:105; width:min(260px,calc(100vw - 24px)); max-height:calc(100dvh - 24px); overflow:auto; padding:16px;
        color:light-dark(#20272e,#f3f6f8); background:light-dark(#fff,#1d2228); border:1px solid light-dark(#dce2e5,#40464c); border-radius:17px;
        font:500 14px/1.4 system-ui,sans-serif; box-shadow:0 12px 46px #101b2926,0 2px 7px #101b2912; }
      [hidden] {display:none}
      .title {font-size:11px; font-weight:700;text-transform:uppercase;letter-spacing:.075em; opacity:.76}
      .swatches {display:grid;grid-template-columns:repeat(5,1fr);margin:11px -3px 12px;}
      .tone {height:42px;display:grid;place-items:center;border-radius:10px}
      .tone::before {content:'';background:var(--tone);width:28px;height:28px;border-radius:50%;box-shadow:inset 0 0 0 1px #0001}
      .tone:hover::before {transform:scale(1.08)}
      .tone[aria-pressed=true]::before {outline:2px solid currentColor;outline-offset:3px}
      .custom {display:flex;align-items:center;justify-content:space-between;gap:8px;border-block-start:1px solid #86929c45;padding-block-start:13px}
      .well {display:inline-flex; align-items:center;gap:6px;cursor:pointer}
      input[type=color] {appearance:none;background:var(--brand);cursor:pointer;width:28px;height:28px;padding:0;border-radius:8px;overflow:hidden;box-shadow:inset 0 0 0 1px #8b95a455;flex-shrink:0}
      input[type=color]::-webkit-color-swatch-wrapper {padding:0}
      input[type=color]::-webkit-color-swatch {border:none}
      .hex {font:13px/1.3 ui-monospace,monospace;width:88px; padding:8px; border:1px solid #84909880;border-radius:8px;text-transform:uppercase}
      .hex[aria-invalid=true] {border-color:#dc3c37}
      .bottom {margin-top:13px;display:flex;gap:6px;align-items:center;justify-content:space-between;font-size:12px}
      :host([data-save-error]) .bottom span {color:light-dark(#ba1b2e,#ff938b)}
      :host([data-save-error]) .trigger {outline:2px solid light-dark(#ba1b2e,#ff938b)}
      .reset {font-weight:600;text-decoration:underline;text-underline-offset:3px}
      @media (forced-colors: active) {
        .trigger,.trigger::before,.tone::before,input[type=color] {forced-color-adjust:none;border:1px solid CanvasText}
        .trigger::before {border:3px solid Canvas}
        .trigger:focus-visible,.tone[aria-pressed=true]::before,input[type=color]:focus-visible {outline-color:CanvasText}
      }
    </style>
    <button type="button" class="trigger" aria-expanded="false" aria-controls="palette"></button>
    <div id="palette" class="menu" role="group" hidden>
      <div class="title"></div><div class="swatches"></div>
      <div class="custom"><label class="well"><input type="color"><span></span></label>
      <input class="hex" type="text" dir="ltr" aria-label="HEX" placeholder="#19BDD0" maxlength="7" spellcheck="false" autocomplete="off"></div>
      <div class="bottom"><span aria-live="polite"></span><button type="button" class="reset"></button></div>
    </div>`;

  class AccentPicker extends HTMLElement {
    // Offline reports use only guest storage. The apps attach their profile adapter here.
    static showSaveError(failed) {
      document.querySelectorAll('mdhaps-accent').forEach((picker) => {
        if (picker.hasAttribute('data-save-error') !== failed) {
          picker.toggleAttribute('data-save-error', failed);
          picker.sync?.();
        }
      });
    }
    static get defaultColor() {
      return fallback;
    }
    static get guestColor() {
      return guest;
    }
    static display(value) {
      if (valid(value) && value !== active) apply(value);
    }
    static saveGuest(value) {
      guest = value;
      try {
        localStorage.setItem(accentPreference, guest);
      } catch {
        /* In-memory choice remains usable. */
      }
    }

    static get observedAttributes() {
      return ['lang'];
    }
    connectedCallback() {
      this.controller = new AbortController();
      const signal = { signal: this.controller.signal };
      const root = this.shadowRoot || this.attachShadow({ mode: 'open' });
      root.innerHTML = markup;
      const get = (selector) => root.querySelector(selector);
      const button = get('.trigger'),
        menu = get('.menu'),
        native = get('[type=color]'),
        hex = get('.hex');
      const swatches = presets.map((color) => {
        const tone = document.createElement('button');
        tone.className = 'tone';
        tone.type = 'button';
        tone.style.setProperty('--tone', color);
        tone.onclick = () => choose(color);
        get('.swatches').append(tone);
        return tone;
      });
      this.localize = () => {
        const lang = (this.lang || document.documentElement.lang || 'en').split('-')[0];
        const [title, heading, custom, reset, names] = messages[lang] || messages.en;
        const labels = names?.split(' ') || presets;
        button.title = title;
        button.setAttribute('aria-label', title);
        menu.setAttribute('aria-label', heading);
        get('.title').textContent = heading;
        get('.well span').textContent = custom;
        get('.reset').textContent = reset;
        swatches.forEach((tone, index) => {
          tone.title = labels[index];
          tone.setAttribute('aria-label', heading + ' ' + tone.title);
        });
        this.sync = () => {
          native.value = active;
          hex.value = active;
          hex.removeAttribute('aria-invalid');
          swatches.forEach((tone, i) =>
            tone.setAttribute('aria-pressed', String(presets[i] === active))
          );
          get('.bottom span').textContent = this.hasAttribute('data-save-error')
            ? {
                ru: 'Не сохранено',
                de: 'Nicht gespeichert',
                es: 'Sin guardar',
                fr: 'Non enregistré',
                pt: 'Não guardado',
                zh: '未保存',
                ja: '未保存',
                ar: 'لم يُحفظ',
                hi: 'सहेजा नहीं गया',
              }[lang] || 'Not saved'
            : labels[presets.indexOf(active)] || active.toUpperCase();
        };
        this.sync();
      };
      this.localize();
      const topLayer = typeof menu.showPopover === 'function';
      if (topLayer) menu.setAttribute('popover', 'manual');
      const position = () => {
        if (menu.hidden) return;
        const rect = button.getBoundingClientRect();
        const available = document.documentElement.clientWidth - menu.offsetWidth - 12;
        menu.style.left =
          Math.max(12, Math.min(available, rect.left + (rect.width - menu.offsetWidth) / 2)) + 'px';
        menu.style.top =
          Math.max(12, Math.min(rect.bottom + 12, innerHeight - menu.offsetHeight - 12)) + 'px';
      };
      const close = () => {
        if (menu.hidden) return;
        if (topLayer) menu.hidePopover();
        menu.hidden = true;
        button.setAttribute('aria-expanded', 'false');
      };
      button.onclick = () => {
        if (!menu.hidden) return close();
        menu.hidden = false;
        if (topLayer) menu.showPopover();
        button.setAttribute('aria-expanded', 'true');
        position();
      };
      get('.reset').onclick = () => choose(null);
      native.oninput = () => choose(native.value);
      hex.onfocus = () => hex.select();
      hex.oninput = () => {
        const color = '#' + hex.value.trim().replace(/^#/, '');
        if (valid(color)) choose(color);
        else hex.setAttribute('aria-invalid', 'true');
      };
      hex.onblur = () => this.sync();
      // WebKit can leave focus on the document after a swatch click. Handle Escape
      // before the surrounding dialog, but only while the palette is open.
      document.addEventListener(
        'keydown',
        (event) => {
          if (event.key === 'Escape' && !menu.hidden) {
            event.preventDefault();
            event.stopPropagation();
            close();
            button.focus();
          }
          if (event.key === 'Enter' && root.activeElement === hex) {
            event.preventDefault();
            hex.blur();
            button.focus();
          }
        },
        { ...signal, capture: true }
      );
      const outside = (event) => {
        if (!event.composedPath().includes(this)) close();
      };
      document.addEventListener('pointerdown', outside, signal);
      document.addEventListener('focusin', outside, signal);
      window.addEventListener('resize', position, signal);
      window.addEventListener('scroll', position, { ...signal, capture: true, passive: true });
    }
    attributeChangedCallback() {
      this.localize?.();
    }
    disconnectedCallback() {
      this.controller?.abort();
    }
  }
  customElements.define('mdhaps-accent', AccentPicker);
  document
    .querySelectorAll('[data-accent-picker]')
    .forEach((node) => node.replaceWith(document.createElement('mdhaps-accent')));
})();
