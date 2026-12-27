/* GNUTUX Store (web pages): filters, the app window, and news straight from GitHub.
   SPDX-License-Identifier: GPL-3.0-or-later */
(function () {
  if (/[?&]embed\b/.test(location.search)) {  // inside another site (embed.js)
    document.documentElement.classList.add("embed");
    var tell = function () { parent.postMessage({ gnutuxStore: document.querySelector("main").offsetHeight }, "*"); };
    new ResizeObserver(tell).observe(document.querySelector("main"));
  }
  var D = JSON.parse(document.getElementById("data").textContent), T = D.t;
  var byId = {}; D.apps.forEach(function (a) { byId[a.id] = a; });
  var state = { plat: "all", cat: "all", q: "" };
  var q = document.getElementById("q"), empty = document.getElementById("empty");
  function apply() {
    var any = false, words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
    document.querySelectorAll(".cat").forEach(function (sec) {
      // "Latest releases" repeats cards of the categories: shown alone, or on
      // top of "All" while nothing is searched
      var latest = sec.dataset.cat === "latest";
      var vis = 0, catOk = state.cat === "all" ? !(latest && words.length) : sec.dataset.cat === state.cat;
      sec.querySelectorAll(".app").forEach(function (c) {
        var ok = catOk && (state.plat === "all" || (" " + c.dataset.plat + " ").indexOf(" " + state.plat + " ") >= 0)
          && words.every(function (w) { return c.dataset.q.indexOf(w) >= 0; });
        c.hidden = !ok; if (ok) vis++;
      });
      sec.hidden = vis === 0; if (vis) any = true;
    });
    empty.hidden = any;
  }
  function chips(id, key) {
    document.getElementById(id).addEventListener("click", function (ev) {
      var b = ev.target.closest(".chip"); if (!b) return;
      this.querySelectorAll(".chip").forEach(function (c) { c.classList.toggle("on", c === b); });
      state[key] = b.dataset[key]; apply();
    });
  }
  chips("plats", "plat"); chips("cats", "cat");
  // "New" on releases of the last 14 days (tools/build.py NEW_DAYS)
  function markNew() {
    var now = Date.now();
    document.querySelectorAll(".app").forEach(function (c) {
      var a = byId[c.dataset.id], b = c.querySelector(".txt b");
      if (!a || !b || b.querySelector(".newb")) return;
      var at = a.released ? Date.parse(a.released + "T00:00:00Z") : NaN;
      if (at && now - at <= 14 * 86400000) b.insertAdjacentHTML("beforeend", ' <span class="newb">' + esc(T.new) + "</span>");
    });
  }
  q.addEventListener("input", function () { state.q = q.value; apply(); });

  var dlg = document.getElementById("dlg"), body = document.getElementById("dlgbody");
  function esc(s) { var d = document.createElement("div"); d.textContent = s == null ? "" : String(s); return d.innerHTML; }
  markNew();
  function size(n) { return n > 1048576 ? (n / 1048576).toFixed(n > 104857600 ? 0 : 1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB"; }
  function icon(a, cls) {
    var card = document.querySelector('.app[data-id="' + CSS.escape(a.id) + '"] .ico');
    return '<span class="ico">' + (card ? card.innerHTML : "") + "</span>";
  }
  function plIcon(p) {
    var b = document.querySelector('.chip[data-plat="' + p + '"] svg');
    return b ? b.outerHTML : "";
  }
  // The visitor's system: which Linux package to suggest first, for which CPU.
  // Browsers only say "Linux"; the distribution shows in some user agents
  // (Firefox on Ubuntu, Fedora...). The visitor's own choice is remembered.
  var UA = navigator.userAgent, FAMKEY = "gnutux-store-system";
  function guessFam() {
    try { var f = localStorage.getItem(FAMKEY); if (f && T.fams[f]) return f; } catch (e) {}
    if (/GNUTUX|Kinoite|Silverblue|Bazzite|Aurora|Bluefin/i.test(UA)) return "atomic";
    if (/Ubuntu|Debian|Mint|Kali|Pop!_OS|elementary|Zorin|Deepin|Raspbian|Devuan|MX Linux/i.test(UA)) return "deb";
    if (/Fedora|Red Hat|RHEL|CentOS|openSUSE|SUSE|Mageia|Rocky|Alma|Nobara/i.test(UA)) return "rpm";
    return "other";
  }
  var fam = guessFam(), arch = /aarch64|arm64|armv8/i.test(UA) ? "arm64" : /armv7|armv6|arm/i.test(UA) ? "armv7" : "x86_64";
  if (navigator.userAgentData && navigator.userAgentData.getHighEntropyValues)
    navigator.userAgentData.getHighEntropyValues(["architecture", "bitness"]).then(function (v) {
      if (v.architecture === "arm") arch = v.bitness === "32" ? "armv7" : "arm64";
      else if (v.architecture === "x86") arch = "x86_64";
    }).catch(function () {});
  function archOf(x) {
    var n = (x.arch || x.name || "").toLowerCase();
    if (/aarch64|arm64/.test(n)) return "arm64";
    if (/armv7|armhf|armeabi|armv6|arm32/.test(n)) return "armv7";
    if (/x86_64|amd64|x64/.test(n)) return "x86_64";
    if (/i386|i686|x86/.test(n)) return "x86";
    return "";
  }
  var ORDER = { deb: ["deb", "appimage", "flatpak", "snap", "rpm"], rpm: ["rpm", "flatpak", "appimage", "snap", "deb"],
                atomic: ["flatpak", "appimage", "rpm", "snap", "deb"], other: ["appimage", "flatpak", "snap", "deb", "rpm"] };
  function rank(items) {
    var o = ORDER[fam];
    return items.map(function (x, i) {
      var a = archOf(x), k = o.indexOf(x.kind);
      return { x: x, s: (a && a !== arch ? 100 : 0) + (k < 0 ? 50 : k * 10), i: i };
    }).sort(function (p, q) { return p.s - q.s || p.i - q.i; }).map(function (p) { return p.x; });
  }
  function sysbar() {
    return '<div class="sysbar">' + esc(T.sys) + Object.keys(T.fams).map(function (f) {
      return '<button type="button" data-fam="' + f + '"' + (f === fam ? ' class="on"' : "") + ">" + esc(T.fams[f]) + "</button>";
    }).join("") + "</div>";
  }
  var current = null;

  function show(id, again) {
    var a = byId[id]; if (!a) return; current = id;
    if (!again) releases(a, function (changed) { if (changed && dlg.open && current === id) show(id, true); });
    var h = '<div class="dh">' + icon(a) + "<div><h2>" + esc(a.name[D.lang]) + '</h2><div class="meta">';
    var meta = [];
    if (a.version) meta.push(esc(T.version) + ' <span dir="ltr">' + esc(a.version) + "</span>");
    if (a.updated) meta.push(esc(T.updated) + ' <span dir="ltr">' + esc(a.updated) + "</span>");
    if (a.license && a.license !== "NOASSERTION") meta.push(esc(T.license) + " " + esc(a.license));
    h += meta.join(" · ") + (a.fork ? "<br>" + esc(T.fork) : "") + '</div></div><button type="button" class="x" aria-label="' + esc(T.close) + '">×</button></div>';
    if (a.shots.length) h += '<div class="gal">' + a.shots.map(function (s) { return '<img loading="lazy" alt="" src="' + esc(D.media + s) + '">'; }).join("") + "</div>";
    h += "<p>" + esc(a.desc[D.lang]) + "</p>";
    a.platforms.forEach(function (p) {
      var items = a.assets.filter(function (x) { return x.platform === p; });
      if (p === "desktop") items = rank(items);
      var s = '<div class="dsec"><h3>' + plIcon(p) + esc(D.plat[p]) + (items.length && items[0].version ? ' <small dir="ltr">' + esc(items[0].version) + "</small>" : "") + "</h3>";
      if (p === "web" && a.web) s += '<div class="dl"><a class="btn gold" href="' + esc(a.web) + '">' + esc(T.open) + "</a></div>";
      else if (p === "cli") s += "<p>" + esc(T.cli_hint) + "</p>";
      if (items.length) {
        if (p === "desktop" && items.length > 1) s += sysbar();
        s += '<div class="dl">' + items.map(function (x) {
          var dup = items.filter(function (y) { return y.kind === x.kind; }).length > 1;
          var extra = dup ? (x.arch || archOf(x) || x.name) : "";
          return '<a class="btn ' + (x === items[0] ? "gold" : "glass") + '" href="' + esc(x.url) + '"' +
            (x === items[0] && p === "desktop" && items.length > 1 ? ' title="' + esc(T.best) + '"' : "") + ">" + esc(T.download) + " " +
            esc(T.kinds[x.kind] || x.kind) + (extra ? ' <small dir="ltr">' + esc(extra) + "</small>" : "") +
            " <small>" + size(x.size) + "</small></a>";
        }).join("") + "</div>";
        var sums = items.filter(function (x) { return x.sha256; });
        if (sums.length) s += '<details class="sums"><summary>' + esc(T.sha) + "</summary>" + sums.map(function (x) {
          return '<div class="sha"><span dir="ltr">' + esc(x.name) + '</span><code>' + esc(x.sha256) +
            '</code><button type="button" data-copy="' + esc(x.sha256) + '">' + esc(T.copy) + "</button></div>";
        }).join("") + "</details>";
        if (p === "android" && a.qr) s += '<div class="qr"><img alt="QR" src="' + esc(D.media + a.qr) + '"><span>' + esc(T.scan) + "</span></div>";
      }
      if (p !== "web" && p !== "cli" && !items.length && a.page) s += '<div class="dl"><a class="btn glass" href="' + esc(a.page) + '">' + esc(T.page) + "</a></div>";
      h += s + "</div>";
    });
    h += '<div class="links"><a class="btn glass" href="' + esc(a.repo) + '">' + esc(T.source) + "</a>";
    if (a.page) h += '<a class="btn glass" href="' + esc(a.page) + '">' + esc(T.page) + "</a>";
    h += "</div>";
    body.innerHTML = h;
    if (!dlg.open) dlg.showModal();
    if (location.hash !== "#" + id) history.replaceState(null, "", "#" + encodeURIComponent(id));
  }
  document.addEventListener("click", function (ev) {
    var c = ev.target.closest(".app"); if (c) { show(c.dataset.id); return; }
    if (ev.target.closest(".x") || ev.target === dlg) dlg.close();
    var fb = ev.target.closest("[data-fam]");
    if (fb) { fam = fb.dataset.fam; try { localStorage.setItem(FAMKEY, fam); } catch (e) {} if (current) show(current); return; }
    var cp = ev.target.closest("[data-copy]");
    if (cp) navigator.clipboard.writeText(cp.dataset.copy).then(function () {
      cp.textContent = T.copied; setTimeout(function () { cp.textContent = T.copy; }, 1500);
    });
  });
  dlg.addEventListener("close", function () { history.replaceState(null, "", location.pathname + location.search); });

  /* ---- News from GitHub -------------------------------------------------
     The pages are rebuilt from time to time (icons, screenshots, categories).
     In between, the visitor's browser asks GitHub's public API itself, with no
     token: one request for the list of projects, then one for the releases of
     each project that changed, and one when an app is opened. So a new project
     or release shows at once. Without a token GitHub allows 60 requests an hour
     per visitor: answers are kept for 10 minutes, and when GitHub refuses, the
     page simply stays as it was built. */
  var API = "https://api.github.com/", KEEP = 600000, MOST = 5;
  function ask(path, stamp, done) {  // stamp: an answer saved for the same stamp stays good
    var key = "gnutux-store:" + path, old = null;
    try { old = JSON.parse(localStorage.getItem(key)); } catch (e) {}
    if (old && (stamp ? old.s === stamp : Date.now() - old.t < KEEP)) { done(old.d, old.t); return; }
    fetch(API + path, { headers: { Accept: "application/vnd.github+json" } }).then(function (r) {
      if (!r.ok) throw new Error("GitHub: " + r.status);
      return r.json();
    }).then(function (d) {
      d = slim(d);
      try { localStorage.setItem(key, JSON.stringify({ t: Date.now(), s: stamp || "", d: d })); } catch (e) {}
      done(d, Date.now());
    }).catch(function () { done(null); });
  }
  function slim(list) {  // only what is used, so the browser's storage stays small
    return list.map(function (x) {
      return x.full_name ? { name: x.name, pushed: x.pushed_at, hide: !!(x.archived || x.private) || (x.topics || []).indexOf("gnutux-hide") >= 0,
          fork: x.fork && (x.topics || []).indexOf("gnutux-store") < 0, desc: x.description || "", url: x.html_url,
          home: /^https:/.test(x.homepage || "") ? x.homepage : "", pages: x.has_pages, lang: x.language || "",
          topics: (x.topics || []).join(" "), license: (x.license || {}).spdx_id || "" }
        : { tag: x.tag_name, draft: x.draft, at: x.published_at || "", assets: (x.assets || []).map(function (f) {
          return { name: f.name, size: f.size, url: f.browser_download_url, sha: (f.digest || "").replace("sha256:", "") }; }) };
    });
  }
  function files(rel) {  // the same rules as release_assets() in tools/build.py
    var out = [];
    rel.assets.forEach(function (f) {
      var n = f.name.toLowerCase(), k = D.kinds.filter(function (k) { return n.slice(-k[0].length) === k[0]; })[0];
      if (!k) return;
      var arch = /(arm64-v8a|armeabi-v7a|aarch64|arm64|armv7l|armv7|armhf|x86_64|amd64|i386|x86|universal)/i.exec(f.name);
      out.push({ kind: k[1], platform: k[2], name: f.name, url: f.url, size: f.size, sha256: f.sha, arch: arch ? arch[1] : "" });
    });
    var test = /debug|unsigned/i;
    return out.filter(function (a) {
      return !test.test(a.name) || !out.some(function (b) { return b.kind === a.kind && !test.test(b.name); });
    });
  }
  function releases(a, done, stamp) {
    if (!D.owner) { done(false); return; }
    ask("repos/" + D.owner + "/" + a.id + "/releases?per_page=20", stamp, function (list) {
      var rels = (list || []).filter(function (r) { return !r.draft; })
        .sort(function (x, y) { return x.at < y.at ? 1 : -1; }), rel = rels[0];
      if (!rel) { done(false); return; }
      var now = files(rel), of = function (l, p) { return l.filter(function (f) { return f.platform === p; }); };
      ["desktop", "android"].forEach(function (p) {  // released separately: all_assets() in tools/build.py
        for (var i = 1; i < rels.length && !of(now, p).length; i++)
          now = now.concat(of(files(rels[i]), p).map(function (f) { f.version = rels[i].tag; return f; }));
      });
      var same = function (l) { return l.map(function (f) { return f.url + f.size; }).sort().join(); };
      if (rel.tag === a.version && same(now) === same(a.assets)) { done(false); return; }
      // the checksums a project publishes in a separate file are only in the built page
      now.forEach(function (f) { var o = a.assets.filter(function (x) { return x.url === f.url && x.size === f.size; })[0]; if (o && !f.sha256) f.sha256 = o.sha256; });
      var apk = function (l) { return (l.filter(function (f) { return f.kind === "apk"; })[0] || {}).url; };
      if (apk(now) !== apk(a.assets)) a.qr = null;  // the code drawn for the old file
      a.version = rel.tag; a.released = rel.at.slice(0, 10); a.assets = now;
      now.forEach(function (f) { if (f.platform && a.platforms.indexOf(f.platform) < 0) a.platforms.push(f.platform); });
      done(true);
    });
  }
  function letter(n) { return (n.replace(/^(GT[-_ ]|gt[-_])/, "").trim() || n).charAt(0).toUpperCase(); }
  function addProject(r) {  // a project newer than the page: its icon and pictures come with the next build
    var text = r.name + " " + r.desc + " " + r.topics, home = r.home || (r.pages ? "https://" + D.owner.toLowerCase() + ".github.io/" + r.name + "/" : "");
    var two = r.desc.split(" / "), ar = /[\u0600-\u06FF]/, both = two.length === 2 && ar.test(two[0]) && !ar.test(two[1]);
    var cat = (D.keywords.filter(function (k) { return new RegExp(k[1], "i").test(text); })[0] || ["utilities"])[0];
    var a = { id: r.name, name: { ar: r.name, en: r.name }, desc: { ar: both ? two[0] : r.desc, en: both ? two[1] : r.desc }, category: cat,
      platforms: [], repo: r.url, web: "", page: home, icon: null, shots: [], qr: null, version: "", released: "",
      updated: r.pushed.slice(0, 10), pushed: r.pushed, license: r.license, fork: false, assets: [] };
    releases(a, function () {
      if (!a.platforms.length && home) { a.platforms.push("web"); a.web = home; a.page = ""; }
      else if (!a.platforms.length && r.lang === "Shell") a.platforms.push("cli");
      byId[a.id] = a; D.apps.unshift(a);
      var sec = document.querySelector('.cat[data-cat="' + cat + '"]');
      if (!sec) {
        var order = D.cats.map(function (c) { return c[0]; }), at = order.indexOf(cat);
        sec = document.createElement("section"); sec.className = "cat"; sec.dataset.cat = cat;
        sec.innerHTML = "<h2>" + esc(D.cats[at][1]) + ' <span class="n">0</span></h2><div class="st-grid"></div>';
        var next = Array.prototype.filter.call(document.querySelectorAll(".cat"), function (s) { return order.indexOf(s.dataset.cat) > at; })[0];
        document.getElementById("sections").insertBefore(sec, next || null);
      }
      var b = document.createElement("button");
      b.type = "button"; b.className = "app"; b.dataset.id = a.id; b.dataset.plat = a.platforms.join(" ");
      b.dataset.q = text.toLowerCase();
      b.innerHTML = '<span class="ico"><span class="letter">' + esc(letter(r.name)) + '</span></span><span class="txt"><b>' + esc(a.name[D.lang]) +
        ' <span class="pl new">' + esc(T["new"]) + '</span></b><span class="desc">' + esc(a.desc[D.lang]) + '</span><span class="pls">' +
        a.platforms.map(function (p) { return '<span class="pl">' + plIcon(p) + esc(D.plat[p]) + "</span>"; }).join("") + "</span></span>";
      sec.querySelector(".st-grid").prepend(b);
      count(); apply();
    }, r.pushed);
  }
  function count() {
    document.querySelectorAll(".cat").forEach(function (s) { s.querySelector("h2 .n").textContent = s.querySelectorAll(".app").length; });
    document.querySelectorAll("#plats .chip").forEach(function (c) {
      var p = c.dataset.plat, n = c.querySelector(".n");
      if (n) n.textContent = D.apps.filter(function (a) { return p === "all" || a.platforms.indexOf(p) >= 0; }).length;
    });
    markNew();
  }
  function news() {
    if (!D.owner) return;
    ask("users/" + D.owner + "/repos?per_page=100&type=owner&sort=pushed", "", function (list, when) {
      if (!list || !list.length) return;
      var seen = {}, work = [];
      list.forEach(function (r) {
        seen[r.name] = r; var a = byId[r.name];
        if (r.hide) return;
        if (a) { if (r.pushed > (a.pushed || a.updated)) { a.updated = r.pushed.slice(0, 10); work.push([r, a]); } }
        else if (!r.fork && D.skipped.indexOf(r.name) < 0) work.push([r, null]);
      });
      // gone, private or hidden since the page was built (only when the list is complete)
      D.apps.slice().forEach(function (a) {
        var r = seen[a.id];
        if (r ? r.hide : list.length < 100) {
          var c = document.querySelector('.app[data-id="' + CSS.escape(a.id) + '"]'); if (c) c.remove();
          delete byId[a.id]; D.apps.splice(D.apps.indexOf(a), 1);
        }
      });
      work.slice(0, MOST).forEach(function (w) {
        if (w[1]) releases(w[1], function (changed) { if (changed && dlg.open && current === w[1].id) show(current, true); }, w[0].pushed);
        else addProject(w[0]);
      });
      count(); apply();
      var l = document.getElementById("live");
      l.hidden = false; l.innerHTML = "<br>" + esc(T.live) + ' <span dir="ltr">' + new Date(when).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) + "</span>";
    });
  }

  apply();
  news();
  if (location.hash.length > 1) show(decodeURIComponent(location.hash.slice(1)));
})();
