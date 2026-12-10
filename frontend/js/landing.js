import { api } from "./api.js";
import { iconSvg } from "./icons.js";
import { initScrollReveals } from "./motion.js";
import { mountWellness3D } from "./scene3d.js";

document.addEventListener("DOMContentLoaded", () => {
  initScrollReveals();
  mountWellness3D("hero-3d-canvas", "hero");
  const brandIcon = document.getElementById("brand-icon");
  const footerIcon = document.getElementById("footer-brand-icon");
  const menuBtn = document.getElementById("mobile-menu-toggle");
  const navLinks = document.getElementById("landing-nav");

  if (brandIcon) brandIcon.innerHTML = iconSvg("lotus", 20);
  if (footerIcon) footerIcon.innerHTML = iconSvg("lotus", 20);
  if (menuBtn) menuBtn.innerHTML = iconSvg("menu", 20);

  document.querySelectorAll("[data-icon]").forEach((el) => {
    el.innerHTML = iconSvg(el.getAttribute("data-icon"), 20);
  });

  if (menuBtn && navLinks) {
    menuBtn.addEventListener("click", () => {
      const expanded = navLinks.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", String(expanded));
    });
  }

  // If already logged in, offer quick shortcut to Dashboard
  if (api.getToken()) {
    const loginBtn = document.getElementById("nav-login-btn");
    const regBtn = document.getElementById("nav-register-btn");
    if (loginBtn) {
      loginBtn.textContent = "Dashboard";
      loginBtn.href = "app.html";
    }
    if (regBtn) {
      regBtn.classList.add("hidden");
    }
  }
});
