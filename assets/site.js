(function () {
  try {
    var t = localStorage.getItem("theme") || "light";
    document.documentElement.setAttribute("data-theme", t);
  } catch (e) {
    document.documentElement.setAttribute("data-theme", "light");
  }
})();

function setThemeColor(theme) {
  var meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", theme === "dark" ? "#0a0c10" : "#f5f9ff");
}

document.addEventListener("DOMContentLoaded", function () {
  try {
    setThemeColor(document.documentElement.getAttribute("data-theme") || "light");
  } catch (e) {}

  var btn = document.getElementById("themeBtn");
  if (btn) {
    btn.addEventListener("click", function () {
      var next = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", next);
      try { localStorage.setItem("theme", next); } catch (e) {}
      setThemeColor(next);
    });
  }

  document.addEventListener("click", function (e) {
    var b = e.target.closest(".copy");
    if (b) copyText(b);
  });
});

function copyText(btn) {
  var text = btn.getAttribute("data-c") || "";
  var done = function () {
    var old = btn.textContent;
    btn.textContent = "Copied";
    btn.classList.add("done");
    setTimeout(function () {
      btn.textContent = old;
      btn.classList.remove("done");
    }, 1200);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(function () { fallbackCopy(text, done); });
  } else fallbackCopy(text, done);
}

function fallbackCopy(text, done) {
  var ta = document.createElement("textarea");
  ta.value = text;
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand("copy"); done(); } catch (e) {}
  ta.remove();
}


function prefersReducedMotion() {
  return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function observeReveal(root) {
  var nodes = (root || document).querySelectorAll(".reveal:not(.is-in)");
  if (!nodes.length) return;
  if (prefersReducedMotion() || !("IntersectionObserver" in window)) {
    nodes.forEach(function (n) { n.classList.add("is-in"); });
    return;
  }
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (e.isIntersecting) {
        e.target.classList.add("is-in");
        io.unobserve(e.target);
      }
    });
  }, { threshold: 0.08, rootMargin: "0px 0px -24px 0px" });
  nodes.forEach(function (n) { io.observe(n); });
}



function attachCardTilt(root, opts) {
  if (!root || prefersReducedMotion()) return;
  if (!window.matchMedia || !window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
  if (root.dataset.tiltBound === "1") return;
  root.dataset.tiltBound = "1";
  opts = opts || {};
  var sel = opts.selector || ".card, .new-week-card";
  var maxY = opts.maxY != null ? opts.maxY : 6;
  var maxX = opts.maxX != null ? opts.maxX : 3;
  var scale = opts.scale != null ? opts.scale : 1.01;
  var self = !!opts.self;

  var current = null;
  var lastEvent = null;
  var ticking = false;

  function reset(el) {
    if (!el) return;
    el.style.transform = "";
    el.style.removeProperty("--shine-x");
    el.style.removeProperty("--shine-y");
  }

  function apply() {
    ticking = false;
    if (!current || !lastEvent) return;
    var r = current.getBoundingClientRect();
    if (!r.width || !r.height) return;
    var x = (lastEvent.clientX - r.left) / r.width - 0.5;
    var y = (lastEvent.clientY - r.top) / r.height - 0.5;
    if (x < -0.5) x = -0.5; else if (x > 0.5) x = 0.5;
    if (y < -0.5) y = -0.5; else if (y > 0.5) y = 0.5;
    var rotY = (x * maxY).toFixed(2);
    var rotX = (-y * maxX).toFixed(2);
    current.style.transform = "perspective(800px) rotateX(" + rotX + "deg) rotateY(" + rotY + "deg) scale(" + scale + ")";
    current.style.setProperty("--shine-x", ((x + 0.5) * 100).toFixed(1) + "%");
    current.style.setProperty("--shine-y", ((y + 0.5) * 100).toFixed(1) + "%");
  }

  function cardFrom(e) {
    if (self) {
      if (e.target === root || root.contains(e.target)) return root;
      return null;
    }
    var c = e.target.closest && e.target.closest(sel);
    if (!c || !root.contains(c) || c.classList.contains("sponsor-slot")) return null;
    return c;
  }

  root.addEventListener("pointermove", function (e) {
    if (e.pointerType && e.pointerType !== "mouse") return;
    var c = cardFrom(e);
    if (!c) return;
    if (current && current !== c) reset(current);
    current = c;
    lastEvent = e;
    if (!ticking) {
      ticking = true;
      requestAnimationFrame(apply);
    }
  }, { passive: true });

  root.addEventListener("pointerleave", function () {
    reset(current);
    current = null;
    lastEvent = null;
  });

  root.addEventListener("pointerout", function (e) {
    var c = e.target.closest && e.target.closest(".card, .new-week-card");
    if (!c) return;
    var next = e.relatedTarget;
    if (next && c.contains(next)) return;
    reset(c);
    if (current === c) {
      current = null;
      lastEvent = null;
    }
  });
}

document.addEventListener("DOMContentLoaded", function () {
  observeReveal(document);
  attachCardTilt(document.getElementById("grid"));
  attachCardTilt(document.getElementById("new-this-week"));
  attachCardTilt(document.querySelector(".hero.hero-glass"), { self: true, maxY: 3, maxX: 2, scale: 1 });
});

