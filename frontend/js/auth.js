import { api } from "./api.js";
import { iconSvg } from "./icons.js";
import { mountWellness3D } from "./scene3d.js";

document.addEventListener("DOMContentLoaded", async () => {
  mountWellness3D("auth-3d-canvas", "ambient");
  const brandIcon = document.getElementById("auth-brand-icon");
  if (brandIcon) brandIcon.innerHTML = iconSvg("lotus", 20);

  if (api.getToken()) {
    try {
      await api.get("/api/auth/me");
      window.location.href = "app.html";
      return;
    } catch {
      api.clearSession();
    }
  }

  const tabLogin = document.getElementById("tab-login");
  const tabRegister = document.getElementById("tab-register");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");
  const alertBox = document.getElementById("auth-alert");

  const showAlert = (msg) => {
    alertBox.textContent = msg;
    alertBox.classList.remove("hidden");
  };

  const clearAlert = () => {
    alertBox.textContent = "";
    alertBox.classList.add("hidden");
  };

  const setMode = (mode) => {
    clearAlert();
    const isReg = mode === "register";
    tabLogin.classList.toggle("active", !isReg);
    tabRegister.classList.toggle("active", isReg);
    tabLogin.setAttribute("aria-selected", String(!isReg));
    tabRegister.setAttribute("aria-selected", String(isReg));
    loginForm.classList.toggle("hidden", isReg);
    registerForm.classList.toggle("hidden", !isReg);
  };

  const params = new URLSearchParams(window.location.search);
  if (params.get("mode") === "register") {
    setMode("register");
  }

  tabLogin.addEventListener("click", () => setMode("login"));
  tabRegister.addEventListener("click", () => setMode("register"));

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearAlert();
    const email = document.getElementById("login-email").value.trim();
    const password = document.getElementById("login-password").value;
    if (!email || !password) {
      showAlert("Please enter both your email and password.");
      return;
    }
    const btn = document.getElementById("login-submit");
    btn.disabled = true;
    btn.textContent = "Signing in...";
    try {
      const data = await api.post("/api/auth/login", { email, password });
      api.setSession(data);
      window.location.href = "app.html";
    } catch (err) {
      showAlert(err.message || "Unable to sign in.");
    } finally {
      btn.disabled = false;
      btn.textContent = "Sign In";
    }
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearAlert();
    const name = document.getElementById("reg-name").value.trim();
    const email = document.getElementById("reg-email").value.trim();
    const password = document.getElementById("reg-password").value;

    if (name.length < 2) {
      showAlert("Name must be at least 2 characters.");
      return;
    }
    if (!email) {
      showAlert("Please provide a valid email address.");
      return;
    }
    if (password.length < 8) {
      showAlert("Password must be at least 8 characters long.");
      return;
    }

    const btn = document.getElementById("register-submit");
    btn.disabled = true;
    btn.textContent = "Creating account...";
    try {
      const data = await api.post("/api/auth/register", { name, email, password });
      api.setSession(data);
      window.location.href = "app.html";
    } catch (err) {
      showAlert(err.message || "Unable to create account.");
    } finally {
      btn.disabled = false;
      btn.textContent = "Create Account";
    }
  });
});
