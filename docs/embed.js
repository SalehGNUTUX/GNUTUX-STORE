/* GNUTUX Store inside another web page:
     <script src="https://salehgnutux.github.io/GNUTUX-STORE/embed.js" data-lang="ar" async></script>
   The store appears where the line is written, with the height it needs.
   data-lang: ar (default) or en.   SPDX-License-Identifier: GPL-3.0-or-later */
(function () {
  var s = document.currentScript, base = s.src.replace(/embed\.js.*$/, ""), en = s.dataset.lang === "en";
  var f = document.createElement("iframe");
  f.src = base + (en ? "en/" : "") + "?embed";
  f.title = en ? "GNUTUX Store" : "متجر GNUTUX";
  f.loading = "lazy";
  f.allow = "clipboard-write";
  f.style.cssText = "width:100%;height:900px;border:0;border-radius:18px;display:block";
  s.parentNode.insertBefore(f, s);
  addEventListener("message", function (ev) {
    if (ev.source === f.contentWindow && ev.data && ev.data.gnutuxStore)
      f.style.height = Math.max(600, Math.min(+ev.data.gnutuxStore || 0, 20000)) + "px";
  });
})();
