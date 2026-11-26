import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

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

  if (slides.length) {
    const activeIndex = Math.max(0, slides.findIndex((slide) => slide.classList.contains('is-active')));
    slides.forEach((slide, index) => {
      const active = index === activeIndex;
      gsap.set(slide, { autoAlpha: active ? 1 : 0, scale: active ? 1 : 1.045, x: 0, y: 0 });
      slide.classList.toggle('is-active', active);
      slide.setAttribute('aria-hidden', active ? 'false' : 'true');
    });

    if (!reduceMotion && slides.length > 1) {
      let current = activeIndex;
      let rotation;
      let paused = false;
      const queueNext = () => {
        if (!paused) rotation = gsap.delayedCall(gsap.utils.random(3.2, 5.4), showNext);
      };
      const showNext = () => {
        const previous = slides[current];
        current = (current + 1) % slides.length;
        const next = slides[current];
        const driftX = gsap.utils.random(-5, 5);
        const driftY = gsap.utils.random(-4, 4);

        next.classList.add('is-active');
        next.setAttribute('aria-hidden', 'false');
        previous.setAttribute('aria-hidden', 'true');

        gsap.timeline({ onComplete: queueNext })
          .to(previous, { autoAlpha: 0, scale: 1.025, duration: 0.9, ease: 'power2.inOut' }, 0)
          .fromTo(next, { autoAlpha: 0, scale: 1.06, x: driftX, y: driftY }, {
            autoAlpha: 1,
            scale: 1,
            x: 0,
            y: 0,
            duration: 1.15,
            ease: 'power2.inOut',
            onComplete: () => previous.classList.remove('is-active'),
          }, 0);
      };
      queueNext();

      carousel.addEventListener('mouseenter', () => {
        paused = true;
        rotation?.pause();
      });
      carousel.addEventListener('mouseleave', () => {
        paused = false;
        rotation?.kill();
        queueNext();
      });
      carousel.addEventListener('focusin', () => {
        paused = true;
        rotation?.pause();
      });
      carousel.addEventListener('focusout', () => {
        paused = false;
        rotation?.kill();
        queueNext();
      });
    }
  }

  if (reduceMotion) return;

  marketingPage.querySelectorAll('[data-marketing-reveal]:not([data-marketing-reveal="card"])').forEach((element) => {
    const kind = element.dataset.marketingReveal || 'copy';
    const title = kind === 'title';
    gsap.fromTo(element,
      { autoAlpha: 0, y: title ? 28 : 18, clipPath: title ? 'inset(0 0 100% 0)' : 'inset(0 0 0 0)' },
      {
        autoAlpha: 1,
        y: 0,
        clipPath: 'inset(0 0 0 0)',
        duration: title ? 0.85 : 0.7,
        ease: 'power3.out',
        clearProps: 'clipPath,transform,opacity,visibility',
        scrollTrigger: { trigger: element, start: 'top 88%', once: true },
      },
    );
  });

  const stepCards = marketingPage.querySelectorAll('.marketing-step[data-marketing-reveal]');
  if (stepCards.length) {
    gsap.fromTo(stepCards,
      { autoAlpha: 0, y: 26 },
      {
        autoAlpha: 1,
        y: 0,
        duration: 0.72,
        stagger: 0.13,
        ease: 'power3.out',
        clearProps: 'transform,opacity,visibility',
        scrollTrigger: { trigger: stepCards[0].parentElement, start: 'top 82%', once: true },
      },
    );
  }
}
