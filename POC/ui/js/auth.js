/**
 * Auth controller for separate Sign In (auth.html) and Sign Up (register.html) pages.
 */

import { ApiClient } from "./api.js?v=2";

const api = new ApiClient();

function showStatus(message, type = "error") {
  const el = document.getElementById("auth-message");
  if (!el) return;
  el.textContent = message;
  el.className = `status-message ${type}`;
}

function clearStatus() {
  const el = document.getElementById("auth-message");
  if (!el) return;
  el.textContent = "";
  el.className = "status-message hidden";
}

export async function initAuthPage() {
  if (api.getToken()) {
    try {
      await api.getMe();
      window.location.href = "index.html";
      return;
    } catch {
      api.clearToken();
    }
  }

  const loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", handleLogin);
  }

  const registerForm = document.getElementById("register-form");
  if (registerForm) {
    registerForm.addEventListener("submit", handleRegister);
  }
}

export async function handleLogin(event) {
  event.preventDefault();
  clearStatus();

  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-password").value;
  const submitBtn = event.target.querySelector("button[type='submit']");

  submitBtn.disabled = true;
  try {
    await api.login(email, password);
    window.location.href = "index.html";
  } catch (err) {
    showStatus(err.message || "Sign in failed.", "error");
  } finally {
    submitBtn.disabled = false;
  }
}

export async function handleRegister(event) {
  event.preventDefault();
  clearStatus();

  const fullName = document.getElementById("reg-name").value.trim();
  const email = document.getElementById("reg-email").value.trim();
  const password = document.getElementById("reg-password").value;
  const submitBtn = event.target.querySelector("button[type='submit']");

  submitBtn.disabled = true;
  try {
    await api.register(fullName, email, password);
    showStatus("Account created! Redirecting to Sign In...", "success");
    setTimeout(() => {
      window.location.href = "auth.html";
    }, 800);
  } catch (err) {
    showStatus(err.message || "Registration failed.", "error");
  } finally {
    submitBtn.disabled = false;
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initAuthPage);
} else {
  initAuthPage();
}
