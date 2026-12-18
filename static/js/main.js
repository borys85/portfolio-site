// main.js — UI logic: language switching, mobile menu, lead form submission

const SUPPORTED_LANGS = ['ru', 'en', 'cn'];
const DEFAULT_LANG = 'ru';
const LANG_STORAGE_KEY = 'lang';

let translations = {};
let currentLang = DEFAULT_LANG;

/** Resolve a dot-path key ("hero.subtitle") inside the translations object. */
function t(key) {
  return key
    .split('.')
    .reduce((obj, part) => (obj && typeof obj === 'object' ? obj[part] : undefined), translations[currentLang]);
}

/** Apply translations to the page. Elements are marked with data-i18n* attributes. */
function applyLanguage(lang) {
  if (!SUPPORTED_LANGS.includes(lang) || !translations[lang]) lang = DEFAULT_LANG;
  currentLang = lang;

  // Text content
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const value = t(el.dataset.i18n);
    if (typeof value === 'string') el.textContent = value;
  });

  // HTML content (for strings that contain markup, e.g. highlighted words)
  document.querySelectorAll('[data-i18n-html]').forEach((el) => {
    const value = t(el.dataset.i18nHtml);
    if (typeof value === 'string') el.innerHTML = value;
  });

  // Placeholders
  document.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
    const value = t(el.dataset.i18nPlaceholder);
    if (typeof value === 'string') el.placeholder = value;
  });

  // <html lang>, <title> and active state of the language buttons
  document.documentElement.lang = lang === 'cn' ? 'zh-CN' : lang;
  const title = t('meta.title');
  if (typeof title === 'string') document.title = title;

  document.querySelectorAll('.lang-btn').forEach((btn) => {
    const active = btn.dataset.lang === lang;
    btn.classList.toggle('bg-accent/15', active);
    btn.classList.toggle('text-accent', active);
  });

  localStorage.setItem(LANG_STORAGE_KEY, lang);
}

/** Show a success/error message under the form. */
function showFormMessage(text, isError) {
  const box = document.getElementById('form-message');
  if (!box) return;
  box.textContent = text;
  box.classList.remove('hidden');
  box.classList.toggle('bg-emerald-500/10', !isError);
  box.classList.toggle('text-emerald-400', !isError);
  box.classList.toggle('border', !isError);
  box.classList.toggle('border-emerald-500/30', !isError);
  box.classList.toggle('bg-red-500/10', isError);
  box.classList.toggle('text-red-400', isError);
  box.classList.toggle('border-red-500/30', isError);
}

/** Submit the lead form via fetch to /api/submit-lead. */
function initLeadForm() {
  const form = document.getElementById('lead-form');
  if (!form) return;

  const submitBtn = form.querySelector('button[type="submit"]');

  // NOTE: use form.elements — `form.name` returns the form's own name attribute, not the input
  const fields = {
    name: form.elements['name'],
    contact: form.elements['contact'],
    description: form.elements['description'],
    budget: form.elements['budget'],
  };

  form.addEventListener('submit', async (e) => {
    e.preventDefault();

    const data = {
      name: fields.name.value.trim(),
      contact: fields.contact.value.trim(),
      description: fields.description.value.trim(),
      budget: fields.budget.value || null,
    };

    // Client-side checks mirroring the server schema
    if (!data.name || !data.contact || !data.description) {
      showFormMessage('Заполните обязательные поля / Please fill in the required fields', true);
      return;
    }
    if (data.name.length < 2) {
      showFormMessage('Имя должно быть не короче 2 символов / Name must be at least 2 characters', true);
      return;
    }
    if (data.contact.length < 3) {
      showFormMessage('Контакт должен быть не короче 3 символов / Contact must be at least 3 characters', true);
      return;
    }
    if (data.description.length < 10) {
      showFormMessage(
        'Описание задачи должно быть не короче 10 символов / Description must be at least 10 characters',
        true
      );
      return;
    }

    submitBtn.disabled = true;
    const originalLabel = submitBtn.querySelector('span')?.textContent;

    try {
      const res = await fetch('/api/submit-lead', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });

      if (!res.ok) {
        // Surface the server's validation details (FastAPI 422) when available
        const err = await res.json().catch(() => ({}));
        let detail = '';
        if (Array.isArray(err.detail)) {
          detail = err.detail
            .map((d) => (Array.isArray(d.loc) ? d.loc[d.loc.length - 1] : '') + ': ' + d.msg)
            .join('; ');
        } else if (typeof err.detail === 'string') {
          detail = err.detail;
        }
        throw new Error(detail || `HTTP ${res.status}`);
      }

      form.reset();
      showFormMessage(
        currentLang === 'cn'
          ? '请求已发送！我会在24小时内回复您。'
          : currentLang === 'en'
            ? 'Request sent! I will get back to you within 24 hours.'
            : 'Заявка отправлена! Отвечу в течение суток.',
        false
      );
    } catch (err) {
      console.error('Lead submission failed:', err);
      showFormMessage(
        err.message && !err.message.startsWith('Failed to fetch')
          ? err.message
          : currentLang === 'cn'
            ? '发送失败，请稍后重试。'
            : currentLang === 'en'
              ? 'Failed to send. Please try again later.'
              : 'Не удалось отправить. Попробуйте позже.',
        true
      );
    } finally {
      submitBtn.disabled = false;
      if (originalLabel) submitBtn.querySelector('span').textContent = originalLabel;
    }
  });
}

document.addEventListener('DOMContentLoaded', async () => {
  // --- Language switching ---
  try {
    const res = await fetch('/static/js/translations.json');
    translations = await res.json();
  } catch (err) {
    console.error('Failed to load translations.json', err);
  }

  const savedLang = localStorage.getItem(LANG_STORAGE_KEY);
  applyLanguage(savedLang || DEFAULT_LANG);

  document.querySelectorAll('.lang-btn').forEach((btn) => {
    btn.addEventListener('click', () => applyLanguage(btn.dataset.lang));
  });

  // Mobile menu toggle
  const menuBtn = document.getElementById('menu-btn');
  const mobileMenu = document.getElementById('mobile-menu');

  if (menuBtn && mobileMenu) {
    menuBtn.addEventListener('click', () => {
      mobileMenu.classList.toggle('hidden');
    });

    // Close the menu after clicking a link
    mobileMenu.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', () => mobileMenu.classList.add('hidden'));
    });
  }

  // Lead form submission
  initLeadForm();
});