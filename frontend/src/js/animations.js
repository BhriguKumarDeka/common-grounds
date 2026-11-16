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
    tl.from(heroTitle, { y: 30, opacity: 0, duration: 0.8 })
      .from(heroSubtitle, { y: 20, opacity: 0, duration: 0.6 }, '-=0.4')
      .from(heroActions, { y: 15, opacity: 0, duration: 0.5 }, '-=0.3');
  }

  // Staggered cards reveal on scroll
  const cardGrids = document.querySelectorAll('.animate-stagger-grid');
  cardGrids.forEach((grid) => {
    const cards = grid.children;
    if (cards.length > 0) {
      gsap.from(cards, {
        scrollTrigger: {
          trigger: grid,
          start: 'top 85%',
        },
        y: 25,
        opacity: 0,
        duration: 0.5,
        stagger: 0.1,
        ease: 'power2.out',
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
