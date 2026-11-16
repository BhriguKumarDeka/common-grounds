import '../css/main.css';
import Alpine from 'alpinejs';
import htmx from 'htmx.org';
import { setupTransitions } from './transitions.js';
import { initAnimations } from './animations.js';

// Attach to window for inline template access
window.Alpine = Alpine;
window.htmx = htmx;

// Setup integrations
setupTransitions(htmx, Alpine);

// Start Alpine
Alpine.start();

// Initialize ScrollTrigger animations on DOM load
document.addEventListener('DOMContentLoaded', () => {
  initAnimations();
});
