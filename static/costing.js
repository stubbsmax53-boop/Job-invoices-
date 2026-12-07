(function () {
  function num(value) {
    var n = parseFloat(String(value || "").replace(/[$,]/g, ""));
    return isFinite(n) ? n : 0;
  }

  function money(n) {
    return "$" + n.toFixed(2);
  }

  function recalc(form) {
    var sub = 0;
    form.querySelectorAll(".material-row").forEach(function (row) {
      var desc = row.querySelector('[name="material_description"]');
      var qtyInput = row.querySelector('[name="material_qty"]');
      var costInput = row.querySelector('[name="material_unit_cost"]');
      var qty = qtyInput ? num(qtyInput.value) : 0;
      var cost = costInput ? num(costInput.value) : 0;
      var line = Math.round(qty * cost * 100) / 100;
      var out = row.querySelector(".line-total");
      var named = desc && desc.value.trim();
      if (out) out.textContent = named ? money(line) : "—";
      if (named) sub += line;
    });
    var modeInput = form.querySelector('input[name="labor_mode"]:checked');
    var mode = modeInput ? modeInput.value : "flat";
    var hoursInput = form.querySelector('[name="hours"]');
    var rateInput = form.querySelector('[name="labor_rate"]');
    var priceInput = form.querySelector('[name="amount"]');
    var labor = mode === "hourly"
      ? num(hoursInput && hoursInput.value) * num(rateInput && rateInput.value)
      : num(priceInput && priceInput.value);
    var taxInput = form.querySelector('[name="tax_percent"]');
    var pct = num(taxInput && taxInput.value);
    var tax = (sub + labor) * pct / 100;
    var grand = sub + labor + tax;
    function set(name, text) {
      var el = form.querySelector('[data-total="' + name + '"]');
      if (el) el.textContent = text;
    }
    set("materials", money(sub));
    set("labor", money(labor));
    set("tax", money(tax));
    set("grand", money(grand));
  }

  document.querySelectorAll("form.costing-form").forEach(function (form) {
    form.addEventListener("input", function () { recalc(form); });
    form.addEventListener("change", function () { recalc(form); });
    recalc(form);
  });
})();
