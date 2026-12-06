// Helpdesk AI: greeting, chat panel, copy buttons, service worker.
// Every page works without this file: the chat button is a link to the full-page chat.
(function () {
  "use strict";
  var doc = document.documentElement;
  doc.classList.add("js");
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- privacy: the chats saved in this browser ----------
  var chatsStatus = document.getElementById("chats-status");
  document.querySelectorAll("[data-download-chats]").forEach(function (b) {
    b.addEventListener("click", function () {
      var data = "[]";
      try { data = localStorage.getItem("hd-chats") || "[]"; } catch (e) { /* private mode */ }
      var blob = new Blob([JSON.stringify(JSON.parse(data), null, 2)], { type: "application/json" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = b.dataset.filename;
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    });
  });
  document.querySelectorAll("[data-delete-chats]").forEach(function (b) {
    b.addEventListener("click", function () {
      if (!window.confirm(b.dataset.confirmText)) { return; }
      try { localStorage.removeItem("hd-chats"); sessionStorage.removeItem("hd-current"); } catch (e) { /* ignore */ }
      if (chatsStatus) { chatsStatus.textContent = b.dataset.done; }
    });
  });

  // ---------- toast: a short in-app message (new notifications) ----------
  function toast(text, url) {
    var box = document.createElement(url ? "a" : "div");
    box.className = "toast";
    box.setAttribute("role", "status");
    box.textContent = text;
    if (url) { box.href = url; }
    document.body.appendChild(box);
    setTimeout(function () { box.classList.add("is-in"); }, 20);
    setTimeout(function () { box.classList.remove("is-in"); setTimeout(function () { box.remove(); }, 300); }, 6000);
  }

  // ---------- Web Push on/off (settings page); the bell is the fallback ----------
  var pushBtn = document.getElementById("push-toggle");
  if (pushBtn) {
    var pushStatus = document.getElementById("push-status");
    var setStatus = function (key) { pushStatus.textContent = pushStatus.dataset[key]; };
    var b64 = function (s) {
      var pad = "=".repeat((4 - s.length % 4) % 4);
      var raw = atob((s + pad).replace(/-/g, "+").replace(/_/g, "/"));
      return Uint8Array.from(raw, function (c) { return c.charCodeAt(0); });
    };
    var post = function (url, body) {
      return fetch(url, { method: "POST", credentials: "same-origin", body: JSON.stringify(body),
        headers: { "Content-Type": "application/json", "X-CSRFToken": pushBtn.dataset.csrf } });
    };
    if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
      setStatus("unsupported");
    } else {
      navigator.serviceWorker.ready.then(function (reg) {
        return reg.pushManager.getSubscription().then(function (sub) {
          var render = function (on) {
            pushBtn.hidden = false;
            pushBtn.textContent = on ? pushBtn.dataset.labelOn : pushBtn.dataset.labelOff;
            setStatus(Notification.permission === "denied" ? "denied" : (on ? "on" : "off"));
          };
          render(!!sub);
          pushBtn.addEventListener("click", function () {
            reg.pushManager.getSubscription().then(function (current) {
              if (current) {
                return post(pushBtn.dataset.unsubscribe, { endpoint: current.endpoint })
                  .then(function () { return current.unsubscribe(); }).then(function () { render(false); });
              }
              return fetch(pushBtn.dataset.keyUrl).then(function (r) { return r.json(); }).then(function (k) {
                if (!k.key) { setStatus("unsupported"); return; }
                return reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64(k.key) })
                  .then(function (s) { return post(pushBtn.dataset.subscribe, s.toJSON()); })
                  .then(function () { render(true); });
              });
            }).catch(function () { setStatus(Notification.permission === "denied" ? "denied" : "unsupported"); });
          });
        });
      });
    }
  }

  // ---------- forms: confirm before deleting, show that slow actions are working ----------
  document.querySelectorAll("form[data-confirm]").forEach(function (f) {
    f.addEventListener("submit", function (e) { if (!window.confirm(f.dataset.confirm)) { e.preventDefault(); } });
  });
  document.querySelectorAll("form[data-busy]").forEach(function (f) {
    f.addEventListener("submit", function () {
      var b = f.querySelector("button[type=submit]");
      if (!b) { return; }
      f.setAttribute("aria-busy", "true");
      b.classList.add("is-busy");
      if (!f.nextElementSibling || !f.nextElementSibling.classList.contains("skeleton-card")) {
        var sk = document.createElement("div");
        sk.className = "skeleton-card";
        sk.setAttribute("aria-hidden", "true");
        for (var i = 0; i < 3; i++) { var line = document.createElement("span"); line.className = "skeleton"; sk.appendChild(line); }
        f.insertAdjacentElement("afterend", sk);
      }
      setTimeout(function () { b.disabled = true; }, 0);   // after the browser has read the button's value
    });
  });

  // ---------- "Copy link" buttons ----------
  document.querySelectorAll("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var input = document.getElementById(btn.dataset.copy);
      var status = document.querySelector("[data-copy-status]");
      input.select();
      var done = function (msg) { if (status) { status.textContent = msg; } };
      if (navigator.clipboard) {
        navigator.clipboard.writeText(input.value).then(
          function () { done(btn.dataset.copied); },
          function () { done(btn.dataset.fallback); });
      } else { done(btn.dataset.fallback); }
    });
  });

  // ---------- new request: "Did one of these help?" while the student types ----------
  var requestForm = document.getElementById("request-form");
  if (requestForm && requestForm.dataset.similar) {
    var box = document.getElementById("similar-box");
    var itemsBox = document.getElementById("similar-items");
    var msg = document.getElementById("r-message");
    var timer = null, lastQ = "";
    var lookUp = function () {
      var q = msg.value.trim();
      if (q.length < 12 || q === lastQ) { return; }
      lastQ = q;
      fetch(requestForm.dataset.similar + "?q=" + encodeURIComponent(q), { credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          itemsBox.textContent = "";
          (data.items || []).forEach(function (item) {
            var d = document.createElement("details");
            d.className = "similar-item";
            var sum = document.createElement("summary");
            sum.textContent = item.q;
            var a = document.createElement("p");
            a.textContent = item.a;
            d.appendChild(sum); d.appendChild(a);
            itemsBox.appendChild(d);
          });
          box.hidden = !(data.items || []).length;
        }).catch(function () { /* optional help only */ });
    };
    msg.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(lookUp, 600); });
    if (msg.value.trim()) { lookUp(); }
  }

  // Scrolling tab strips show the current tab.
  document.querySelectorAll(".segmented-scroll [aria-current], .day-strip [aria-current]").forEach(function (a) {
    var strip = a.parentElement;
    strip.scrollLeft = a.offsetLeft - (strip.clientWidth - a.offsetWidth) / 2;
  });

  // ---------- new student checklist: tick without reloading ----------
  document.querySelectorAll("form[data-tick]").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      var btn = f.querySelector("button");
      var token = f.querySelector("input[name=csrf_token]").value;
      fetch(f.action, { method: "POST", credentials: "same-origin",
        headers: { "X-CSRFToken": token, "Accept": "application/json" } })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          btn.setAttribute("aria-checked", String(d.done));
          f.closest("li").classList.toggle("is-done", d.done);
          var list = document.querySelector("[data-checklist]");
          var done = list.querySelectorAll("li.is-done").length;
          var total = list.querySelectorAll("li").length;
          var bar = document.querySelector(".checklist-progress");
          var count = document.getElementById("checklist-count");
          if (bar) { bar.value = done; }
          if (count) { count.textContent = count.textContent.replace(/\d+(\D+)\d+/, done + "$1" + total); }
        }).catch(function () { f.submit(); });
    });
  });

  // ---------- the bell: unread count, refreshed every minute ----------
  var bell = document.querySelector("[data-bell]");
  if (bell) {
    var bellCount = bell.querySelector(".bell-count");
    var lastUnread = Number(bellCount.textContent) || 0;
    var refreshBell = function () {
      if (document.hidden) { return; }
      fetch(bell.dataset.countUrl, { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (d) {
        bellCount.textContent = d.unread;
        bellCount.hidden = !d.unread;
        bell.setAttribute("aria-label", d.unread ? bell.dataset.labelUnread.replace("{n}", d.unread) : bell.dataset.label);
        if (d.unread > lastUnread && d.latest) { toast(d.latest.text, d.latest.url); }
        lastUnread = d.unread;
        document.dispatchEvent(new CustomEvent("hd:notifications", { detail: d }));
      }).catch(function () { /* offline */ });
    };
    setInterval(refreshBell, 60000);
    document.addEventListener("visibilitychange", refreshBell);
  }

  var panel = document.getElementById("chat-panel");
  var fab = document.getElementById("chat-fab");
  if (!panel || !fab || typeof panel.showModal !== "function") { registerWorker(); return; }

  var log = document.getElementById("chat-log");
  var body = document.getElementById("chat-body");
  var form = document.getElementById("chat-form");
  var input = document.getElementById("chat-input");
  var T = panel.dataset;
  var opener = null;

  // ---------- greeting: pops up once per visit, then flies into the chat button ----------
  var greeting = document.getElementById("greeting");
  var seen = false;
  try { seen = sessionStorage.getItem("hd-greeted") === "1"; } catch (e) { /* private mode */ }
  // ---------- first-login walkthrough: five screens, swipe, Back / Next / Skip, shown once per student ----------
  var walk = document.getElementById("walkthrough");
  function setupWalkthrough(dlg) {
    var slides = dlg.querySelectorAll("[data-wt-slide]");
    var track = dlg.querySelector("[data-wt-track]");
    var dots = dlg.querySelectorAll("[data-wt-dot]");
    var back = dlg.querySelector("[data-wt-back]");
    var next = dlg.querySelector("[data-wt-next]");
    var skip = dlg.querySelector("[data-wt-skip]");
    var total = slides.length;
    var current = 1;
    function go(n) {
      current = Math.max(1, Math.min(total, n));
      track.style.transform = "translateX(" + (-(current - 1) * 100) + "%)";
      slides.forEach(function (s) {
        var on = Number(s.dataset.wtSlide) === current;
        s.setAttribute("aria-hidden", on ? "false" : "true");
        s.inert = !on;
      });
      dots.forEach(function (d) { d.setAttribute("aria-selected", String(Number(d.dataset.wtDot) === current)); });
      back.hidden = current === 1;
      skip.hidden = current === total;
      dlg.dataset.slide = String(current);
      next.textContent = current === total ? next.dataset.done : next.dataset.next;
      dlg.setAttribute("aria-labelledby", "wt-title-" + current);
    }
    function finish() { if (dlg.open) { dlg.close(); } }
    next.addEventListener("click", function () { if (current < total) { go(current + 1); } else { finish(); } });
    back.addEventListener("click", function () { go(current - 1); });
    skip.addEventListener("click", finish);
    // The page behind does not scroll while the onboarding is open.
    dlg.addEventListener("close", function () { document.documentElement.classList.remove("wt-lock"); });
    dots.forEach(function (d) { d.addEventListener("click", function () { go(Number(d.dataset.wtDot)); }); });
    dlg.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight") { go(current + 1); } else if (e.key === "ArrowLeft") { go(current - 1); }
    });
    // Swipe: follow the finger, then snap to the next or previous screen.
    var startX = null, startY = 0, dx = 0;
    track.addEventListener("pointerdown", function (e) {
      if (e.pointerType === "mouse" && e.button !== 0) { return; }
      startX = e.clientX; startY = e.clientY; dx = 0;
      track.classList.add("is-dragging");
    });
    track.addEventListener("pointermove", function (e) {
      if (startX === null) { return; }
      dx = e.clientX - startX;
      if (Math.abs(dx) < Math.abs(e.clientY - startY)) { return; }
      track.style.transform = "translateX(calc(" + (-(current - 1) * 100) + "% + " + dx + "px))";
    });
    function release() {
      if (startX === null) { return; }
      track.classList.remove("is-dragging");
      startX = null;
      if (dx < -50) { go(current + 1); } else if (dx > 50) { go(current - 1); } else { go(current); }
    }
    track.addEventListener("pointerup", release);
    track.addEventListener("pointercancel", release);
    track.addEventListener("pointerleave", release);
    dlg.openAt = function () {
      go(1);
      document.documentElement.classList.add("wt-lock");
      dlg.showModal();
      next.focus();
    };
    go(1);
  }
  if (walk && typeof walk.showModal === "function") {
    setupWalkthrough(walk);
    document.querySelectorAll("[data-open-walkthrough]").forEach(function (b) {
      b.addEventListener("click", function () { walk.openAt(); });
    });
  }
  if (walk && walk.dataset.auto === "1" && typeof walk.showModal === "function") {
    walk.addEventListener("close", function () {
      fetch(walk.dataset.seenUrl, { method: "POST", credentials: "same-origin",
        headers: { "X-CSRFToken": walk.dataset.csrf, "Accept": "application/json" } }).catch(function () { /* next login */ });
      runGreeting();
    }, { once: true });
    walk.openAt();
  } else {
    runGreeting();
  }

  function runGreeting() {
  if (greeting && !seen) {
    greeting.hidden = false;
    fab.classList.add("is-waiting");
    var timer = setTimeout(leave, 2000);
    var leaving = false;
    function leave() {
      if (leaving) { return; }
      leaving = true;
      clearTimeout(timer);
      try { sessionStorage.setItem("hd-greeted", "1"); } catch (e) { /* ignore */ }
      var card = document.getElementById("greeting-card");
      var finish = function () {
        greeting.hidden = true;
        fab.classList.remove("is-waiting");
        fab.classList.add("is-arrived");
        ["pointerdown", "keydown"].forEach(function (ev) { document.removeEventListener(ev, leave, true); });
      };
      if (reduced) { finish(); return; }
      var a = card.getBoundingClientRect();
      var b = fab.getBoundingClientRect();
      var dx = (b.left + b.width / 2) - (a.left + a.width / 2);
      var dy = (b.top + b.height / 2) - (a.top + a.height / 2);
      var s = b.width / a.width;
      card.style.animation = "none";
      greeting.classList.add("is-leaving");
      requestAnimationFrame(function () {
        card.style.transform = "translate(" + dx + "px," + dy + "px) scale(" + s + ")";
      });
      setTimeout(finish, 430);
    }
    ["pointerdown", "keydown"].forEach(function (ev) { document.addEventListener(ev, leave, true); });
  }
  }

  // "More" in the bottom bar opens the menu sheet (the link to /more works without JavaScript).
  document.querySelectorAll("[data-open-menu]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      var menu = document.querySelector("details.menu");
      if (!menu || window.matchMedia("(min-width: 720px)").matches) { return; }
      e.preventDefault();
      menu.open = true;
      var first = menu.querySelector(".menu-sheet a");
      if (first) { first.focus(); }
    });
  });

  // While someone types in a form field the chat button steps aside, so it never covers what they write.
  document.addEventListener("focusin", function (e) {
    if (e.target.matches("main input:not([type=checkbox]):not([type=radio]), main textarea, main select")) {
      fab.classList.add("is-hidden");
    }
  });
  document.addEventListener("focusout", function () { fab.classList.remove("is-hidden"); });

  // ---------- chat panel ----------
  // The conversation lives in this browser: the current chat in a list of saved chats (localStorage),
  // so a student can continue later. Each request sends the whole conversation to the server.
  var S = JSON.parse(T.strings || "{}");
  var CHATS_KEY = "hd-chats";
  var CURRENT_KEY = "hd-current";
  var OPEN_KEY = "hd-open";
  var IDLE_MS = 60000;
  var MAX_CHATS = 20;
  var idleTimer = null;
  var sending = false;
  var pendingAfter = null;
  var pendingImage = null;   // {data: base64, url: object URL}
  var speaking = null;       // the button whose answer is being read aloud
  var chatList = document.getElementById("chat-list");
  var chatListItems = document.getElementById("chat-list-items");
  var chatsBtn = panel.querySelector("[data-chats]");

  function scrollDown() { body.scrollTop = body.scrollHeight; }
  function open(e) {
    if (e) { e.preventDefault(); }
    opener = e && e.currentTarget ? e.currentTarget : fab;
    panel.showModal();
    fab.setAttribute("aria-expanded", "true");
    scrollDown();
    setTimeout(function () { input.focus(); }, 50);
  }
  function close() { clearTimeout(idleTimer); stopSpeaking(); panel.close(); }
  panel.addEventListener("close", function () {
    fab.setAttribute("aria-expanded", "false");
    if (opener) { opener.focus(); }
  });
  fab.setAttribute("aria-expanded", "false");
  fab.addEventListener("click", open);
  document.querySelectorAll("[data-open-chat]").forEach(function (el) { el.addEventListener("click", open); });
  panel.querySelector("[data-close-chat]").addEventListener("click", function () { endChat(close); });
  // Escape closes the chat. A file picker closed without a file also fires "cancel" (on the file input,
  // bubbling up here): that one must not close the chat.
  panel.addEventListener("cancel", function (e) {
    if (e.target !== panel) { return; }
    e.preventDefault();
    endChat(close);
  });
  panel.addEventListener("click", function (e) { if (e.target === panel) { endChat(close); } });
  panel.querySelector("[data-new-chat]").addEventListener("click", function () { endChat(newChat); });
  panel.querySelectorAll("[data-chat-lang]").forEach(function (a) {
    a.addEventListener("click", function () { store(sessionStorage, OPEN_KEY, "1"); });
  });

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text) { node.textContent = text; }
    return node;
  }
  function icon(paths) {
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    paths.forEach(function (d) {
      var p = document.createElementNS("http://www.w3.org/2000/svg", "path");
      p.setAttribute("d", d);
      p.setAttribute("fill", "none");
      p.setAttribute("stroke", "currentColor");
      p.setAttribute("stroke-width", "2");
      p.setAttribute("stroke-linecap", "round");
      p.setAttribute("stroke-linejoin", "round");
      svg.appendChild(p);
    });
    return svg;
  }
  var ICONS = {
    read: ["M11 5L6 9H3v6h3l5 4z", "M15.5 8.5a5 5 0 0 1 0 7", "M18.5 5.5a9 9 0 0 1 0 13"],
    stop: ["M7 7h10v10H7z"],
    simpler: ["M4 7h16", "M4 12h10", "M4 17h6"],
    translate: ["M4 5h8", "M8 3v2", "M5.5 5c1 4 3.5 7 6.5 8.5", "M10.5 5c-1 4-3.5 7-6.5 8.5", "M13 21l4-9 4 9", "M14.5 18h5"],
    copy: ["M9 9h11v11H9z", "M5 15H4V4h11v1"],
    share: ["M12 3v12", "M7 8l5-5 5 5", "M5 13v7h14v-7"],
    check: ["M5 12l5 5 9-10"]
  };
  function load(storage, key, fallback) {
    try { var v = storage.getItem(key); return v === null ? fallback : JSON.parse(v); } catch (e) { return fallback; }
  }
  function store(storage, key, value) { try { storage.setItem(key, JSON.stringify(value)); } catch (e) { /* full or private */ } }
  function forget(storage, key) { try { storage.removeItem(key); } catch (e) { /* ignore */ } }

  // ---------- saved chats ----------
  function allChats() { return load(localStorage, CHATS_KEY, []); }
  function saveChats(list) { store(localStorage, CHATS_KEY, list.slice(0, MAX_CHATS)); }
  function newId() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
  var chat = (function () {
    var id = load(sessionStorage, CURRENT_KEY, null);
    var found = id && allChats().filter(function (c) { return c.id === id; })[0];
    return found || { id: newId(), title: "", updated: 0, turns: [], rated: false, asked: false };
  })();
  var conv = chat.turns;
  function save() {
    chat.turns = conv.slice(-40);
    chat.updated = Date.now();
    var firstQ = conv.filter(function (t) { return t.role === "user"; })[0];
    chat.title = firstQ ? (firstQ.text || S.screenshot).slice(0, 80) : "";
    store(sessionStorage, CURRENT_KEY, chat.id);
    if (!conv.length) { return; }
    var list = allChats().filter(function (c) { return c.id !== chat.id; });
    list.unshift(chat);
    saveChats(list);
  }

  function showChatList(show) {
    chatList.hidden = !show;
    body.hidden = show;
    form.hidden = show;
    chatsBtn.setAttribute("aria-expanded", String(show));
    if (!show) { input.focus(); return; }
    chatListItems.textContent = "";
    var list = allChats();
    if (!list.length) { chatListItems.appendChild(el("li", "chat-list-empty", S.chatsEmpty)); }
    list.forEach(function (c) {
      var li = el("li", "chat-list-item" + (c.id === chat.id ? " is-current" : ""));
      var go = el("button", "chat-list-open");
      go.type = "button";
      go.appendChild(el("span", "chat-list-title", c.title || S.screenshot));
      go.appendChild(el("span", "chat-list-date", new Date(c.updated).toLocaleString(document.documentElement.lang, { dateStyle: "medium", timeStyle: "short" })));
      go.setAttribute("aria-label", S["continue"] + ": " + (c.title || S.screenshot));
      go.addEventListener("click", function () { switchTo(c.id); });
      var del = el("button", "icon-button");
      del.type = "button";
      del.setAttribute("aria-label", S.deleteChat + ": " + (c.title || ""));
      del.appendChild(icon(["M5 7h14", "M10 11v6", "M14 11v6", "M6 7l1 13h10l1-13", "M9 7V4h6v3"]));
      del.addEventListener("click", function () {
        saveChats(allChats().filter(function (x) { return x.id !== c.id; }));
        if (c.id === chat.id) { newChat(true); }
        showChatList(true);
      });
      li.appendChild(go);
      li.appendChild(del);
      chatListItems.appendChild(li);
    });
    var first = chatListItems.querySelector("button");
    if (first) { first.focus(); }
  }
  chatsBtn.addEventListener("click", function () { showChatList(chatList.hidden); });
  panel.querySelector("[data-chats-back]").addEventListener("click", function () { showChatList(false); });

  function switchTo(id) {
    var found = allChats().filter(function (c) { return c.id === id; })[0];
    if (!found) { return; }
    chat = found;
    conv = chat.turns;
    store(sessionStorage, CURRENT_KEY, chat.id);
    clearLog();
    showChatList(false);
    restore(false);
  }
  function clearLog() {
    stopSpeaking();
    log.querySelectorAll("li").forEach(function (li) {
      if (!li.hasAttribute("data-starters") && li !== log.firstElementChild) { li.remove(); }
    });
  }

  // ---------- rendering ----------
  function addRow(cls) {
    var li = el("li", cls);
    log.appendChild(li);
    scrollDown();
    return li;
  }

  // Plain text with "- " list lines and **bold**, built safely (no innerHTML).
  function renderText(target, text) {
    target.textContent = "";
    var list = null;
    text.split(/\n+/).forEach(function (line) {
      var item = line.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/);
      var node;
      if (item) {
        if (!list) { list = el("ul", "msg-list"); target.appendChild(list); }
        node = el("li");
        list.appendChild(node);
        line = item[1];
      } else {
        if (!line.trim()) { return; }
        list = null;
        node = el("p");
        target.appendChild(node);
      }
      line.split(/(\*\*[^*]+\*\*)/).forEach(function (bit) {
        if (/^\*\*[^*]+\*\*$/.test(bit)) { node.appendChild(el("strong", null, bit.slice(2, -2))); }
        else if (bit) { node.appendChild(document.createTextNode(bit.replace(/\*\*/g, ""))); }
      });
    });
  }

  function courseCards(cards, seeAll, total) {
    var wrap = el("div", "course-block");
    var ul = el("ul", "course-cards");
    cards.forEach(function (c) {
      var li = el("li");
      var a = el("a", "course-card");
      a.href = c.url;
      a.appendChild(el("span", "course-card-name", c.name));
      a.appendChild(el("span", "course-card-meta", c.code + " · " +
        S.card.replace("{credits}", c.credits).replace("{term}", c.term).replace("{language}", c.language)));
      if (c.line) { a.appendChild(el("span", "course-card-line", c.line)); }
      li.appendChild(a);
      ul.appendChild(li);
    });
    wrap.appendChild(ul);
    if (seeAll) {
      var more = el("a", "see-all", total > cards.length ? S.seeAllN.replace("{n}", total) : S.seeAll);
      more.href = seeAll;
      wrap.appendChild(more);
    }
    return wrap;
  }

  function linkChips(label, items, cls) {
    var wrap = el("div", "source-chips" + (cls ? " " + cls : ""));
    wrap.appendChild(el("span", "source-label", label));
    items.forEach(function (s) {
      var a = el("a", "source-chip", s.title || s.url);
      a.href = s.url;
      if (!/^tel:/.test(s.url)) { a.target = "_blank"; a.rel = "noopener noreferrer"; }
      wrap.appendChild(a);
    });
    return wrap;
  }

  function staffButton(primary) {
    var b = el("button", primary ? "" : "secondary", primary ? S.sendStaff : S.sendInstead);
    b.type = "button";
    b.addEventListener("click", function () { showEscalate(); });
    return b;
  }

  // Read aloud, Explain simpler, Translate, Copy, Share: under every answer.
  function answerTools(turn, li) {
    var bar = el("div", "msg-tools");
    function tool(name, label, fn) {
      var b = el("button", "msg-tool");
      b.type = "button";
      b.setAttribute("aria-label", label);
      b.title = label;
      b.appendChild(icon(ICONS[name]));
      b.addEventListener("click", function () { fn(b); });
      bar.appendChild(b);
      return b;
    }
    if ("speechSynthesis" in window) { tool("read", S.read, function (b) { toggleSpeak(turn.text, b); }); }
    tool("simpler", S.simpler, function () { rewriteTurn(turn, "simplify"); });
    tool("translate", S.translate, function () { rewriteTurn(turn, "translate"); });
    tool("copy", S.copy, function (b) { copyText(turn.text, b); });
    tool("share", S.share, function (b) {
      if (navigator.share) { navigator.share({ text: turn.text }).catch(function () { /* cancelled */ }); }
      else { copyText(turn.text, b, "share"); }
    });
    li.appendChild(bar);
  }

  function botMessage(turn) {
    var li = addRow("msg msg--bot" + (turn.kind === "safety" ? " msg--safety" : ""));
    if (turn.kind === "safety") { li.appendChild(el("p", "safety-title", S.safetyTitle)); }
    var textBox = el("div", "msg-text");
    li.appendChild(textBox);
    renderText(textBox, turn.text || "");
    if (turn.cards && turn.cards.length) { li.appendChild(courseCards(turn.cards, turn.seeAll, turn.total)); }
    if (turn.sources && turn.sources.length) { li.appendChild(linkChips(S.sources, turn.sources)); }
    if (turn.links && turn.links.length) { li.appendChild(linkChips(S.official, turn.links)); }
    if (turn.contacts && turn.contacts.length) { li.appendChild(linkChips("", turn.contacts, "safety-contacts")); }
    if (turn.kind === "safety") {
      var row = el("div", "msg-actions");
      row.appendChild(staffButton(true));
      li.appendChild(row);
    }
    if (turn.urgent && turn.kind !== "safety") {
      var urgent = el("div", "urgent-note");
      urgent.appendChild(el("p", null, S.urgent));
      urgent.appendChild(staffButton(true));
      li.appendChild(urgent);
    }
    if (turn.kind === "answer" || turn.kind === "staff" || turn.kind === "rewrite") {
      if (turn.kind !== "rewrite" && turn.confidence) {
        var meta = el("div", "msg-meta");
        meta.appendChild(el("span", "badge " + (turn.confidence === "sure" ? "badge-high" : "badge-medium"),
          turn.confidence === "sure" ? S.sure : S.unsure));
        li.appendChild(meta);
      }
      if (turn.text) { answerTools(turn, li); }
    }
    if (turn.logId) { li.dataset.log = turn.logId; }
    return li;
  }
  function userMessage(turn) {
    var li = addRow("msg msg--user");
    if (turn.fileName) {
      li.appendChild(el("p", "msg-file", "\ud83d\udcc4 " + turn.fileName));
    } else if (turn.image) {
      var img = el("img", "msg-image");
      img.src = turn.image;
      img.alt = S.screenshot;
      li.appendChild(img);
    } else if (turn.hadImage) {
      li.appendChild(el("p", "msg-note msg-note--light", "🖼 " + S.screenshot));
    }
    if (turn.text) { li.appendChild(el("p", null, turn.text)); }
    return li;
  }

  // "This helped" and "Send to staff instead": only under the newest answer.
  function lastBot() {
    var bots = log.querySelectorAll("li.msg--bot:not(.rating-card):not(.escalate-card):not(.msg--typing)");
    return bots.length ? bots[bots.length - 1] : null;
  }
  function placeActions() {
    log.querySelectorAll(".msg-actions.latest").forEach(function (a) { a.remove(); });
    var last = conv[conv.length - 1];
    if (!last || last.role !== "assistant" || !(last.real || last.kind === "staff")) { return; }
    var li = lastBot();
    if (!li) { return; }
    var actions = el("div", "msg-actions latest");
    if (last.real && !chat.rated) {
      var helped = el("button", "secondary", S.helped);
      helped.type = "button";
      helped.addEventListener("click", function () { helped.remove(); showRating(false); });
      actions.appendChild(helped);
    }
    if (!last.urgent) { actions.appendChild(staffButton(last.kind === "staff")); }
    if (actions.children.length) { li.appendChild(actions); }
  }

  function starters(show) {
    var chips = log.querySelector("[data-starters]");
    if (chips) { chips.hidden = !show; }
  }
  log.querySelectorAll("[data-starters] .chip").forEach(function (b) {
    b.addEventListener("click", function () { send(b.dataset.ask); });
  });

  function restore(reopen) {
    conv.forEach(function (turn) { if (turn.role === "user") { userMessage(turn); } else { botMessage(turn); } });
    starters(conv.length === 0);
    placeActions();
    if (reopen && load(sessionStorage, OPEN_KEY, null)) { forget(sessionStorage, OPEN_KEY); open(); }
    scrollDown();
  }

  // ---------- read aloud, copy ----------
  function stopSpeaking() {
    if ("speechSynthesis" in window) { window.speechSynthesis.cancel(); }
    if (speaking) { setToolIcon(speaking, "read", S.read); speaking = null; }
  }
  function setToolIcon(b, name, label) {
    b.textContent = "";
    b.appendChild(icon(ICONS[name]));
    b.setAttribute("aria-label", label);
    b.title = label;
  }
  function toggleSpeak(text, b) {
    if (speaking === b) { stopSpeaking(); return; }
    stopSpeaking();
    var u = new SpeechSynthesisUtterance(text);
    u.lang = /[äöå]/i.test(text) || T.lang === "fi" && !/\b(the|and|you)\b/i.test(text) ? "fi-FI" : "en-GB";
    u.onend = u.onerror = function () { if (speaking === b) { stopSpeaking(); } };
    speaking = b;
    setToolIcon(b, "stop", S.stopRead);
    window.speechSynthesis.speak(u);
  }
  function copyText(text, b, name) {
    var label = b.getAttribute("aria-label");
    var done = function () {
      setToolIcon(b, "check", S.copied);
      setTimeout(function () { setToolIcon(b, name || "copy", label); }, 1500);
    };
    if (navigator.clipboard) { navigator.clipboard.writeText(text).then(done, function () { /* blocked */ }); }
  }

  // ---------- star rating: once a chat, only after a real answer ----------
  function hadRealAnswer() { return conv.some(function (t) { return t.role === "assistant" && t.real; }); }
  function canAsk() { return hadRealAnswer() && !chat.rated && !chat.asked && !log.querySelector("form.rating"); }
  function lastRealLogId() {
    for (var i = conv.length - 1; i >= 0; i--) { if (conv[i].real && conv[i].logId) { return conv[i].logId; } }
    return null;
  }
  function endChat(after) {
    if (!canAsk()) { after(); return; }
    pendingAfter = after;
    showRating(true);
  }
  function finishPending() { var after = pendingAfter; pendingAfter = null; if (after) { after(); } }
  function armIdle() {
    clearTimeout(idleTimer);
    if (canAsk()) { idleTimer = setTimeout(function () { if (panel.open && !sending && canAsk()) { showRating(false); } }, IDLE_MS); }
  }
  ["keydown", "pointerdown"].forEach(function (ev) {
    panel.addEventListener(ev, function () { if (hadRealAnswer()) { armIdle(); } });
  });

  function showRating(beforeLeaving) {
    var logId = lastRealLogId();
    if (!logId) { if (beforeLeaving) { finishPending(); } return; }
    clearTimeout(idleTimer);
    chat.asked = true;
    save();
    var li = addRow("msg msg--bot rating-card");
    if (beforeLeaving) { li.appendChild(el("p", "rating-title", S.rateTitle)); }
    var f = el("form", "rating");
    var fs = el("fieldset");
    fs.appendChild(el("legend", null, S.rate));
    var stars = el("div", "stars");
    for (var n = 1; n <= 5; n++) {
      var b = el("button", null, "★");
      b.type = "submit"; b.name = "rating"; b.value = String(n);
      b.setAttribute("aria-label", S.star.replace("{n}", n));
      stars.appendChild(b);
    }
    fs.appendChild(stars);
    f.appendChild(fs);
    if (beforeLeaving) {
      var skip = el("button", "link-button rating-skip", S.skip);
      skip.type = "button";
      skip.addEventListener("click", function () { li.remove(); finishPending(); });
      f.appendChild(skip);
    }
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      var btn = e.submitter;
      if (!btn || !btn.value) { return; }
      var value = Number(btn.value);
      var buttons = f.querySelectorAll("button");
      buttons.forEach(function (x) { x.disabled = true; });
      postJSON(T.helped, { log_id: logId, rating: value }).then(function () {
        chat.rated = true;
        save();
        var done = el("p", "msg-note rating-done");
        done.setAttribute("role", "status");
        var shown = el("span", "stars-static", "★★★★★".slice(0, value) + "☆☆☆☆☆".slice(value));
        shown.setAttribute("aria-label", S.star.replace("{n}", value));
        done.appendChild(shown);
        done.appendChild(document.createTextNode(" " + S.thanks));
        f.replaceWith(done);
        placeActions();
        if (pendingAfter) { setTimeout(finishPending, 900); }
      }).catch(function () { buttons.forEach(function (x) { x.disabled = false; }); });
    });
    li.appendChild(f);
    scrollDown();
  }

  // ---------- "Send to staff": the AI drafts the request, the student checks it ----------
  function historyForServer() {
    return conv.filter(function (t) { return t.kind !== "ticket" && t.kind !== "rewrite"; })
      .map(function (t) { return { role: t.role, text: t.text || (t.hadImage ? "[" + S.screenshot + "]" : ""), codes: t.codes || [] }; });
  }
  function showEscalate() {
    var existing = log.querySelector(".escalate-card");
    if (existing) { existing.scrollIntoView({ block: "nearest" }); return; }
    var li = addRow("msg msg--bot escalate-card");
    li.appendChild(el("p", "rating-title", S.escTitle));
    var wait = el("p", "msg-note", S.drafting);
    li.appendChild(wait);
    scrollDown();
    postJSON(T.draft, { history: historyForServer() }).then(function (d) { wait.remove(); buildForm(d); })
      .catch(function () { wait.remove(); buildForm({ summary: "", category: "Study Affairs", priority: "normal" }); });

    function buildForm(draft) {
      li.appendChild(el("p", "msg-note", T.userName ? S.escNoteUser : S.escNote));
      var f = el("form", "escalate");
      function label(forId, text) { var l = el("label", null, text); l.htmlFor = forId; f.appendChild(l); }
      function errorFor(id) { var p = el("p", "field-error"); p.hidden = true; p.id = id + "-err"; f.appendChild(p); return p; }
      label("esc-summary", S.summary);
      var summary = el("textarea"); summary.id = "esc-summary"; summary.rows = 3; summary.maxLength = 300;
      summary.value = draft.summary || "";
      f.appendChild(summary);
      var row = el("div", "escalate-row");
      function select(id, text, options, value) {
        var wrap = el("div");
        var l = el("label", null, text); l.htmlFor = id;
        var s = el("select"); s.id = id;
        Object.keys(options).forEach(function (k) {
          var o = el("option", null, options[k]); o.value = k; if (k === value) { o.selected = true; } s.appendChild(o);
        });
        wrap.appendChild(l); wrap.appendChild(s); row.appendChild(wrap);
        return s;
      }
      var category = select("esc-category", S.category, S.cats, draft.category);
      var priority = select("esc-priority", S.priority, S.prio, draft.priority);
      f.appendChild(row);
      function field(name, text, type, auto) {
        var id = "esc-" + name;
        label(id, text);
        var inp = el("input"); inp.id = id; inp.name = name; inp.type = type; inp.required = true;
        inp.autocomplete = auto; inp.maxLength = name === "email" ? 200 : 100;
        f.appendChild(inp);
        errorFor(id);
        return inp;
      }
      var nameIn = field("name", S.name, "text", "name");
      nameIn.value = T.userName || "";
      // Logged in: the reply comes to My requests, so no email is asked for.
      var emailIn = T.userName ? { value: T.userEmail || "", setAttribute: function () {} } : field("email", S.email, "email", "email");
      var buttons = el("div", "msg-actions");
      var sendBtn = el("button", null, S.send); sendBtn.type = "submit";
      var cancel = el("button", "secondary", S.cancel); cancel.type = "button";
      cancel.addEventListener("click", function () { li.remove(); placeActions(); });
      buttons.appendChild(sendBtn); buttons.appendChild(cancel);
      f.appendChild(buttons);
      f.addEventListener("submit", function (e) {
        e.preventDefault();
        sendBtn.disabled = true;
        f.querySelectorAll(".field-error").forEach(function (p) { p.hidden = true; });
        postJSON(T.escalate, {
          name: nameIn.value, email: emailIn.value, summary: summary.value, category: category.value,
          priority: priority.value, log_id: lastRealLogId() || "", history: historyForServer()
        }).then(function (data) {
          var ok = el("li", "msg msg--bot msg--ok");
          ok.setAttribute("role", "status");
          ok.appendChild(el("p", null, data.message));
          if (data.url) { var a = el("a", "see-all", data.link || ""); a.href = data.url; ok.appendChild(a); }
          li.replaceWith(ok);
          conv.push({ role: "assistant", text: data.message, kind: "ticket" });
          save();
          placeActions();
          scrollDown();
        }).catch(function (err) {
          sendBtn.disabled = false;
          var errors = (err && err.errors) || {};
          [["name", nameIn], ["email", emailIn]].forEach(function (pair) {
            if (errors[pair[0]]) {
              var p = document.getElementById("esc-" + pair[0] + "-err");
              p.textContent = errors[pair[0]]; p.hidden = false;
              pair[1].setAttribute("aria-invalid", "true");
              pair[1].setAttribute("aria-describedby", p.id);
            }
          });
          if (!errors.name && !errors.email) { alertRow((err && err.error) || S.network); }
        });
      });
      li.appendChild(f);
      summary.focus();
      scrollDown();
    }
  }
  function alertRow(text) {
    var li = addRow("msg msg--bot msg--warn");
    li.appendChild(el("p", null, text));
  }

  // ---------- networking ----------
  function postJSON(url, payload) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": T.csrf, "Accept": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify(payload)
    }).then(function (r) {
      return r.json().then(function (data) { if (!r.ok) { throw data; } return data; });
    });
  }
  // POST and read JSON lines as they arrive.
  function streamJSON(url, payload, handle) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": T.csrf, "Accept": "application/x-ndjson" },
      credentials: "same-origin",
      body: JSON.stringify(payload)
    }).then(function (r) {
      if (!r.ok) { return r.json().then(function (d) { throw d; }); }
      if (!r.body || !r.body.getReader) {
        return r.text().then(function (all) { all.split("\n").forEach(function (l) { if (l.trim()) { handle(JSON.parse(l)); } }); });
      }
      var reader = r.body.getReader();
      var decoder = new TextDecoder();
      var buffer = "";
      function pump() {
        return reader.read().then(function (res) {
          buffer += decoder.decode(res.value || new Uint8Array(), { stream: !res.done });
          var lines = buffer.split("\n");
          buffer = lines.pop();
          lines.forEach(function (l) { if (l.trim()) { handle(JSON.parse(l)); } });
          if (res.done) { if (buffer.trim()) { handle(JSON.parse(buffer)); } return; }
          return pump();
        });
      }
      return pump();
    });
  }

  function typingRow() {
    var li = addRow("msg msg--bot msg--typing");
    var dots = el("span", "typing"); dots.setAttribute("aria-label", S.thinking);
    dots.appendChild(el("i")); dots.appendChild(el("i")); dots.appendChild(el("i"));
    li.appendChild(dots);
    var status = el("span", "typing-status");
    li.appendChild(status);
    li.setStatus = function (text) { status.textContent = text; scrollDown(); };
    return li;
  }

  // A streamed bubble: text grows as events arrive; finished, it is redrawn with cards and tools.
  function streamInto(url, payload, turn, onDone) {
    var typing = typingRow();
    var li = null, textBox = null;
    function ensureBubble() {
      if (li) { return; }
      typing.remove();
      li = addRow("msg msg--bot");
      textBox = el("div", "msg-text");
      li.appendChild(textBox);
    }
    function handle(ev) {
      if (ev.type === "status") {
        typing.setStatus(ev.status === "web" ? S.statusWeb : S.statusCourses);
        if (ev.status === "courses" && !typing.querySelector(".skeleton-cards")) {
          var sk = el("div", "skeleton-cards");
          sk.setAttribute("aria-hidden", "true");
          for (var i = 0; i < 2; i++) { sk.appendChild(el("span", "skeleton skeleton-tall")); }
          typing.appendChild(sk);
          scrollDown();
        }
      } else if (ev.type === "delta") {
        ensureBubble();
        turn.text += ev.text;
        renderText(textBox, turn.text);
        scrollDown();
      } else if (ev.type === "reset") {
        turn.text = "";
        if (li) { li.remove(); li = null; textBox = null; typing = typingRow(); }
      } else if (ev.type === "courses") {
        turn.cards = ev.courses; turn.seeAll = ev.see_all; turn.total = ev.total;
      } else if (ev.type === "sources") {
        turn.sources = ev.sources;
      } else if (ev.type === "links") {
        turn.links = ev.links;
      } else if (ev.type === "safety") {
        turn.contacts = ev.contacts;
      } else if (ev.type === "done") {
        ["kind", "real", "codes", "confidence", "urgent"].forEach(function (k) { if (k in ev) { turn[k] = ev[k]; } });
        if (ev.log_id) { turn.logId = ev.log_id; }
        if (!turn.text) { turn.text = ev.text || ""; }
      } else if (ev.type === "error") {
        throw ev;
      }
    }
    return streamJSON(url, payload, handle).then(function () {
      if (li) { li.remove(); }
      typing.remove();
      botMessage(turn);
      conv.push(turn);
      save();
      onDone();
    }).catch(function (err) {
      typing.remove();
      if (li && turn.text) {
        conv.push(turn); save();
      } else {
        if (li) { li.remove(); }
        var warn = addRow("msg msg--bot msg--warn");
        warn.appendChild(el("p", null, (err && err.error) ? err.error : S.network));
        var row = el("div", "msg-actions");
        var staff = el("a", "button", S.sendStaff);
        staff.href = form.querySelector(".staff-link").href;
        row.appendChild(staff);
        warn.appendChild(row);
      }
    });
  }

  function beforeSend() {
    sending = true;
    clearTimeout(idleTimer);
    stopSpeaking();
    starters(false);
    log.querySelectorAll(".msg-actions.latest").forEach(function (a) { a.remove(); });
    log.querySelectorAll("li.rating-card").forEach(function (li) { if (li.querySelector("form.rating")) { li.remove(); } });
    pendingAfter = null;
  }
  function afterSend() {
    sending = false;
    sendBtn.disabled = false;
    input.focus();
    scrollDown();
  }
  var sendBtn = form.querySelector("button[type=submit]");

  function send(text) {
    text = (text || "").trim();
    var image = pendingImage;
    if ((!text && !image) || sending) { input.focus(); return; }
    beforeSend();
    var history = historyForServer();
    var userTurn = { role: "user", text: text };
    if (image) { userTurn.hadImage = true; userTurn.fileName = image.kind === "pdf" ? image.name : ""; }
    userMessage(image ? { text: text, image: image.url, fileName: userTurn.fileName } : userTurn);
    conv.push(userTurn);
    save();
    input.value = "";
    autosize();
    clearImage();
    sendBtn.disabled = true;
    var payload = { message: text, history: history };
    if (image) { payload.image = { data: image.data }; }
    streamInto(T.stream, payload, { role: "assistant", text: "" }, function () { placeActions(); armIdle(); })
      .then(afterSend);
  }

  function rewriteTurn(turn, mode) {
    if (sending) { return; }
    beforeSend();
    var next = { role: "assistant", text: "", kind: "rewrite", real: turn.real, logId: turn.logId };
    streamInto(T.rewrite, { text: turn.text, mode: mode }, next, function () { placeActions(); armIdle(); })
      .then(afterSend);
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    send(input.value);
  });

  function newChat(silent) {
    clearTimeout(idleTimer);
    stopSpeaking();
    chat = { id: newId(), title: "", updated: 0, turns: [], rated: false, asked: false };
    conv = chat.turns;
    store(sessionStorage, CURRENT_KEY, chat.id);
    pendingAfter = null;
    postJSON(T.reset, {}).catch(function () { /* nothing kept on the server for the panel anyway */ });
    clearLog();
    starters(true);
    input.value = "";
    autosize();
    if (silent !== true) { input.focus(); }
  }

  // ---------- attachments: a screenshot (shrunk in the browser) or a PDF; sent to the AI, never stored ----------
  var attachBtn = document.getElementById("attach-btn");
  var attachFile = document.getElementById("attach-file");
  var preview = document.getElementById("attach-preview");
  var previewImg = document.getElementById("attach-img");
  var previewPdf = document.getElementById("attach-pdf");
  var MAX_PDF = 5 * 1024 * 1024;
  attachBtn.addEventListener("click", function () { attachFile.click(); });
  attachFile.addEventListener("cancel", function (e) { e.stopPropagation(); input.focus(); });
  document.getElementById("attach-remove").addEventListener("click", function () { clearImage(); input.focus(); });
  function showPreview(att) {
    pendingImage = att;
    previewImg.hidden = att.kind !== "image";
    previewPdf.hidden = att.kind !== "pdf";
    if (att.kind === "image") { previewImg.src = att.url; } else { previewPdf.textContent = att.name; }
    preview.hidden = false;
    input.required = false;
    input.focus();
  }
  attachFile.addEventListener("change", function () {
    var file = attachFile.files && attachFile.files[0];
    attachFile.value = "";
    if (!file) { input.focus(); return; }
    var isPdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name);
    if (!isPdf && !/^image\/(png|jpeg|webp)$/.test(file.type)) { alertRow(S.imageError); return; }
    var reader = new FileReader();
    reader.onerror = function () { alertRow(S.imageError); };
    if (isPdf) {
      if (file.size > MAX_PDF) { alertRow(S.imageSize); return; }
      reader.onload = function () {
        showPreview({ kind: "pdf", name: file.name, data: String(reader.result).split(",")[1] });
      };
      reader.readAsDataURL(file);
      return;
    }
    if (file.size > 15 * 1024 * 1024) { alertRow(S.imageSize); return; }
    var img = new Image();
    reader.onload = function () { img.src = reader.result; };   // a data: URL (the CSP allows data: images)
    img.onload = function () {
      var scale = Math.min(1, 1600 / Math.max(img.width, img.height));
      var canvas = document.createElement("canvas");
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
      var dataUrl = canvas.toDataURL("image/jpeg", 0.85);
      if (dataUrl.length > 1.9e6) { alertRow(S.imageSize); return; }
      showPreview({ kind: "image", data: dataUrl.split(",")[1], url: dataUrl, name: file.name });
    };
    img.onerror = function () { alertRow(S.imageError); };
    reader.readAsDataURL(file);
  });
  function clearImage() {
    pendingImage = null;
    preview.hidden = true;
    previewImg.removeAttribute("src");
    previewPdf.textContent = "";
    input.required = true;
  }

  // ---------- voice input (Web Speech API), in the app's language ----------
  var Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  var micBtn = document.getElementById("mic-btn");
  if (Recognition && micBtn) {
    micBtn.hidden = false;
    var rec = null;
    micBtn.addEventListener("click", function () {
      if (rec) { rec.stop(); return; }
      rec = new Recognition();
      rec.lang = T.lang === "fi" ? "fi-FI" : "en-GB";
      rec.interimResults = true;
      var before = input.value ? input.value.replace(/\s*$/, " ") : "";
      micBtn.setAttribute("aria-pressed", "true");
      micBtn.setAttribute("aria-label", S.micStop);
      input.placeholder = S.listening;
      rec.onresult = function (e) {
        var said = "";
        for (var i = 0; i < e.results.length; i++) { said += e.results[i][0].transcript; }
        input.value = before + said;
        autosize();
      };
      rec.onend = rec.onerror = function () {
        rec = null;
        micBtn.setAttribute("aria-pressed", "false");
        micBtn.setAttribute("aria-label", S.mic);
        input.placeholder = input.getAttribute("data-placeholder") || input.placeholder;
        input.focus();
      };
      input.setAttribute("data-placeholder", input.placeholder);
      rec.start();
    });
  }

  // Enter sends, Shift+Enter makes a new line; the box grows with the text (no scrollbar of its own).
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
  });
  function autosize() { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 160) + "px"; }
  input.addEventListener("input", autosize);

  restore(true);
  registerWorker();

  function registerWorker() {
    if ("serviceWorker" in navigator && location.protocol !== "file:") {
      window.addEventListener("load", function () { navigator.serviceWorker.register("/sw.js").catch(function () {}); });
    }
  }
})();
