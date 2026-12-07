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
    var lift = self ? 0 : 6;
    current.style.transform = "translateY(-" + lift + "px) perspective(800px) rotateX(" + rotX + "deg) rotateY(" + rotY + "deg) scale(" + scale + ")";
    current.style.setProperty("--shine-x", ((x + 0.5) * 100).toFixed(1) + "%");
    current.style.setProperty("--shine-y", ((y + 0.5) * 100).toFixed(1) + "%");
  }

  function cardFrom(e) {
    if (self) {
      if (e.target === root || root.contains(e.target)) return root;
      return null;
    }
    var c = e.target.closest && e.target.closest(sel);
    if (!c || !root.contains(c) || c.classList.contains("sponsor-slot") || c.classList.contains("more-open")) return null;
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



var parkedMore = null;

function closeAllMore(except) {
  document.querySelectorAll("details.more[open]").forEach(function (d) {
    if (d === except) return;
    d.removeAttribute("open");
  });
}

function restoreMoreSheet() {
  if (!parkedMore) return;
  if (parkedMore.next) parkedMore.parent.insertBefore(parkedMore.body, parkedMore.next);
  else parkedMore.parent.appendChild(parkedMore.body);
  parkedMore.body.classList.remove("more-body-up");
  parkedMore = null;
}

function parkMoreSheet(d) {
  restoreMoreSheet();
  if (!window.matchMedia || !window.matchMedia("(max-width: 639px)").matches) return;
  var body = d.querySelector(".more-body");
  if (!body) return;
  var holder = document.getElementById("more-sheet-root");
  if (!holder) {
    holder = document.createElement("div");
    holder.id = "more-sheet-root";
    document.body.appendChild(holder);
  }
  parkedMore = { details: d, body: body, parent: body.parentNode, next: body.nextSibling };
  holder.appendChild(body);
}

function syncMoreState(d) {
  var summary = d.querySelector("summary");
  var card = d.closest(".card");
  var open = d.open;
  if (summary) summary.setAttribute("aria-expanded", open ? "true" : "false");
  if (card) {
    if (open) card.classList.add("more-open");
    else card.classList.remove("more-open");
    if (open) {
      card.style.transform = "";
      card.style.removeProperty("--shine-x");
      card.style.removeProperty("--shine-y");
    }
  }
  if (!open) restoreMoreSheet();
  var body = (parkedMore && parkedMore.details === d) ? parkedMore.body : d.querySelector(".more-body");
  if (body) body.classList.remove("more-body-up");
  if (open && body && window.matchMedia && window.matchMedia("(min-width: 640px)").matches) {
    requestAnimationFrame(function () {
      var r = body.getBoundingClientRect();
      var room = window.innerHeight - r.bottom;
      if (room < 12 && card) {
        var topRoom = card.getBoundingClientRect().top;
        if (topRoom > r.height + 16) body.classList.add("more-body-up");
      }
    });
  }
  if (open) parkMoreSheet(d);
  var anySheet = !!(window.matchMedia && window.matchMedia("(max-width: 639px)").matches && document.querySelector("details.more[open]"));
  document.body.classList.toggle("more-sheet-open", anySheet);
}

function bindMoreOverlays(root) {
  (root || document).querySelectorAll("details.more").forEach(function (d) {
    if (d.dataset.moreBound === "1") return;
    d.dataset.moreBound = "1";
    var summary = d.querySelector("summary");
    if (summary && !summary.hasAttribute("aria-expanded")) {
      summary.setAttribute("aria-expanded", d.open ? "true" : "false");
    }
    d.addEventListener("toggle", function () {
      if (d.open) closeAllMore(d);
      syncMoreState(d);
    });
  });
}

document.addEventListener("click", function (e) {
  if (e.target.closest && e.target.closest(".more-close")) {
    e.preventDefault();
    var d = (e.target.closest("details.more")) || (parkedMore && parkedMore.details);
    if (d) {
      var summary = d.querySelector("summary");
      d.removeAttribute("open");
      if (summary) summary.focus();
    }
    return;
  }
  if (e.target.closest && (e.target.closest("details.more") || e.target.closest("#more-sheet-root"))) return;
  closeAllMore(null);
});

document.addEventListener("keydown", function (e) {
  if (e.key !== "Escape") return;
  var open = document.querySelector("details.more[open]");
  if (!open) return;
  var summary = open.querySelector("summary");
  closeAllMore(null);
  if (summary) summary.focus();
});

document.addEventListener("DOMContentLoaded", function () {
  observeReveal(document);
  attachCardTilt(document.getElementById("grid"));
  attachCardTilt(document.getElementById("new-this-week"));
  attachCardTilt(document.querySelector(".hero.hero-glass"), { self: true, maxY: 3, maxX: 2, scale: 1 });
  bindMoreOverlays(document);
});

