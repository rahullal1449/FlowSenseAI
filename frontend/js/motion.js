/**
 * Scroll-reveal animations, staggered card entrances, and smooth number count-ups.
 */

export function initScrollReveals(root = document) {
  const targets = Array.from(root.querySelectorAll(".reveal"));
  if (!targets.length) return;

  if (
    window.matchMedia("(prefers-reduced-motion: reduce)").matches ||
    typeof IntersectionObserver === "undefined"
  ) {
    targets.forEach((el) => el.classList.add("is-visible"));
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.02, rootMargin: "0px 0px 40px 0px" }
  );

  targets.forEach((el, idx) => {
    if (!el.style.getPropertyValue("--reveal-delay")) {
      el.style.setProperty("--reveal-delay", `${Math.min(idx % 6, 5) * 65}ms`);
    }
    observer.observe(el);
  });
}

export function animateCountUpElements(root = document) {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  root.querySelectorAll("[data-count-target]").forEach((el) => {
    const raw = el.getAttribute("data-count-target");
    const target = Number(raw);
    if (!Number.isFinite(target) || target <= 0) return;

    const suffix = el.getAttribute("data-count-suffix") || "";
    const prefix = el.getAttribute("data-count-prefix") || "";
    const duration = 520;
    const start = performance.now();

    const step = (now) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      const value = Math.round(target * eased);
      el.textContent = `${prefix}${value}${suffix}`;
      if (progress < 1) {
        requestAnimationFrame(step);
      } else {
        el.textContent = `${prefix}${raw}${suffix}`;
      }
    };
    requestAnimationFrame(step);
  });
}
