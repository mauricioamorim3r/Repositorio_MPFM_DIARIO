/* Local preview loader.
   The compiled design-system bundle (_ds_bundle.js) is generated for consuming
   projects. Inside this project the bundle may not exist yet, so this loader
   transpiles the component sources in the browser and exposes the same
   namespace. It defers to the real bundle whenever one is present. */
(function () {
  var self = document.currentScript;
  var base = (self && self.getAttribute("data-base")) || "./";

  if (window.Babel && Babel.registerPreset && !Babel.availablePresets["react-classic"]) {
    Babel.registerPreset("react-classic", {
      presets: [[Babel.availablePresets.react, { runtime: "classic" }]]
    });
  }

  var FILES = [
    "components/core/Button.jsx",
    "components/core/IconButton.jsx",
    "components/core/Badge.jsx",
    "components/core/Card.jsx",
    "components/forms/Field.jsx",
    "components/forms/Input.jsx",
    "components/forms/Select.jsx",
    "components/forms/Checkbox.jsx",
    "components/forms/Switch.jsx",
    "components/data/Table.jsx",
    "components/data/KpiCard.jsx",
    "components/data/ProgressBar.jsx",
    "components/data/Chart.jsx",
    "components/feedback/Alert.jsx",
    "components/feedback/Dialog.jsx",
    "components/navigation/Navbar.jsx",
    "components/navigation/Tabs.jsx",
    "components/navigation/Sidebar.jsx"
  ];

  function existingBundle() {
    for (var k in window) {
      try {
        var v = window[k];
        if (v && typeof v === "object" && v.Button && v.Card && v.Table) return v;
      } catch (e) {}
    }
    return null;
  }

  window.dsReady = (async function () {
    var found = existingBundle();
    if (found) return found;

    var names = [];
    var sources = await Promise.all(
      FILES.map(function (p) { return fetch(base + p).then(function (r) { return r.text(); }); })
    );

    /* Each source is wrapped in its own IIFE so module-level constants with the
       same name (TONES, PAD…) do not collide, then registered on the namespace.
       Previously-registered components are injected as locals so siblings that
       import each other keep working. */
    var body = "var __ns = {};\n";
    sources.forEach(function (src, i) {
      var name = FILES[i].split("/").pop().replace(".jsx", "");
      var prelude = names.map(function (n) { return "var " + n + " = __ns." + n + ";"; }).join(" ");
      var clean = src
        .replace(/^\s*import[^;]+;\s*$/gm, "")
        .replace(/export\s+function/g, "function");
      body += "(function(){ " + prelude + "\n" + clean + "\n__ns." + name + " = " + name + "; })();\n";
      names.push(name);
    });

    var code = body + "return __ns;";
    var out = Babel.transform(code, { presets: [["react", { runtime: "classic" }]], parserOpts: { allowReturnOutsideFunction: true } }).code;
    var ns = new Function("React", out)(window.React);
    window.Nordkraft = ns;
    return ns;
  })();

  /* Run the page's app code ourselves. Babel standalone's automatic execution
     of text/babel scripts fails opaquely in sandboxed previews, so app code
     lives in <script type="text/ds-app"> and is compiled and run here. */
  function runApps() {
    var nodes = document.querySelectorAll('script[type="text/ds-app"]');
    window.dsReady.then(function (ns) {
      for (var i = 0; i < nodes.length; i++) {
        var out = Babel.transform(nodes[i].textContent, {
          presets: [["react", { runtime: "classic" }]]
        }).code;
        new Function("NS", "React", "ReactDOM", out)(ns, window.React, window.ReactDOM);
      }
    }).catch(function (e) { console.error("[nordkraft] app failed:", e); });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", runApps);
  } else {
    runApps();
  }
})();
