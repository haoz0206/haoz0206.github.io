/* enhance.js — Lightweight progressive enhancements for me.haoz.uk:
 * 1. Light / dark theme toggle (synced with localStorage and meta theme-color)
 * 2. One-click copy for Email and BibTeX blocks
 * 3. Collapsible BibTeX drawers
 * 4. Subtle scrollspy for header navigation
 */

const root = document.documentElement;
const themeBtn = document.getElementById("theme-toggle");
const themeMeta = document.getElementById("theme-color");

function applyTheme(theme) {
  root.dataset.theme = theme;
  const dark = theme === "dark";
  if (themeBtn) {
    themeBtn.textContent = dark ? "Light mode" : "Dark mode";
    themeBtn.setAttribute("aria-label", `Switch to ${dark ? "light" : "dark"} theme`);
  }
  if (themeMeta) {
    themeMeta.content = dark ? "#0f1113" : "#ffffff";
  }
}

if (themeBtn) {
  applyTheme(root.dataset.theme === "dark" ? "dark" : "light");
  themeBtn.addEventListener("click", () => {
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("theme", next); } catch (_) {}
    applyTheme(next);
  });
}

async function copyText(text) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  document.execCommand("copy");
  document.body.removeChild(ta);
}

function flashCopied(btn, idleLabel, copiedLabel = "Copied") {
  btn.textContent = copiedLabel;
  btn.classList.add("copied");
  clearTimeout(btn._copyTimer);
  btn._copyTimer = setTimeout(() => {
    btn.textContent = idleLabel;
    btn.classList.remove("copied");
  }, 1400);
}

document.addEventListener("click", async (event) => {
  const bibBtn = event.target.closest(".bib-toggle");
  if (bibBtn) {
    const panelId = bibBtn.getAttribute("aria-controls");
    const panel = panelId ? document.getElementById(panelId) : null;
    if (!panel) return;
    const opening = panel.hidden;
    panel.hidden = !opening;
    bibBtn.setAttribute("aria-expanded", String(opening));
    return;
  }

  const copyBib = event.target.closest(".bibtex-copy");
  if (copyBib) {
    const targetId = copyBib.dataset.copyTarget;
    const codeEl = targetId ? document.getElementById(targetId) : null;
    if (!codeEl) return;
    try {
      await copyText(codeEl.textContent || "");
      flashCopied(copyBib, "Copy", "Copied");
    } catch (_) {}
    return;
  }

  const copyEmail = event.target.closest(".copy-email");
  if (copyEmail && copyEmail.dataset.copyText) {
    try {
      await copyText(copyEmail.dataset.copyText);
      flashCopied(copyEmail, "copy", "copied");
    } catch (_) {}
  }
});

/* Scrollspy for section navigation */
const navLinks = [...document.querySelectorAll(".site-header nav a[data-nav]")];
const sections = navLinks
  .map((a) => ({ id: a.dataset.nav, el: document.getElementById(a.dataset.nav), link: a }))
  .filter((s) => s.el);

if (sections.length && "IntersectionObserver" in window) {
  const visible = new Set();
  const updateActive = () => {
    let active = null;
    if (window.scrollY < 140) {
      active = null;
    } else if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 24) {
      active = sections[sections.length - 1];
    } else {
      active = sections.find((s) => visible.has(s.id)) || null;
    }
    navLinks.forEach((a) => a.classList.toggle("active", Boolean(active && a === active.link)));
  };
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) visible.add(entry.target.id);
        else visible.delete(entry.target.id);
      }
      updateActive();
    },
    { rootMargin: "-15% 0px -65% 0px", threshold: 0 }
  );
  sections.forEach((s) => observer.observe(s.el));
  window.addEventListener("scroll", updateActive, { passive: true });
}
