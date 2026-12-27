/* Light/dark theme (saved choice, else the system setting) and "Copy" buttons on code blocks.
   Loaded in <head> without defer so the theme is set before the first paint. No inline scripts (CSP). */
(function () {
  var root = document.documentElement;
  var copy = root.lang === "el" ? ["Αντιγραφή", "Αντιγράφηκε"] : ["Copy", "Copied"];
  var saved = null;
  try { saved = localStorage.getItem("csai-theme"); } catch (e) {}
  var dark = saved ? saved === "dark" : (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  root.setAttribute("data-theme", dark ? "dark" : "light");

  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.querySelector(".theme-toggle");
    if (btn) {
      btn.addEventListener("click", function () {
        var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
        root.setAttribute("data-theme", next);
        try { localStorage.setItem("csai-theme", next); } catch (e) {}
      });
    }
    document.querySelectorAll("pre > code").forEach(function (code) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "copy-code";
      b.textContent = copy[0];
      b.addEventListener("click", function () {
        navigator.clipboard.writeText(code.innerText).then(function () {
          b.textContent = copy[1];
          setTimeout(function () { b.textContent = copy[0]; }, 1500);
        });
      });
      code.parentNode.appendChild(b);
    });
  });
})();
