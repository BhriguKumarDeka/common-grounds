import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);

/**
 * Initialize View Transitions & HTMX Lifecycles
 * @param {import('htmx.org')} htmx
 * @param {import('alpinejs').default} Alpine
 */
export function setupTransitions(htmx, Alpine) {
  // Enable View Transitions API natively in HTMX
  if (document.startViewTransition) {
    htmx.config.globalViewTransitions = true;
  }

  // HTMX After Settle: Hook for Alpine & GSAP refresh
  document.body.addEventListener('htmx:afterSettle', (event) => {
    // Refresh ScrollTrigger to recalculate new DOM coordinates
    ScrollTrigger.refresh();

    // Trigger subtle entrance animations for newly swapped HTMX targets
    const target = event.detail.target;
    if (target && target.classList.contains('animate-on-swap')) {
      gsap.from(target, {
        opacity: 0,
        y: 10,
        duration: 0.3,
        ease: 'power2.out',
      });
    }
  });

  // HTMX Error Feedback
  document.body.addEventListener('htmx:responseError', (event) => {
    console.error('HTMX Request Failed:', event.detail);
  });
}
