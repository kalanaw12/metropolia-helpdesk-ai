// Starts Swagger UI for /api/v1/docs. Kept out of the HTML so the page needs no inline script.
(function () {
  "use strict";
  var el = document.getElementById("swagger-ui-container");
  window.ui = SwaggerUIBundle({ url: el.dataset.specUrl, dom_id: "#swagger-ui-container" });
})();
