import { gsap } from 'gsap';

const avatarApi = (style, seed) => {
  const safeStyle = /^[a-z-]+$/.test(style || '') ? style : 'lorelei';
  return `https://api.dicebear.com/11.x/${safeStyle}/svg?seed=${encodeURIComponent(seed || 'common-grounds')}`;
};

export function initAccountForms() {
  document.querySelectorAll('[data-avatar-picker]').forEach((form) => {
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

  document.querySelectorAll('[data-demo-login]').forEach((button) => {
    button.addEventListener('click', () => {
      const form = button.closest('.auth-form-panel')?.querySelector('form');
      if (!form) return;
      const email = form.querySelector('[name="email"]');
      const password = form.querySelector('[name="password"]');
      if (email) email.value = button.dataset.email || '';
      if (password) password.value = button.dataset.password || '';
      email?.focus();
    });
  });

  document.querySelectorAll('[data-avatar-preview]').forEach((preview) => {
    preview.addEventListener('load', () => gsap.fromTo(preview, { scale: 0.94, autoAlpha: 0.75 }, { scale: 1, autoAlpha: 1, duration: 0.22, ease: 'power2.out' }));
  });
}
