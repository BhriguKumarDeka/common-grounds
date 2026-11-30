import '../css/main.css';
import Alpine from 'alpinejs';
import htmx from 'htmx.org';
import { setupTransitions } from './transitions.js';
import { initAnimations } from './animations.js';
import { initNeighborhoodRadar, initLocationPicker, initMiniMap } from './map.js';
import { reportWizard } from './report-wizard.js';
import { initAccountForms, installAvatarFallbacks } from './account-forms.js';

// Attach to window for Alpine and inline template access
window.Alpine = Alpine;
window.htmx = htmx;
Alpine.data('reportWizard', reportWizard);
window.initNeighborhoodRadar = initNeighborhoodRadar;
window.initLocationPicker = initLocationPicker;
window.initMiniMap = initMiniMap;

// Theme Manager: Dark / Light Mode
window.themeManager = {
  get theme() {
    return localStorage.theme || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  },
  set theme(val) {
    localStorage.theme = val;
  },
  init() {
    this.apply();
  },
  toggle() {
    this.theme = this.theme === 'dark' ? 'light' : 'dark';
    this.apply();
  },
  apply() {
    const isDark = this.theme === 'dark';
    document.documentElement.classList.toggle('dark', isDark);
    document.documentElement.style.colorScheme = isDark ? 'dark' : 'light';
  }
};
window.themeManager.init();

// Setup integrations
setupTransitions(htmx, Alpine);

// Start Alpine
Alpine.start();

// Initialize ScrollTrigger animations on DOM load
document.addEventListener('DOMContentLoaded', () => {
  installAvatarFallbacks();
  initAccountForms();
  initAnimations();
});
