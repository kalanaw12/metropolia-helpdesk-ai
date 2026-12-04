// Small progressive enhancements. Every page works without this file.
(function () {
  "use strict";

  // "Copy link" buttons: <button data-copy="input-id">
  document.querySelectorAll("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var input = document.getElementById(btn.dataset.copy);
      var status = document.querySelector("[data-copy-status]");
      input.select();
      var done = function (msg) { if (status) { status.textContent = msg; } };
      if (navigator.clipboard) {
        navigator.clipboard.writeText(input.value).then(
          function () { done(btn.dataset.copied); },
          function () { done(btn.dataset.fallback); }
        );
      } else {
        done(btn.dataset.fallback);
      }
    });
  });
})();
