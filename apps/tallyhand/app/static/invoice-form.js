// Invoice editor: add/remove line rows, fill lines from catalog items, and ask the
// server for updated totals. All arithmetic happens server-side.
(function () {
  const form = document.getElementById("invoice-form");
  if (!form) return;

  const body = document.getElementById("line-body");
  const template = document.getElementById("line-template");
  const totals = document.getElementById("totals");
  const shipDetails = form.querySelector("details.ship");
  const shipEnabled = document.getElementById("ship_to_enabled");

  let nextIndex = Array.from(body.querySelectorAll("tr.line")).reduce(
    (max, row) => Math.max(max, Number(row.dataset.index) + 1),
    0
  );

  function addLine() {
    const html = template.innerHTML.replaceAll("__INDEX__", String(nextIndex));
    nextIndex += 1;
    body.insertAdjacentHTML("beforeend", html);
    const row = body.lastElementChild;
    row.querySelector("input[name$='-description']").focus();
    return row;
  }

  let timer = null;
  let inflight = null;
  function scheduleRefresh() {
    clearTimeout(timer);
    timer = setTimeout(refreshTotals, 250);
  }

  async function refreshTotals() {
    if (inflight) inflight.abort();
    inflight = new AbortController();
    try {
      const resp = await fetch(form.dataset.previewUrl, {
        method: "POST",
        body: new FormData(form),
        signal: inflight.signal,
        credentials: "same-origin",
      });
      if (!resp.ok) return;
      totals.innerHTML = await resp.text();
      const data = totals.querySelector("script.line-amounts");
      if (data) {
        const amounts = JSON.parse(data.textContent);
        body.querySelectorAll("tr.line").forEach((row) => {
          const cell = row.querySelector("td.amount");
          if (cell) cell.textContent = amounts[row.dataset.index] || "$0.00";
        });
      }
    } catch (err) {
      if (err.name !== "AbortError") console.error(err);
    }
  }

  document.getElementById("add-line").addEventListener("click", () => {
    addLine();
    scheduleRefresh();
  });

  body.addEventListener("click", (event) => {
    const btn = event.target.closest(".remove-line");
    if (!btn) return;
    const rows = body.querySelectorAll("tr.line");
    const row = btn.closest("tr.line");
    if (rows.length === 1) {
      row.querySelectorAll("input").forEach((input) => {
        input.value = input.name.endsWith("-quantity") ? "1" : "";
      });
      row.querySelector("select").value = "";
    } else {
      row.remove();
    }
    scheduleRefresh();
  });

  body.addEventListener("change", (event) => {
    const picker = event.target.closest(".item-picker");
    if (!picker) return;
    const option = picker.selectedOptions[0];
    const row = picker.closest("tr.line");
    if (option && option.value) {
      row.querySelector("input[name$='-description']").value = option.dataset.description || "";
      row.querySelector("input[name$='-unit_price']").value = option.dataset.price || "";
    }
    scheduleRefresh();
  });

  form.addEventListener("input", scheduleRefresh);
  form.addEventListener("change", scheduleRefresh);

  if (shipDetails && shipEnabled) {
    shipDetails.addEventListener("toggle", () => {
      shipEnabled.value = shipDetails.open ? "1" : "";
    });
  }
})();
