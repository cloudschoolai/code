/* /github/: filter the file list by words, type and repository. The list itself is in the page, so it works without this. */
(function () {
  var box = document.querySelector(".file-search");
  if (!box) return;
  var q = document.getElementById("file-q"), kind = document.getElementById("file-kind"), repo = document.getElementById("file-repo");
  var count = document.getElementById("file-count"), none = document.getElementById("file-none");
  var fold = function (s) { return s.toLowerCase().replace(/[-_/.]+/g, " "); };
  var groups = [].map.call(document.querySelectorAll(".repo-files"), function (g) {
    var head = g.querySelector("h3").textContent;
    return { el: g, name: g.dataset.repo, items: [].map.call(g.querySelectorAll("li"), function (li) {
      return { el: li, kind: li.dataset.kind, text: fold(li.textContent + " " + head) + " " + li.textContent.toLowerCase() };
    }) };
  });
  var el = document.documentElement.lang === "el", of = el ? " από " : " of ", files = el ? " αρχεία" : " files";
  var total = groups.reduce(function (n, g) { return n + g.items.length; }, 0);

  function apply() {
    var words = q.value.toLowerCase().split(/\s+/).filter(Boolean), shown = 0;
    groups.forEach(function (g) {
      var here = 0;
      g.items.forEach(function (it) {
        var ok = (!repo.value || repo.value === g.name) && (!kind.value || kind.value === it.kind) &&
          words.every(function (w) { return it.text.indexOf(w) !== -1; });
        it.el.hidden = !ok;
        if (ok) here++;
      });
      g.el.hidden = !here;
      shown += here;
    });
    count.textContent = (shown === total ? total : shown + of + total) + files;
    none.hidden = shown > 0;
    var p = new URLSearchParams();
    if (q.value.trim()) p.set("q", q.value.trim());
    if (kind.value) p.set("type", kind.value);
    if (repo.value) p.set("repo", repo.value);
    history.replaceState(null, "", location.pathname + (p.toString() ? "?" + p : "") + location.hash);
  }
  function reset() { q.value = ""; kind.value = ""; repo.value = ""; apply(); }

  var start = new URLSearchParams(location.search);
  q.value = start.get("q") || "";
  kind.value = start.get("type") || "";
  repo.value = start.get("repo") || "";
  if (kind.selectedIndex < 0) kind.value = "";
  if (repo.selectedIndex < 0) repo.value = "";
  box.hidden = false;
  q.addEventListener("input", apply);
  kind.addEventListener("change", apply);
  repo.addEventListener("change", apply);
  document.getElementById("file-reset").addEventListener("click", function () { reset(); q.focus(); });
  /* "See 41 files" must work even when a filter hides that repository. */
  document.querySelectorAll(".repo-links a[href^='#']").forEach(function (a) { a.addEventListener("click", reset); });
  apply();
})();
