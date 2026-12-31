(() => {
    const builder = document.querySelector("[data-budget-builder]");
    const catalogDataEl = document.getElementById("catalogo-cotizable-data");
    if (!builder || !catalogDataEl) return;

    let catalog = { productos: [], servicios: [] };
    try {
        catalog = JSON.parse(catalogDataEl.textContent || "{}");
    } catch {
        return;
    }

    const catalogById = new Map();
    [...(catalog.productos || []), ...(catalog.servicios || [])].forEach((entry) => {
        catalogById.set(entry.id, entry);
    });

    const COSTO_MATERIAL = { completo: 0, parcial: 90, desde_cero: 180 };
    const COSTO_POR_BLOQUE = { completo: 25, parcial: 45, desde_cero: 65 };
    const FACTOR_COMPLEJIDAD = { estandar: 1.0, intermedia: 1.2, avanzada: 1.45 };
    const FACTOR_MODELO = { llave_en_mano: 1.0, por_fases: 1.05, retainer: 0.92, mvp: 0.9 };
    const ANTICIPO_PCT = {
        llave_en_mano: { pct: 0.5, label: "Anticipo sugerido (50%)" },
        por_fases: { pct: 0.35, label: "Anticipo sugerido (35% fase 1)" },
        retainer: { pct: 1.0, label: "Cuota mensual inicial" },
        mvp: { pct: 0.5, label: "Anticipo sugerido MVP (50%)" },
    };
    const URGENCIA_PCT = { normal: 0, prioritaria: 0.15, express: 0.3 };

    const selectionInput = builder.querySelector("[data-budget-selection-input]");
    const summaryItemsEl = builder.querySelector("[data-budget-summary-items]");
    const modelSelect = builder.querySelector('select[name="modelo_negocio"]');
    const materialSelect = builder.querySelector('select[name="estado_material"]');
    const complexitySelect = builder.querySelector('select[name="complejidad"]');
    const urgencySelect = builder.querySelector('select[name="urgencia"]');
    const contentChecks = [...builder.querySelectorAll('input[name="contenido_requerido"]')];

    const productsEl = builder.querySelector("[data-b-products]");
    const servicesEl = builder.querySelector("[data-b-services]");
    const contentEl = builder.querySelector("[data-b-content]");
    const laborBaseEl = builder.querySelector("[data-b-labor-base]");
    const urgencyRowEl = builder.querySelector("[data-b-urgency-row]");
    const urgencyEl = builder.querySelector("[data-b-urgency]");
    const laborTotalEl = builder.querySelector("[data-b-labor-total]");
    const grandEl = builder.querySelector("[data-b-grand]");
    const depositLabelEl = builder.querySelector("[data-b-deposit-label]");
    const depositEl = builder.querySelector("[data-b-deposit]");

    const quantities = new Map();
    const productSelect = builder.querySelector('select[name="producto"]');
    let ignoreCartEvent = false;

    function roundUsd(value) {
        return Math.round((Number(value) || 0) * 100) / 100;
    }

    function fmtUsd(value) {
        return `$${roundUsd(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    }

    function hydrateFromCart() {
        quantities.clear();
        const cartApi = window.MauricioStudioCart;
        const items = cartApi ? cartApi.getItems() : [];
        items.forEach((item) => {
            if (catalogById.has(item.id)) {
                quantities.set(item.id, Math.max(1, Math.min(20, item.quantity)));
            }
        });
        if (cartApi && modelSelect) {
            const savedModel = cartApi.getBusinessModel();
            if (savedModel) modelSelect.value = savedModel;
        }
    }

    function hydrateFromHiddenInput() {
        if (!selectionInput || !selectionInput.value.trim()) return;
        try {
            const parsed = JSON.parse(selectionInput.value);
            if (!Array.isArray(parsed) || !parsed.length) return;
            quantities.clear();
            parsed.forEach((entry) => {
                const id = `${entry.type === "servicio" ? "servicio" : "producto"}:${entry.slug}`;
                if (catalogById.has(id)) {
                    quantities.set(id, Math.max(1, Math.min(20, Number.parseInt(entry.quantity, 10) || 1)));
                }
            });
            const cartApi = window.MauricioStudioCart;
            if (cartApi && quantities.size) {
                ignoreCartEvent = true;
                try {
                    cartApi.clear();
                    quantities.forEach((qty, id) => {
                        const entry = catalogById.get(id);
                        if (entry) cartApi.upsertItem({ ...entry, quantity: qty });
                    });
                } finally {
                    ignoreCartEvent = false;
                }
            }
        } catch {
            // noop
        }
    }

    function hydrateFromQueryProduct() {
        if (quantities.size > 0) return;
        const params = new URLSearchParams(window.location.search);
        const querySlug = (params.get("producto") || "").trim();
        let targetId = querySlug ? `producto:${querySlug}` : "";
        if (!catalogById.has(targetId) && productSelect && productSelect.value) {
            const selectedText = productSelect.options[productSelect.selectedIndex]?.text?.trim();
            const match = (catalog.productos || []).find((p) => p.name === selectedText);
            if (match) targetId = match.id;
        }
        if (targetId && catalogById.has(targetId)) {
            quantities.set(targetId, 1);
            syncCartItem(targetId, 1);
        }
    }

    function syncCartItem(id, qty) {
        const cartApi = window.MauricioStudioCart;
        if (!cartApi) return;
        const entry = catalogById.get(id);
        if (!entry) return;
        ignoreCartEvent = true;
        try {
            if (qty <= 0) {
                cartApi.removeItem(id);
            } else {
                cartApi.upsertItem({ ...entry, quantity: qty });
            }
        } finally {
            ignoreCartEvent = false;
        }
    }

    function render() {
        const selectedItems = [];
        let subtotalProducts = 0;
        let subtotalServices = 0;
        let laborItems = 0;

        catalogById.forEach((entry, id) => {
            const qty = quantities.get(id) || 0;
            const qtySpan = builder.querySelector(`[data-opt-qty="${CSS.escape(id)}"]`);
            const card = builder.querySelector(`[data-option-id="${CSS.escape(id)}"]`);
            if (qtySpan) qtySpan.textContent = String(qty);
            if (card) card.classList.toggle("is-selected", qty > 0);
            if (qty > 0) {
                const lineTotal = roundUsd(entry.price * qty);
                if (entry.type === "servicio") subtotalServices += lineTotal;
                else subtotalProducts += lineTotal;
                laborItems += roundUsd(entry.labor * qty);
                selectedItems.push({
                    type: entry.type,
                    slug: entry.slug,
                    name: entry.name,
                    price: entry.price,
                    quantity: qty,
                    subtotal: lineTotal,
                });
            }
        });

        const checkedCount = contentChecks.filter((cb) => cb.checked).length;
        const model = modelSelect?.value || "llave_en_mano";
        const material = materialSelect?.value || "parcial";
        const complexity = complexitySelect?.value || "estandar";
        const urgency = urgencySelect?.value || "normal";

        if (!selectedItems.length && (checkedCount > 0 || material !== "completo")) {
            laborItems = 150;
        }

        const factorModel = FACTOR_MODELO[model] ?? 1.0;
        const factorComp = FACTOR_COMPLEJIDAD[complexity] ?? 1.0;
        const costContent = roundUsd((COSTO_MATERIAL[material] ?? 0) + (COSTO_POR_BLOQUE[material] ?? 45) * checkedCount);
        const laborBase = roundUsd(laborItems * factorModel * factorComp);
        const urgencyFee = roundUsd((laborBase + costContent) * (URGENCIA_PCT[urgency] ?? 0));
        const laborTotal = roundUsd(laborBase + costContent + urgencyFee);
        const grandTotal = roundUsd(subtotalProducts + subtotalServices + laborTotal);
        const depositCfg = ANTICIPO_PCT[model] || ANTICIPO_PCT.llave_en_mano;
        const deposit = roundUsd(grandTotal * depositCfg.pct);

        if (selectionInput) {
            selectionInput.value = JSON.stringify(
                selectedItems.map((it) => ({ type: it.type, slug: it.slug, quantity: it.quantity })),
            );
        }

        if (summaryItemsEl) {
            summaryItemsEl.replaceChildren();
            if (!selectedItems.length) {
                const empty = document.createElement("p");
                empty.className = "budget-summary-empty";
                empty.textContent = "Selecciona productos o servicios en el Paso 01 (o marca bloques de contenido) para calcular tu presupuesto al instante.";
                summaryItemsEl.append(empty);
            } else {
                const list = document.createElement("ul");
                list.className = "budget-summary-list";
                selectedItems.forEach((it) => {
                    const li = document.createElement("li");
                    const left = document.createElement("span");
                    const tag = document.createElement("em");
                    tag.className = `budget-mini-tag is-${it.type}`;
                    tag.textContent = it.type === "servicio" ? "SRV" : "PRD";
                    left.append(tag, document.createTextNode(` ${it.name} × ${it.quantity}`));
                    const right = document.createElement("strong");
                    right.textContent = fmtUsd(it.subtotal);
                    li.append(left, right);
                    list.append(li);
                });
                summaryItemsEl.append(list);
            }
        }

        if (productsEl) productsEl.textContent = fmtUsd(subtotalProducts);
        if (servicesEl) servicesEl.textContent = fmtUsd(subtotalServices);
        if (contentEl) contentEl.textContent = fmtUsd(costContent);
        if (laborBaseEl) laborBaseEl.textContent = fmtUsd(laborBase);
        if (urgencyRowEl) urgencyRowEl.hidden = urgencyFee <= 0;
        if (urgencyEl) urgencyEl.textContent = fmtUsd(urgencyFee);
        if (laborTotalEl) laborTotalEl.textContent = fmtUsd(laborTotal);
        if (grandEl) grandEl.textContent = `${fmtUsd(grandTotal)} USD`;
        if (depositLabelEl) depositLabelEl.textContent = depositCfg.label;
        if (depositEl) depositEl.textContent = `${fmtUsd(deposit)} USD`;
    }

    builder.addEventListener("click", (event) => {
        const incBtn = event.target.closest("[data-opt-inc]");
        if (incBtn) {
            const id = incBtn.dataset.optInc;
            const next = Math.min(20, (quantities.get(id) || 0) + 1);
            quantities.set(id, next);
            syncCartItem(id, next);
            render();
            return;
        }
        const decBtn = event.target.closest("[data-opt-dec]");
        if (decBtn) {
            const id = decBtn.dataset.optDec;
            const current = quantities.get(id) || 0;
            const next = Math.max(0, current - 1);
            if (next === 0) quantities.delete(id);
            else quantities.set(id, next);
            syncCartItem(id, next);
            render();
        }
    });

    modelSelect?.addEventListener("change", () => {
        ignoreCartEvent = true;
        try {
            window.MauricioStudioCart?.setBusinessModel(modelSelect.value);
        } finally {
            ignoreCartEvent = false;
        }
        render();
    });
    [materialSelect, complexitySelect, urgencySelect, ...contentChecks].forEach((el) => {
        el?.addEventListener("change", render);
    });

    window.addEventListener("studio-cart-updated", () => {
        if (ignoreCartEvent) return;
        hydrateFromCart();
        render();
    });

    hydrateFromCart();
    hydrateFromHiddenInput();
    hydrateFromQueryProduct();
    render();
})();
