// "Add Cash" ve "+" düğmeleri (DNT-80). Çağrının kaynağı: 1.4.07 Base/gotoCash@41-49, ExternalInterface.call("gotoBuy", false);
// Ruffle bunu window.gotoBuy olarak arar.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const js = fs.readFileSync(path.join(__dirname, "..", "..", "templates", "js", "oyun.js"), "utf8");
const html = fs.readFileSync(path.join(__dirname, "..", "..", "templates", "oyun.html"), "utf8");
const bas = js.indexOf("window.gotoBuy = function");
const son = js.indexOf("\n  };", bas) + 5;
assert.ok(bas > 0 && son > bas, "gotoBuy oyun.js'te bulunamadı");

test("Add Cash Hazine penceresini açar; açıkken ikinci çağrı hata vermez", () => {
  const pencere = {
    open: false, acilis: 0,
    showModal() { if (this.open) throw new Error("InvalidStateError"); this.open = true; this.acilis += 1; },
  };
  const document = { getElementById: (id) => (html.includes(`<dialog class="panel hazine-penceresi" id="${id}"`) ? pencere : null) };
  const window = {};
  vm.runInNewContext(js.slice(bas, son), { window, document });
  window.gotoBuy(false);
  window.gotoBuy(false);
  assert.strictEqual(pencere.acilis, 1);
});
