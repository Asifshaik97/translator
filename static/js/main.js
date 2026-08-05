/**
 * main.js
 * Shared behavior across all pages: dark/light theme toggle, toast
 * notifications, button ripple effects, and the mobile nav toggle.
 * No frameworks — plain ES6, works alongside page-specific scripts.
 */

(function () {
  'use strict';

  /* ---------------------------------------------------------------------
   * Theme toggle (persists only in-memory for the tab session; the app
   * itself stores nothing about the user, so we default to dark on load)
   * ------------------------------------------------------------------- */
  const root = document.documentElement;
  const themeToggle = document.getElementById('themeToggle');
  const themeIcon = document.getElementById('themeIcon');

  const sunPath = '<circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"></path>';
  const moonPath = '<path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8Z"></path>';

  function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    if (themeIcon) themeIcon.innerHTML = theme === 'dark' ? sunPath : moonPath;
  }

  if (themeToggle) {
    applyTheme(root.getAttribute('data-theme') || 'dark');
    themeToggle.addEventListener('click', () => {
      const current = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyTheme(current);
    });
  }

  /* ---------------------------------------------------------------------
   * Mobile nav burger
   * ------------------------------------------------------------------- */
  const navBurger = document.getElementById('navBurger');
  const navLinks = document.getElementById('navLinks');
  if (navBurger && navLinks) {
    navBurger.addEventListener('click', () => navLinks.classList.toggle('open'));
  }

  /* ---------------------------------------------------------------------
   * Ripple effect for any .btn
   * ------------------------------------------------------------------- */
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('.btn');
    if (!btn) return;

    const rect = btn.getBoundingClientRect();
    const ripple = document.createElement('span');
    const size = Math.max(rect.width, rect.height);
    ripple.className = 'ripple';
    ripple.style.width = ripple.style.height = `${size}px`;
    ripple.style.left = `${e.clientX - rect.left - size / 2}px`;
    ripple.style.top = `${e.clientY - rect.top - size / 2}px`;
    btn.appendChild(ripple);
    setTimeout(() => ripple.remove(), 650);
  });

  /* ---------------------------------------------------------------------
   * Toast notifications — window.showToast(message, type, duration)
   * type: 'success' | 'error' | 'info'
   * ------------------------------------------------------------------- */
  const toastStack = document.getElementById('toastStack');

  const icons = {
    success: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 6 9 17l-5-5"/></svg>',
    error: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M15 9l-6 6M9 9l6 6"/></svg>',
    info: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>',
  };

  window.showToast = function (message, type = 'info', duration = 4200) {
    if (!toastStack) return;
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `${icons[type] || icons.info}<span>${message}</span>`;
    toastStack.appendChild(toast);

    setTimeout(() => {
      toast.classList.add('closing');
      setTimeout(() => toast.remove(), 260);
    }, duration);
  };

  /* ---------------------------------------------------------------------
   * FAQ accordions (used on the Help page)
   * ------------------------------------------------------------------- */
  document.querySelectorAll('.faq-q').forEach((q) => {
    q.addEventListener('click', () => {
      const item = q.closest('.faq-item');
      item.classList.toggle('open');
    });
  });

  /* ---------------------------------------------------------------------
   * Hero pixel-grid signature animation (Home page)
   * Builds a 10x10 grid where a handful of cells continuously "bit-flip"
   * in the R/G/B channel colors, and types out a short decoded message
   * beneath it — a literal, physical illustration of LSB steganography.
   * ------------------------------------------------------------------- */
  const pixelGrid = document.getElementById('pixelGrid');
  if (pixelGrid) {
    const total = 100;
    const flippingIndices = new Set();
    while (flippingIndices.size < 9) {
      flippingIndices.add(Math.floor(Math.random() * total));
    }
    const channels = ['r', 'g', 'b'];
    for (let i = 0; i < total; i++) {
      const cell = document.createElement('div');
      cell.className = 'pixel-cell';
      if (flippingIndices.has(i)) {
        const channel = channels[i % 3];
        cell.classList.add('bit-flip', channel);
        cell.style.animationDelay = `${(i % 7) * 0.3}s`;
      }
      pixelGrid.appendChild(cell);
    }
  }

  const decodeText = document.getElementById('decodeText');
  if (decodeText) {
    const phrase = 'YOUR SECRET IS SAFE HERE';
    let i = 0;
    let deleting = false;

    function tick() {
      if (!deleting) {
        i++;
        decodeText.textContent = phrase.slice(0, i);
        if (i === phrase.length) {
          deleting = true;
          setTimeout(tick, 1800);
          return;
        }
      } else {
        i--;
        decodeText.textContent = phrase.slice(0, i);
        if (i === 0) deleting = false;
      }
      setTimeout(tick, deleting ? 40 : 70);
    }
    tick();
  }
})();
