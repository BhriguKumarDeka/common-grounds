import { gsap } from 'gsap';

const avatarApi = (style, seed) => {
  const safeStyle = /^[a-z-]+$/.test(style || '') ? style : 'lorelei';
  return `https://api.dicebear.com/11.x/${safeStyle}/svg?seed=${encodeURIComponent(seed || 'common-grounds')}`;
};

export function installAvatarFallbacks() {
  const isDicebearAvatar = (image) => image instanceof HTMLImageElement
    && image.src.startsWith('https://api.dicebear.com/');

  const showFallback = (image) => {
    if (!isDicebearAvatar(image) || image.dataset.avatarFallbackApplied === 'true') return;
    const fallback = document.createElement('span');
    fallback.className = image.className;
    fallback.dataset.avatarFallbackFor = 'dicebear';
    fallback.textContent = image.dataset.avatarFallback
      || image.alt.trim().charAt(0).toLocaleUpperCase()
      || '?';
    fallback.setAttribute('role', 'img');
    fallback.setAttribute('aria-label', image.alt || 'Avatar unavailable');
    fallback.style.cssText = 'display:grid;place-items:center;flex:0 0 auto;border-radius:inherit;background:#dbeafe;color:#075985;font-weight:700;';
    image.before(fallback);
    image.hidden = true;
    image.dataset.avatarFallbackApplied = 'true';
  };

  const restoreImage = (image) => {
    if (!isDicebearAvatar(image)) return;
    image.parentElement?.querySelector('[data-avatar-fallback-for="dicebear"]')?.remove();
    image.hidden = false;
    delete image.dataset.avatarFallbackApplied;
  };

  document.querySelectorAll('img[src^="https://api.dicebear.com/"]').forEach((image) => {
    image.addEventListener('error', () => showFallback(image));
    image.addEventListener('load', () => restoreImage(image));
    if (image.complete && image.naturalWidth === 0) showFallback(image);
  });

  // Feed cards can arrive after page load through HTMX.
  document.addEventListener('error', (event) => showFallback(event.target), true);
}

let demoLoginDelegated = false;

export function initAccountForms() {
  document.querySelectorAll('[data-avatar-picker]').forEach((form) => {
    if (form.dataset.avatarPickerBound === 'true') return;
    form.dataset.avatarPickerBound = 'true';
    const preview = form.querySelector('[data-avatar-preview]');
    const style = form.querySelector('[name="avatar_style"]');
    const upload = form.querySelector('[name="profile_image"]');
    const clear = form.querySelector('[name="profile_image-clear"]');
    const seed = preview?.dataset.avatarSeed || 'common-grounds';
    const hasCurrentCustomImage = preview?.dataset.customImage === 'true';
    const savedPreviewUrl = preview?.src;
    if (!preview || !style || !upload) return;

    let localPreviewUrl = null;
    const showGeneratedAvatar = () => {
      if (localPreviewUrl) URL.revokeObjectURL(localPreviewUrl);
      localPreviewUrl = null;
      preview.src = avatarApi(style.value, seed);
    };

    style.addEventListener('change', () => {
      if (!upload.files?.length && (!hasCurrentCustomImage || clear?.checked)) showGeneratedAvatar();
    });
    upload.addEventListener('change', () => {
      const file = upload.files?.[0];
      if (!file) return showGeneratedAvatar();
      if (localPreviewUrl) URL.revokeObjectURL(localPreviewUrl);
      localPreviewUrl = URL.createObjectURL(file);
      preview.src = localPreviewUrl;
      if (clear) clear.checked = false;
    });
    clear?.addEventListener('change', () => {
      if (clear.checked) {
        upload.value = '';
        showGeneratedAvatar();
      } else if (hasCurrentCustomImage) {
        if (localPreviewUrl) URL.revokeObjectURL(localPreviewUrl);
        localPreviewUrl = null;
        preview.src = savedPreviewUrl;
      }
    });
    form.addEventListener('submit', () => {
      if (localPreviewUrl) URL.revokeObjectURL(localPreviewUrl);
    }, { once: true });
  });

  if (!demoLoginDelegated) {
    demoLoginDelegated = true;
    document.addEventListener('click', (event) => {
      const button = event.target instanceof Element ? event.target.closest('[data-demo-login]') : null;
      if (!button) return;
      const panel = button.closest('.auth-form-panel') || document;
      const form = panel.querySelector('form');
      if (!form) return;
      const email = form.querySelector('[name="email"]');
      const password = form.querySelector('[name="password"]');
      if (email) {
        email.value = button.dataset.email || '';
        email.dispatchEvent(new Event('input', { bubbles: true }));
      }
      if (password) {
        password.value = button.dataset.password || '';
        password.dispatchEvent(new Event('input', { bubbles: true }));
      }
      panel.querySelectorAll('[data-demo-login]').forEach((item) => item.classList.remove('is-active'));
      button.classList.add('is-active');
      const status = panel.querySelector('[data-demo-status]');
      if (status) {
        status.textContent = `Filled ${button.textContent.trim()} credentials — click Continue to sign in.`;
      }
      form.querySelector('button[type="submit"]')?.focus();
    });
  }

  document.querySelectorAll('[data-avatar-preview]').forEach((preview) => {
    if (preview.dataset.previewBound === 'true') return;
    preview.dataset.previewBound = 'true';
    preview.addEventListener('load', () => gsap.fromTo(preview, { scale: 0.94, autoAlpha: 0.75 }, { scale: 1, autoAlpha: 1, duration: 0.22, ease: 'power2.out' }));
  });
}
