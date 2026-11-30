import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { animate, inView } from 'motion';

gsap.registerPlugin(ScrollTrigger);

export function initAnimations() {
  initMarketingMotion();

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

function initMarketingMotion() {
  const marketingPage = document.querySelector('.marketing-page');
  if (!marketingPage) return;

  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const carousel = marketingPage.querySelector('[data-hero-carousel]');
  const slides = carousel ? Array.from(carousel.querySelectorAll('[data-carousel-slide]')) : [];
  const activeIndex = Math.max(0, slides.findIndex((slide) => slide.classList.contains('is-active')));
  let current = activeIndex;
  slides.forEach((slide, index) => {
    const active = index === activeIndex;
    slide.classList.toggle('is-active', active);
    slide.setAttribute('aria-hidden', active ? 'false' : 'true');
  });

  const showSlide = (offset) => {
    if (slides.length < 2) return;
    const previous = slides[current];
    current = (current + offset + slides.length) % slides.length;
    const next = slides[current];
    previous.setAttribute('aria-hidden', 'true');
    next.setAttribute('aria-hidden', 'false');
    previous.classList.remove('is-active');
    next.classList.add('is-active');

    if (!reduceMotion) {
      animate(previous, { opacity: [1, 0], scale: [1, 1.025] }, { duration: 0.28, ease: 'easeIn' });
      animate(next, { opacity: [0, 1], scale: [1.045, 1] }, { duration: 0.58, ease: 'easeOut' });
    }
  };

  carousel?.querySelector('[data-carousel-previous]')?.addEventListener('click', () => showSlide(-1));
  carousel?.querySelector('[data-carousel-next]')?.addEventListener('click', () => showSlide(1));

  if (slides.length > 1 && !reduceMotion) {
    window.setInterval(() => showSlide(1), 5200);
  }

  if (reduceMotion) return;

  const heroElements = [
    marketingPage.querySelector('[data-marketing-reveal="title"]'),
    marketingPage.querySelector('.marketing-intro'),
    marketingPage.querySelector('.marketing-hero-actions'),
    marketingPage.querySelector('.marketing-proof'),
    marketingPage.querySelector('.marketing-illustration-stage'),
  ].filter(Boolean);
  heroElements.forEach((element, index) => {
    const fromY = index === 0 ? 24 : 14;
    animate(element, { opacity: [0, 1], y: [fromY, 0] }, { duration: 0.64, ease: 'easeOut' });
  });

  const heroAnimated = new Set(heroElements);
  marketingPage.querySelectorAll('[data-marketing-reveal]').forEach((element) => {
    if (heroAnimated.has(element)) return;
    inView(element, (target) => {
      const animation = animate(target, { opacity: [0, 1], y: [20, 0] }, { duration: 0.62, ease: 'easeOut' });
      return () => animation.stop();
    }, { margin: '0px 0px -8% 0px' });
  });

  marketingPage.querySelectorAll('.marketing-art-orbit').forEach((orbit, index) => {
    animate(orbit, { y: index % 2 ? [0, 8, 0] : [0, -8, 0] }, {
      duration: index % 2 ? 5.2 : 6.4,
      repeat: Infinity,
      ease: 'easeInOut',
    });
  });
}
