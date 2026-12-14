// beau-finopsorg.github.io - agent-toggle.js (ported from beaunelford.org; keep the copies in sync)
// "Human | Machine" view toggle. Machine mode hides the page and shows its Markdown twin
// (/index.md for /, /dir/index.md for /dir/, /page.md for /page.html, or a
// <link rel="alternate" type="text/markdown">). With no twin, <main> is converted on the fly.
// Choice persists in localStorage and ?mode=machine. All the beau-finopsorg.github.io sites share
// one origin, so the choice follows the reader across them. Load from <site root>/assets/; the
// llms.txt link resolves against this script's own URL, so each project site points at its own.
// No dependencies.
(function () {
  "use strict";

  var STORAGE_KEY = "viewMode";
  var MODES = ["human", "machine"];
  var LABELS = { human: "Human", machine: "Machine" };

  var script = document.currentScript;
  var LLMS_URL = script && script.src ? new URL("../llms.txt", script.src).href : "/llms.txt";

  var state = { mode: "human", markdown: null, rawUrl: null, loading: null };
  var pill, radios = {}, view, pre, statusEl, rawLink, copyBtn;

  // ---------- Mode persistence ----------

  function readStored() {
    try { return localStorage.getItem(STORAGE_KEY); } catch (e) { return null; }
  }

  function writeStored(mode) {
    try { localStorage.setItem(STORAGE_KEY, mode); } catch (e) {}
  }

  function initialMode() {
    var param = null;
    try { param = new URLSearchParams(location.search).get("mode"); } catch (e) {}
    if (MODES.indexOf(param) !== -1) { return param; }
    var stored = readStored();
    return MODES.indexOf(stored) !== -1 ? stored : "human";
  }

  function syncUrl(mode) {
    try {
      var url = new URL(location.href);
      if (mode === "machine") { url.searchParams.set("mode", "machine"); }
      else { url.searchParams.delete("mode"); }
      history.replaceState(history.state, "", url.pathname + url.search + url.hash);
    } catch (e) {}
  }

  // ---------- Markdown twin ----------

  function twinUrl() {
    var link = document.querySelector('link[rel~="alternate"][type="text/markdown"]');
    if (link && link.getAttribute("href")) { return new URL(link.getAttribute("href"), location.href).href; }
    var path = location.pathname;
    if (/\/$/.test(path)) { return location.origin + path + "index.md"; }
    if (/\.html?$/i.test(path)) { return location.origin + path.replace(/\.html?$/i, ".md"); }
    if (!/\.[a-z0-9]+$/i.test(path)) { return location.origin + path + ".md"; }
    return null;
  }

  function loadMarkdown() {
    if (state.loading) { return state.loading; }
    var url = twinUrl();
    var fetched = url
      ? fetch(url, { headers: { Accept: "text/markdown, text/plain;q=0.9" } }).then(function (res) {
          var type = (res.headers.get("content-type") || "").toLowerCase();
          if (!res.ok || type.indexOf("text/html") !== -1) { return null; }
          return res.text().then(function (text) { state.rawUrl = url; return text; });
        }).catch(function () { return null; })
      : Promise.resolve(null);
    state.loading = fetched.then(function (text) {
      state.markdown = text != null ? text : convertPage();
      return state.markdown;
    });
    return state.loading;
  }

  // ---------- HTML to Markdown (fallback) ----------

  var SKIP = /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|SVG|CANVAS|IFRAME|INPUT|SELECT|TEXTAREA|BUTTON|OBJECT|EMBED)$/;

  function meta(name) {
    var el = document.querySelector('meta[name="' + name + '"], meta[property="' + name + '"]');
    return el ? el.getAttribute("content") || "" : "";
  }

  function yamlString(value) {
    return '"' + String(value).replace(/\\/g, "\\\\").replace(/"/g, '\\"') + '"';
  }

  function canonicalUrl() {
    var link = document.querySelector('link[rel="canonical"]');
    return link ? link.href : location.origin + location.pathname;
  }

  function convertPage() {
    var root = document.querySelector("main") || document.body;
    var body = blocks(root).replace(/\n{3,}/g, "\n\n").trim();
    var front = [
      "---",
      "title: " + yamlString(document.title),
      "url: " + yamlString(canonicalUrl()),
      "description: " + yamlString(meta("description")),
      "---",
      ""
    ].join("\n");
    return front + "\n" + body + "\n";
  }

  // The toggle and the machine view live in <body>, so pages without <main> must skip them.
  function skipped(el) {
    return SKIP.test(el.nodeName.toUpperCase()) || el.hidden ||
      el.id === "agent-view" || el.id === "agent-toggle" ||
      el.getAttribute("aria-hidden") === "true" || el.classList.contains("skip-link") || el.classList.contains("bf-skip");
  }

  function collapse(text) { return text.replace(/\s+/g, " "); }

  function escapeMd(text) { return text.replace(/([\\`*_\[\]])/g, "\\$1"); }

  // Inline content of an element as a single Markdown line.
  function inline(node) {
    var out = "";
    for (var child = node.firstChild; child; child = child.nextSibling) {
      if (child.nodeType === 3) { out += escapeMd(collapse(child.nodeValue)); continue; }
      if (child.nodeType !== 1 || skipped(child)) { continue; }
      var tag = child.nodeName.toUpperCase();
      var inner = inline(child).trim();
      if (tag === "BR") { out += "  \n"; }
      else if (tag === "STRONG" || tag === "B") { out += inner ? "**" + inner + "**" : ""; }
      else if (tag === "EM" || tag === "I") { out += inner ? "_" + inner + "_" : ""; }
      else if (tag === "CODE") { out += "`" + child.textContent.replace(/`/g, "\\`") + "`"; }
      else if (tag === "IMG") { out += child.alt ? "![" + escapeMd(child.alt) + "](" + child.src + ")" : ""; }
      else if (tag === "A" && child.getAttribute("href")) {
        out += inner ? "[" + inner + "](" + child.href + ")" : "";
      } else { out += " " + inline(child) + " "; }
    }
    return out.replace(/ {2,}(?!\n)/g, " ");
  }

  function list(el, depth) {
    var ordered = el.nodeName.toUpperCase() === "OL";
    var lines = [], n = 1;
    for (var li = el.firstElementChild; li; li = li.nextElementSibling) {
      if (li.nodeName.toUpperCase() !== "LI" || skipped(li)) { continue; }
      var marker = ordered ? (n++) + ". " : "- ";
      var indent = new Array(depth + 1).join("  ");
      var clone = li.cloneNode(true);
      var nested = [];
      Array.prototype.forEach.call(li.querySelectorAll(":scope > ul, :scope > ol"), function (sub) {
        nested.push(list(sub, depth + 1));
      });
      Array.prototype.forEach.call(clone.querySelectorAll(":scope > ul, :scope > ol"), function (sub) {
        sub.remove();
      });
      lines.push(indent + marker + inline(clone).trim());
      if (nested.length) { lines.push(nested.join("\n")); }
    }
    return lines.join("\n");
  }

  function table(el) {
    var rows = Array.prototype.map.call(el.querySelectorAll("tr"), function (tr) {
      return Array.prototype.map.call(tr.children, function (cell) {
        return inline(cell).trim().replace(/\|/g, "\\|");
      });
    }).filter(function (r) { return r.length; });
    if (!rows.length) { return ""; }
    var width = Math.max.apply(null, rows.map(function (r) { return r.length; }));
    var line = function (r) {
      while (r.length < width) { r.push(""); }
      return "| " + r.join(" | ") + " |";
    };
    var out = [line(rows[0]), "|" + new Array(width + 1).join(" --- |")];
    rows.slice(1).forEach(function (r) { out.push(line(r)); });
    return out.join("\n");
  }

  // Block-level walk: returns Markdown separated by blank lines.
  function blocks(node) {
    var parts = [];
    var buffer = "";
    function flush() {
      var text = buffer.trim();
      if (text) { parts.push(text); }
      buffer = "";
    }
    for (var child = node.firstChild; child; child = child.nextSibling) {
      if (child.nodeType === 3) { buffer += escapeMd(collapse(child.nodeValue)); continue; }
      if (child.nodeType !== 1 || skipped(child)) { continue; }
      var tag = child.nodeName.toUpperCase();
      var heading = /^H([1-6])$/.exec(tag);
      if (heading) {
        flush();
        var text = inline(child).trim();
        if (text) { parts.push(new Array(+heading[1] + 1).join("#") + " " + text); }
      } else if (tag === "P" || tag === "SUMMARY" || tag === "FIGCAPTION") {
        flush();
        var p = inline(child).trim();
        if (p) { parts.push(tag === "SUMMARY" ? "**" + p + "**" : p); }
      } else if (tag === "UL" || tag === "OL") {
        flush();
        var l = list(child, 0);
        if (l) { parts.push(l); }
      } else if (tag === "PRE") {
        flush();
        parts.push("```\n" + child.textContent.replace(/\n$/, "") + "\n```");
      } else if (tag === "BLOCKQUOTE") {
        flush();
        parts.push(blocks(child).split("\n").map(function (s) { return "> " + s; }).join("\n"));
      } else if (tag === "HR") {
        flush();
        parts.push("---");
      } else if (tag === "TABLE") {
        flush();
        parts.push(table(child));
      } else if (tag === "DL") {
        flush();
        for (var d = child.firstElementChild; d; d = d.nextElementSibling) {
          var t = inline(d).trim();
          if (t) { parts.push(d.nodeName.toUpperCase() === "DT" ? "**" + t + "**" : t); }
        }
      } else if (/^(A|SPAN|STRONG|B|EM|I|CODE|IMG|BR|SMALL|LABEL|TIME|ABBR|SUP|SUB|MARK)$/.test(tag)) {
        buffer += inline(wrap(child));
      } else {
        flush();
        var inner = blocks(child);
        if (inner) { parts.push(inner); }
      }
    }
    flush();
    return parts.join("\n\n");
  }

  // Treat a single inline element as the only child of a fragment, so inline() renders it.
  function wrap(el) {
    var frag = document.createElement("span");
    frag.appendChild(el.cloneNode(true));
    return frag;
  }

  // ---------- UI ----------

  var CSS = [
    "html.agent-machine body > *:not(#agent-view):not(#agent-toggle){display:none !important}",
    "html.agent-machine, html.agent-machine body{background:#0a0a0b !important}",
    "#agent-toggle{position:fixed;right:16px;bottom:16px;z-index:60;display:flex;gap:2px;padding:3px;",
    "border-radius:999px;background:#14171f;border:1px solid #2b3140;box-shadow:0 6px 20px rgba(0,0,0,.25);",
    "font:600 13px/1 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}",
    "#agent-toggle [role=radio]{appearance:none;border:0;margin:0;cursor:pointer;min-height:44px;padding:0 16px;border-radius:999px;",
    "display:inline-flex;align-items:center;",
    "background:transparent;color:#aab3c2;font:inherit}",
    "#agent-toggle [role=radio]:hover{color:#fff}",
    "#agent-toggle [role=radio][aria-checked=true]{background:#eef1f6;color:#0a0a0b}",
    "#agent-toggle [role=radio]:focus-visible{outline:2px solid #c5f24a;outline-offset:2px}",
    "#agent-view{display:none;min-height:100vh;box-sizing:border-box;padding:24px 16px 96px;background:#0a0a0b;color:#d7dde8;",
    "font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}",
    "html.agent-machine #agent-view{display:block}",
    "#agent-view .agent-bar{max-width:880px;margin:0 auto 16px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}",
    "#agent-view .agent-bar .agent-title{flex:1 1 auto;color:#8b95a7;font-size:12px;letter-spacing:.04em;text-transform:uppercase}",
    "#agent-view .agent-bar a,#agent-view .agent-bar button{font:inherit;font-size:12px;color:#d7dde8;background:#161a23;",
    "border:1px solid #2b3140;border-radius:6px;min-height:44px;padding:0 12px;display:inline-flex;align-items:center;cursor:pointer;text-decoration:none}",
    "#agent-view .agent-bar a:hover,#agent-view .agent-bar button:hover{border-color:#c5f24a;color:#fff}",
    "#agent-view .agent-bar a:focus-visible,#agent-view .agent-bar button:focus-visible{outline:2px solid #c5f24a;outline-offset:2px}",
    "#agent-view pre{max-width:880px;margin:0 auto;white-space:pre-wrap;word-wrap:break-word;overflow-wrap:anywhere;",
    "background:#11141b;border:1px solid #1f2430;border-radius:8px;padding:20px;font:inherit}",
    "#agent-view .agent-status{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}",
    "@media print{#agent-toggle{display:none !important}}"
  ].join("");

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    for (var key in attrs) { node.setAttribute(key, attrs[key]); }
    if (text) { node.textContent = text; }
    return node;
  }

  function buildToggle() {
    pill = el("div", { id: "agent-toggle", role: "radiogroup", "aria-label": "View this page as" });
    MODES.forEach(function (mode) {
      var btn = el("button", { type: "button", role: "radio", "data-mode": mode, "aria-checked": "false", tabindex: "-1" }, LABELS[mode]);
      btn.addEventListener("click", function () { setMode(mode, true); });
      radios[mode] = btn;
      pill.appendChild(btn);
    });
    pill.addEventListener("keydown", onKeydown);
    document.body.appendChild(pill);
  }

  function onKeydown(event) {
    var index = MODES.indexOf(state.mode);
    var next = null;
    switch (event.key) {
      case "ArrowRight": case "ArrowDown": next = MODES[(index + 1) % MODES.length]; break;
      case "ArrowLeft": case "ArrowUp": next = MODES[(index - 1 + MODES.length) % MODES.length]; break;
      case "Home": next = MODES[0]; break;
      case "End": next = MODES[MODES.length - 1]; break;
      case " ": case "Enter":
        var focused = document.activeElement && document.activeElement.getAttribute("data-mode");
        if (focused) { next = focused; }
        break;
      default: return;
    }
    event.preventDefault();
    if (next) { setMode(next, true); radios[next].focus(); }
  }

  function buildView() {
    view = el("section", { id: "agent-view", "aria-label": "Machine view: Markdown version of this page" });
    var bar = el("div", { class: "agent-bar" });
    bar.appendChild(el("span", { class: "agent-title" }, "Markdown"));
    copyBtn = el("button", { type: "button" }, "Copy");
    copyBtn.addEventListener("click", copyMarkdown);
    rawLink = el("a", { href: "#", target: "_blank", rel: "noopener" }, "Raw .md");
    bar.appendChild(copyBtn);
    bar.appendChild(rawLink);
    bar.appendChild(el("a", { href: LLMS_URL, target: "_blank", rel: "noopener" }, "llms.txt"));
    pre = el("pre", { tabindex: "0" }, "Loading Markdown…");
    statusEl = el("div", { class: "agent-status", role: "status", "aria-live": "polite" });
    view.appendChild(bar);
    view.appendChild(pre);
    view.appendChild(statusEl);
    document.body.appendChild(view);
  }

  function announce(text) {
    statusEl.textContent = "";
    setTimeout(function () { statusEl.textContent = text; }, 30);
  }

  function copyMarkdown() {
    var text = state.markdown || "";
    var done = function () {
      copyBtn.textContent = "Copied";
      announce("Markdown copied to clipboard");
      setTimeout(function () { copyBtn.textContent = "Copy"; }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { legacyCopy(text) && done(); });
    } else if (legacyCopy(text)) { done(); }
  }

  function legacyCopy(text) {
    var area = el("textarea", { readonly: "", "aria-hidden": "true" });
    area.value = text;
    area.style.cssText = "position:fixed;top:-1000px;opacity:0";
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) {}
    area.remove();
    return ok;
  }

  function render() {
    if (!view) { buildView(); }
    loadMarkdown().then(function (markdown) {
      pre.textContent = markdown;
      if (state.rawUrl) {
        rawLink.href = state.rawUrl;
        rawLink.removeAttribute("download");
      } else {
        // No twin on the server: offer the generated Markdown as a file instead.
        var name = (location.pathname.replace(/\/$/, "/index").split("/").pop() || "index").replace(/\.html?$/i, "");
        rawLink.href = URL.createObjectURL(new Blob([markdown], { type: "text/markdown;charset=utf-8" }));
        rawLink.setAttribute("download", name + ".md");
      }
    });
  }

  function setMode(mode, userChoice) {
    state.mode = mode;
    MODES.forEach(function (m) {
      var on = m === mode;
      radios[m].setAttribute("aria-checked", on ? "true" : "false");
      radios[m].setAttribute("tabindex", on ? "0" : "-1");
    });
    document.documentElement.classList.toggle("agent-machine", mode === "machine");
    if (mode === "machine") { render(); window.scrollTo(0, 0); }
    if (userChoice) {
      writeStored(mode);
      syncUrl(mode);
      if (statusEl) { announce(mode === "machine" ? "Machine view: Markdown" : "Human view"); }
    }
  }

  function init() {
    // Embedded pages (e.g. a tool loaded in an iframe) follow the parent.
    if (window.self !== window.top) { return; }
    var style = el("style", { id: "agent-toggle-style" });
    style.textContent = CSS;
    document.head.appendChild(style);
    buildToggle();
    setMode(initialMode(), false);
  }

  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", init); }
  else { init(); }
})();
