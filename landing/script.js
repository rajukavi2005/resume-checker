/* ============================================================
   Resume + Job Match Analyzer - Landing Page Script
   ============================================================ */

// ---- CONFIG ----
// Deployed Streamlit app.
const APP_URL = "https://rajukavi2005-resume-checker-app-9n8o20.streamlit.app/";

// ---- DEMO DATA ----
const CANDIDATE_SKILLS = [
  "Python", "HTML", "CSS", "JavaScript", "Git", "MS Excel"
];

const JOBS = {
  python: {
    label: "Python intern",
    skills: ["Python", "SQL", "Git", "REST APIs"],
    description: "Python, SQL, Git, REST APIs"
  },
  frontend: {
    label: "Front-end intern",
    skills: ["HTML", "CSS", "JavaScript", "React", "Git"],
    description: "HTML, CSS, JavaScript, React, Git"
  }
};

// ---- STATE ----
let currentJob = "python";
let animationTimers = [];
let scoreAnimationFrame = null;

// ---- DOM ELEMENTS ----
const elements = {
  skillsList: document.getElementById("skills-list"),
  missingNote: document.getElementById("missing-note"),
  missingText: document.getElementById("missing-text"),
  demoScore: document.getElementById("demo-score"),
  scoreValue: document.querySelector(".score-value"),
  matchedCount: document.getElementById("matched-count"),
  totalCount: document.getElementById("total-count"),
  demoMeta: document.getElementById("demo-meta"),
  jobButtons: document.querySelectorAll(".job-btn"),
  headerCta: document.getElementById("header-cta"),
  heroCta: document.getElementById("hero-cta"),
  mobileCta: document.getElementById("mobile-cta"),
  finalCta: document.getElementById("final-cta"),
  navToggle: document.querySelector(".nav-toggle"),
  mobileNav: document.getElementById("mobile-nav"),
  year: document.getElementById("year")
};

// ---- UTILITIES ----
function clearTimers() {
  animationTimers.forEach(t => clearTimeout(t));
  animationTimers = [];
  if (scoreAnimationFrame) {
    cancelAnimationFrame(scoreAnimationFrame);
    scoreAnimationFrame = null;
  }
}

function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function announceToScreenReader(message) {
  const liveRegion = document.getElementById("demo-score");
  if (liveRegion) {
    liveRegion.textContent = message;
  }
}

// ---- DEMO LOGIC ----
function computeMatch(jobKey) {
  const job = JOBS[jobKey];
  const matched = job.skills.filter(s => CANDIDATE_SKILLS.includes(s));
  const missing = job.skills.filter(s => !CANDIDATE_SKILLS.includes(s));
  const score = Math.round((matched.length / job.skills.length) * 100);
  return { matched, missing, score, total: job.skills.length };
}

function renderSkills(matchedSkills) {
  const list = elements.skillsList;
  if (!list) return;

  // Clear existing
  list.innerHTML = "";

  // Render each skill
  CANDIDATE_SKILLS.forEach((skill, index) => {
    const li = document.createElement("li");
    li.className = "skill";
    li.dataset.skill = skill;
    li.textContent = skill;
    if (matchedSkills.includes(skill)) {
      li.classList.add("matched");
    }
    list.appendChild(li);
  });

  // Stagger highlighter animation
  if (!prefersReducedMotion()) {
    const matchedItems = list.querySelectorAll(".skill.matched");
    matchedItems.forEach((item, i) => {
      // Reset animation
      item.classList.remove("animating");
      item.offsetHeight; // force reflow
      const timer = setTimeout(() => {
        item.classList.add("animating");
      }, i * 120);
      animationTimers.push(timer);
    });
  }
}

function renderMissing(missingSkills) {
  if (!elements.missingText) return;
  if (missingSkills.length === 0) {
    elements.missingText.textContent = "All skills matched!";
    elements.missingNote.style.borderColor = "rgba(35,64,200,0.2)";
    elements.missingNote.style.background = "rgba(35,64,200,0.08)";
    elements.missingNote.style.color = "var(--pen-blue)";
    const svg = elements.missingNote.querySelector(".red-underline");
    if (svg) svg.style.color = "var(--pen-blue)";
  } else {
    elements.missingText.textContent = "Missing: " + missingSkills.join(", ");
    elements.missingNote.style.borderColor = "rgba(184,31,50,0.2)";
    elements.missingNote.style.background = "rgba(184,31,50,0.08)";
    elements.missingNote.style.color = "var(--red-pen)";
    const svg = elements.missingNote.querySelector(".red-underline");
    if (svg) svg.style.color = "var(--red-pen)";
  }
}

function animateScore(from, to) {
  if (prefersReducedMotion()) {
    elements.scoreValue.textContent = to;
    return;
  }

  const duration = 400;
  const start = performance.now();

  function tick(now) {
    const progress = Math.min((now - start) / duration, 1);
    const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
    const current = Math.round(from + (to - from) * eased);
    elements.scoreValue.textContent = current;
    if (progress < 1) {
      scoreAnimationFrame = requestAnimationFrame(tick);
    } else {
      scoreAnimationFrame = null;
      // Announce final value to screen readers
      announceToScreenReader(`Sample score ${to}`);
    }
  }

  scoreAnimationFrame = requestAnimationFrame(tick);
}

function updateDemo(jobKey) {
  clearTimers();
  currentJob = jobKey;
  const result = computeMatch(jobKey);

  // Update job buttons aria-pressed
  elements.jobButtons.forEach(btn => {
    const pressed = btn.dataset.job === jobKey;
    btn.setAttribute("aria-pressed", pressed);
  });

  // Render skills with staggered animation
  renderSkills(result.matched);

  // Render missing
  renderMissing(result.missing);

  // Animate score
  const from = parseInt(elements.scoreValue.textContent, 10) || 0;
  animateScore(from, result.score);

  // Update matched X of Y
  if (elements.matchedCount) elements.matchedCount.textContent = result.matched.length;
  if (elements.totalCount) elements.totalCount.textContent = result.total;
}

function initDemo() {
  // Initial render (no animation on first load for matched skills - they animate via CSS)
  const result = computeMatch(currentJob);
  renderSkills(result.matched);
  renderMissing(result.missing);
  if (elements.matchedCount) elements.matchedCount.textContent = result.matched.length;
  if (elements.totalCount) elements.totalCount.textContent = result.total;

  // Job toggle handlers
  elements.jobButtons.forEach(btn => {
    btn.addEventListener("click", () => {
      updateDemo(btn.dataset.job);
    });

    btn.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        updateDemo(btn.dataset.job);
      }
    });
  });
}

// ---- CTA BUTTONS ----
function updateCtaButtons() {
  const buttons = [elements.headerCta, elements.heroCta, elements.mobileCta, elements.finalCta].filter(Boolean);
  const hasUrl = APP_URL && APP_URL.trim() !== "";

  buttons.forEach(btn => {
    if (hasUrl) {
      btn.disabled = false;
      btn.textContent = "Check my resume";
      btn.removeEventListener("click", handleCtaClick);
      btn.addEventListener("click", handleCtaClick);
    } else {
      btn.disabled = true;
      btn.textContent = "App URL not configured";
      btn.removeEventListener("click", handleCtaClick);
    }
  });
}

function handleCtaClick(e) {
  if (APP_URL && APP_URL.trim() !== "") {
    window.open(APP_URL, "_blank", "noopener,noreferrer");
  }
}

// ---- MOBILE NAV ----
function initMobileNav() {
  if (!elements.navToggle || !elements.mobileNav) return;

  elements.navToggle.addEventListener("click", () => {
    const expanded = elements.navToggle.getAttribute("aria-expanded") === "true";
    elements.navToggle.setAttribute("aria-expanded", !expanded);
    elements.mobileNav.hidden = expanded;
  });

  // Close on link click
  elements.mobileNav.querySelectorAll("a").forEach(link => {
    link.addEventListener("click", () => {
      elements.navToggle.setAttribute("aria-expanded", "false");
      elements.mobileNav.hidden = true;
    });
  });

  // Close on Escape
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !elements.mobileNav.hidden) {
      elements.navToggle.setAttribute("aria-expanded", "false");
      elements.mobileNav.hidden = true;
      elements.navToggle.focus();
    }
  });
}

// ---- YEAR ----
function setYear() {
  if (elements.year) {
    elements.year.textContent = new Date().getFullYear();
  }
}

// ---- INIT ----
function init() {
  setYear();
  initDemo();
  initMobileNav();
  updateCtaButtons();

  // Handle prefers-reduced-motion change
  const mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  mediaQuery.addEventListener?.("change", () => {
    // Re-render current state instantly
    updateDemo(currentJob);
  });
}

// Run when DOM ready
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}
