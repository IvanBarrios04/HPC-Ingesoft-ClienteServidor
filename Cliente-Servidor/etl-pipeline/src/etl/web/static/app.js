/* Portada: zona de arrastre, modo de limpieza y validación del JSON. Sin dependencias. */
(function () {
  const form = document.getElementById("upload-form");
  if (!form) return;

  const input = document.getElementById("file");
  const drop = document.getElementById("drop");
  const empty = document.getElementById("drop-empty");
  const chosen = document.getElementById("drop-chosen");
  const fileName = document.getElementById("file-name");
  const fileMeta = document.getElementById("file-meta");
  const fileTag = document.getElementById("file-tag");
  const hint = document.getElementById("file-hint");
  const submit = document.getElementById("submit");
  const allowed = (form.dataset.formats || "").split(",").filter(Boolean);

  const size = (b) => b < 1024 ? b + " B" : b < 1048576 ? (b / 1024).toFixed(1) + " KB" : (b / 1048576).toFixed(1) + " MB";
  const ext = (n) => { const i = n.lastIndexOf("."); return i < 0 ? "" : n.slice(i).toLowerCase(); };

  function showFile(file) {
    hint.textContent = "";
    if (!file) { empty.hidden = false; chosen.hidden = true; submit.disabled = true; return; }
    const e = ext(file.name);
    if (!allowed.includes(e)) {
      input.value = "";
      hint.textContent = "Ese formato no es compatible. Usa " + allowed.join(", ") + ".";
      showFile(null);
      return;
    }
    fileName.textContent = file.name;
    fileMeta.textContent = size(file.size);
    fileTag.textContent = e.slice(1).toUpperCase();
    empty.hidden = true; chosen.hidden = false; submit.disabled = false;
  }

  input.addEventListener("change", () => showFile(input.files[0]));
  ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (ev) => { ev.preventDefault(); drop.classList.add("is-over"); }));
  ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (ev) => { ev.preventDefault(); drop.classList.remove("is-over"); }));
  drop.addEventListener("drop", (ev) => {
    if (ev.dataTransfer.files.length) { input.files = ev.dataTransfer.files; showFile(input.files[0]); }
  });
  showFile(input.files[0]);

  // Modo de limpieza
  const cfg = document.getElementById("cfg");
  const notes = { auto: document.getElementById("note-auto"), custom: document.getElementById("note-custom") };
  function setMode() {
    const mode = form.elements.mode.value;
    cfg.hidden = mode !== "custom";
    notes.auto.hidden = mode !== "auto";
    notes.custom.hidden = mode !== "custom";
  }
  form.querySelectorAll('input[name="mode"]').forEach((r) => r.addEventListener("change", setMode));
  setMode();

  // JSON de filtros: revisa mientras escribes
  const area = document.getElementById("config");
  const status = document.getElementById("config-status");
  function checkJson() {
    try {
      const data = JSON.parse(area.value);
      const steps = Array.isArray(data) ? data : data && data.filters;
      if (!Array.isArray(steps) || !steps.length) throw new Error("Debe ser una lista de filtros.");
      status.textContent = "JSON válido: " + steps.length + (steps.length === 1 ? " filtro." : " filtros.");
      status.dataset.state = "ok";
    } catch (err) {
      status.textContent = "JSON no válido: " + err.message;
      status.dataset.state = "error";
    }
  }
  area.addEventListener("input", checkJson);
  document.getElementById("reset-example").addEventListener("click", () => {
    area.value = area.dataset.example; checkJson();
  });
  checkJson();

  // Envío: evita dobles clics y avisa que está trabajando
  let busy = false;
  form.addEventListener("submit", (ev) => {
    if (busy) { ev.preventDefault(); return; }
    busy = true;
    submit.textContent = "Limpiando…";
    submit.setAttribute("aria-busy", "true");
  });
  window.addEventListener("pageshow", () => { busy = false; submit.textContent = "Limpiar archivo"; submit.removeAttribute("aria-busy"); });
})();
