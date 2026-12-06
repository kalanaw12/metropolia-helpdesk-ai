// Helpdesk AI: greeting, chat panel, copy buttons, service worker.
// Every page works without this file: the chat button is a link to the full-page chat.
(function () {
  "use strict";
  var doc = document.documentElement;
  doc.classList.add("js");
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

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

  // While someone types in a form field the chat button steps aside, so it never covers what they write.
  document.addEventListener("focusin", function (e) {
    if (e.target.matches("main input:not([type=checkbox]):not([type=radio]), main textarea, main select")) {
      fab.classList.add("is-hidden");
    }
  });
  document.addEventListener("focusout", function () { fab.classList.remove("is-hidden"); });

  // ---------- chat panel ----------
  function scrollDown() { body.scrollTop = body.scrollHeight; }
  function open(e) {
    if (e) { e.preventDefault(); }
    opener = e && e.currentTarget ? e.currentTarget : fab;
    panel.showModal();
    fab.setAttribute("aria-expanded", "true");
    scrollDown();
    setTimeout(function () { input.focus(); }, 50);
  }
  function close() { panel.close(); }
  panel.addEventListener("close", function () {
    fab.setAttribute("aria-expanded", "false");
    if (opener) { opener.focus(); }
  });
  fab.setAttribute("aria-expanded", "false");
  fab.addEventListener("click", open);
  document.querySelectorAll("[data-open-chat]").forEach(function (el) { el.addEventListener("click", open); });
  panel.querySelector("[data-close-chat]").addEventListener("click", close);
  // A tap on the dimmed backdrop (desktop) closes the panel.
  panel.addEventListener("click", function (e) { if (e.target === panel) { close(); } });

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text) { node.textContent = text; }
    return node;
  }
  function addMessage(role, parts) {
    var li = el("li", "msg msg--" + role);
    parts.forEach(function (p) { if (p) { li.appendChild(p); } });
    log.appendChild(li);
    scrollDown();
    return li;
  }

  function renderReply(data) {
    var parts = [];
    var warn = data.source !== "gemini";
    if (data.intro) { parts.push(el("p", null, data.intro)); }
    if (data.answer) { parts.push(el("p", null, data.answer)); }
    if (data.source === "faq") { parts.push(el("p", "msg-note", T.tSample)); }
    if (data.answer) {
      var meta = el("div", "msg-meta");
      meta.appendChild(el("span", "tag", T.tCategory + ": " + data.category_label));
      if (data.source === "gemini") {
        meta.appendChild(el("span", "badge badge-" + data.confidence, data.confidence_label));
      }
      parts.push(meta);
    }
    var actions = el("div", "msg-actions");
    if (data.answer) {
      var helped = el("button", "secondary", T.tHelped);
      helped.type = "button";
      helped.addEventListener("click", function () { markHelped(data.log_id, helped); });
      actions.appendChild(helped);
    }
    var send = el("a", "button" + (data.answer ? " secondary" : ""), data.answer ? T.tSend : T.tStaff);
    send.href = data.request_url;
    actions.appendChild(send);
    parts.push(actions);
    var li = addMessage("bot", parts);
    if (warn) { li.classList.add("msg--warn"); }
  }

  function markHelped(logId, button) {
    button.disabled = true;
    post(T.helped, { log_id: logId }).then(function () {
      var note = el("p", "msg-note", T.tThanks);
      note.setAttribute("role", "status");
      button.replaceWith(note);
    }).catch(function () { button.disabled = false; });
  }

  function post(url, payload) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": T.csrf, "Accept": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify(payload)
    }).then(function (r) {
      return r.json().then(function (data) { if (!r.ok) { throw data; } return data; });
    });
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var text = input.value.trim();
    if (!text) { input.focus(); return; }
    addMessage("user", [el("p", null, text)]);
    input.value = "";
    autosize();
    var typing = addMessage("bot", [(function () {
      var span = el("span", "typing"); span.setAttribute("aria-label", T.tThinking);
      span.appendChild(el("i")); span.appendChild(el("i")); span.appendChild(el("i"));
      return span;
    })()]);
    var sendBtn = form.querySelector("button[type=submit]");
    sendBtn.disabled = true;
    post(T.endpoint, { message: text }).then(function (data) {
      typing.remove();
      renderReply(data);
    }).catch(function (err) {
      typing.remove();
      var msg = (err && err.error) ? err.error : T.tNetwork;
      var link = el("a", "button", T.tStaff);
      link.href = form.querySelector(".staff-link").href;
      var actions = el("div", "msg-actions"); actions.appendChild(link);
      addMessage("bot", [el("p", null, msg), actions]).classList.add("msg--warn");
    }).then(function () { sendBtn.disabled = false; input.focus(); });
  });

  // Enter sends, Shift+Enter makes a new line; the box grows with the text.
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
  });
  function autosize() { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 140) + "px"; }
  input.addEventListener("input", autosize);

  // Server-rendered "This helped" buttons (earlier turns) use the same JSON call.
  log.querySelectorAll("button[data-helped]").forEach(function (b) {
    b.addEventListener("click", function (e) { e.preventDefault(); markHelped(b.dataset.helped, b); });
  });

  registerWorker();

  function registerWorker() {
    if ("serviceWorker" in navigator && location.protocol !== "file:") {
      window.addEventListener("load", function () { navigator.serviceWorker.register("/sw.js").catch(function () {}); });
    }
  }
})();
