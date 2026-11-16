import '../css/main.css';
import Alpine from 'alpinejs';
import htmx from 'htmx.org';
import { setupTransitions } from './transitions.js';
import { initAnimations } from './animations.js';
import { initNeighborhoodRadar, initLocationPicker, initMiniMap } from './map.js';

// Attach to window for Alpine and inline template access
window.Alpine = Alpine;
window.htmx = htmx;
window.initNeighborhoodRadar = initNeighborhoodRadar;
window.initLocationPicker = initLocationPicker;
window.initMiniMap = initMiniMap;

// Theme Manager: Dark / Light Mode
window.themeManager = {
  theme: localStorage.theme || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'),
  init() {
    this.apply();
  },
  toggle() {
    this.theme = this.theme === 'dark' ? 'light' : 'dark';
    localStorage.theme = this.theme;
    this.apply();
  },
  apply() {
    if (this.theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }
};
window.themeManager.init();

// Setup integrations
setupTransitions(htmx, Alpine);

// Start Alpine
Alpine.start();

// Initialize ScrollTrigger animations on DOM load
document.addEventListener('DOMContentLoaded', () => {
  initAnimations();
});
