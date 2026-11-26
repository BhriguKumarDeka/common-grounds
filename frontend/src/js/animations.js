import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);

export function initAnimations() {
  // Hero section reveal
  const heroTitle = document.querySelector('.hero-title');
  const heroSubtitle = document.querySelector('.hero-subtitle');
  const heroActions = document.querySelector('.hero-actions');

  if (heroTitle) {
    const tl = gsap.timeline({ defaults: { ease: 'power3.out' } });
    tl.from(heroTitle, { y: 12, filter: 'blur(6px)', opacity: 0, duration: 0.55, clearProps: 'filter' })
      .from(heroSubtitle, { y: 10, filter: 'blur(4px)', opacity: 0, duration: 0.45, clearProps: 'filter' }, '-=0.35')
      .from(heroActions, { y: 8, opacity: 0, duration: 0.4 }, '-=0.25');
  }

  // Staggered cards reveal on scroll with optical blur-resolve
  const cardGrids = document.querySelectorAll('.animate-stagger-grid');
  cardGrids.forEach((grid) => {
    const cards = grid.children;
    if (cards.length > 0) {
      gsap.from(cards, {
        scrollTrigger: {
          trigger: grid,
          start: 'top 88%',
        },
        y: 10,
        filter: 'blur(4px)',
        opacity: 0,
        duration: 0.4,
        stagger: 0.06,
        ease: 'power3.out',
        clearProps: 'filter,transform',
      });
    }
  });

  // Numbers counter animation (e.g. for Impact stories)
  const counters = document.querySelectorAll('.counter-value');
  counters.forEach((counter) => {
    const target = parseInt(counter.dataset.target || '0', 10);
    ScrollTrigger.create({
      trigger: counter,
      start: 'top 90%',
      once: true,
      onEnter: () => {
        gsap.to(counter, {
          innerText: target,
          duration: 1.5,
          snap: { innerText: 1 },
          ease: 'power1.inOut',
        });
      },
    });
  });
}
