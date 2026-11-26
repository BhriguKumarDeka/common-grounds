import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);

/**
 * Initialize View Transitions & HTMX Lifecycles
 * @param {import('htmx.org')} htmx
 * @param {import('alpinejs').default} Alpine
 */
export function setupTransitions(htmx, Alpine) {
  // Disable View Transitions API on HTMX to prevent theme/layout flashing
  htmx.config.globalViewTransitions = false;

  // HTMX After Settle: Hook for Alpine & GSAP refresh
  document.body.addEventListener('htmx:afterSettle', (event) => {
    // Refresh ScrollTrigger to recalculate new DOM coordinates
    ScrollTrigger.refresh();

    // Trigger optical blur-resolve entrance for newly swapped HTMX targets
    const target = event.detail.target;
    if (target && (target.classList.contains('animate-on-swap') || target.id === 'feed-stream')) {
      gsap.fromTo(
        target,
        { opacity: 0, filter: 'blur(5px)', y: 5 },
        {
          opacity: 1,
          filter: 'blur(0px)',
          y: 0,
          duration: 0.28,
          ease: 'power3.out',
          clearProps: 'filter,transform',
        }
      );
    }
  });

  // HTMX Error Feedback
  document.body.addEventListener('htmx:responseError', (event) => {
    console.error('HTMX Request Failed:', event.detail);
  });
}
