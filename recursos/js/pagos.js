(function () {
  "use strict";

  const form = document.querySelector("[data-hybrid-checkout]");
  if (!form) return;

  const manualMethods = new Set(["zelle", "binance", "pago_movil", "transferencia", "ubii"]);
  const modalityInputs = form.querySelectorAll('input[name="modalidad"]');
  const methodInputs = form.querySelectorAll('input[name="metodo"]');
  const manualBlock = form.querySelector("[data-manual-fields]");
  const instructionPanels = form.querySelectorAll("[data-method-instructions]");
  const amountDisplay = document.querySelector("[data-active-amount]");
  const vesDisplay = document.querySelector("[data-active-ves]");
  const submitLabel = form.querySelector("[data-submit-label]");

  const refInput = form.querySelector('input[name="referencia_externa"]');
  const holderInput = form.querySelector('input[name="titular_origen"]');
  const fileInput = form.querySelector('input[name="comprobante"]');
  const MAX_COMPROBANTE_BYTES = 10 * 1024 * 1024;

  function clearReceiptError() {
    const prev = form.querySelector("[data-upload-error]");
    if (prev) prev.remove();
  }

  function validateReceiptFile() {
    if (!fileInput || !fileInput.files || !fileInput.files.length) return true;
    clearReceiptError();
    const file = fileInput.files[0];
    if (file.size > MAX_COMPROBANTE_BYTES) {
      const sizeMb = (file.size / (1024 * 1024)).toFixed(1);
      const err = document.createElement("p");
      err.className = "pay-field-error";
      err.setAttribute("role", "alert");
      err.dataset.uploadError = "true";
      err.textContent = `El comprobante «${file.name}» pesa ${sizeMb} MB y supera el máximo permitido de 10 MB. Comprímelo o sube una imagen/PDF más ligero.`;
      fileInput.value = "";
      fileInput.closest(".pay-field")?.append(err);
      fileInput.focus();
      return false;
    }
    return true;
  }

  if (fileInput) {
    fileInput.addEventListener("change", validateReceiptFile);
  }
  form.addEventListener("submit", (event) => {
    if (!validateReceiptFile()) {
      event.preventDefault();
    }
  });

  function syncCards(inputs) {
    inputs.forEach((input) => {
      const card = input.closest(".pay-choice-card");
      if (card) {
        card.classList.toggle("is-selected", input.checked);
      }
    });
  }

  function updateView() {
    syncCards(modalityInputs);
    syncCards(methodInputs);

    const selectedModality = form.querySelector('input[name="modalidad"]:checked');
    const selectedMethod = form.querySelector('input[name="metodo"]:checked');

    if (selectedModality && amountDisplay) {
      const usd = selectedModality.dataset.usd || "";
      const ves = selectedModality.dataset.ves || "";
      if (usd) amountDisplay.textContent = "$" + usd + " USD";
      if (vesDisplay) {
        vesDisplay.textContent = ves ? "Ref. local aprox.: Bs. " + ves : "Pago calculado en USD";
      }
    }

    const methodVal = selectedMethod ? selectedMethod.value : "";
    const isManual = manualMethods.has(methodVal);

    if (manualBlock) {
      manualBlock.hidden = !isManual;
    }
    if (refInput) refInput.required = isManual;
    if (holderInput) holderInput.required = isManual;

    instructionPanels.forEach((panel) => {
      panel.hidden = panel.dataset.methodInstructions !== methodVal;
    });

    if (submitLabel) {
      if (methodVal === "stripe") {
        submitLabel.textContent = "Pagar ahora con Stripe";
      } else if (methodVal === "paypal") {
        submitLabel.textContent = "Continuar a PayPal";
      } else {
        submitLabel.textContent = "Reportar pago y enviar comprobante";
      }
    }
  }

  modalityInputs.forEach((el) => el.addEventListener("change", updateView));
  methodInputs.forEach((el) => el.addEventListener("change", updateView));
  updateView();
})();
