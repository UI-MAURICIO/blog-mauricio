(() => {
    const cartKey = "mauricio-studio-cart-v2";
    const legacyCartKey = "mauricio-studio-cart-v1";
    const businessModelKey = "mauricio-studio-business-model-v1";
    const drawer = document.querySelector("[data-cart-drawer]");
    const cartItems = document.querySelector("[data-cart-items]");
    const cartEmpty = document.querySelector("[data-cart-empty]");
    const cartFooter = document.querySelector("[data-cart-footer]");
    const cartStatus = document.querySelector("[data-cart-status]");
    const cartModelSelect = document.querySelector("[data-cart-model]");
    const cartSubtotalProductsEl = document.querySelector("[data-cart-subtotal-products]");
    const cartSubtotalServicesEl = document.querySelector("[data-cart-subtotal-services]");
    const cartLaborEl = document.querySelector("[data-cart-labor]");
    const cartTotalEl = document.querySelector("[data-cart-total]");
    const cartDepositEl = document.querySelector("[data-cart-deposit]");
    const cartDepositLabelEl = document.querySelector("[data-cart-deposit-label]");
    const toastRegion = document.querySelector("[data-toast-region]");
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const MODEL_FACTORS = {
        llave_en_mano: { laborFactor: 1.0, depositPct: 0.5, depositLabel: "Anticipo sugerido (50%)" },
        por_fases: { laborFactor: 1.05, depositPct: 0.35, depositLabel: "Anticipo sugerido (35% fase 1)" },
        retainer: { laborFactor: 0.92, depositPct: 1.0, depositLabel: "Cuota inicial mensual" },
        mvp: { laborFactor: 0.9, depositPct: 0.5, depositLabel: "Anticipo sugerido MVP (50%)" },
    };

    let businessModel = readBusinessModel();
    let cart = readCart();

    const siteHeader = document.querySelector("[data-site-header]");
    const siteFooter = document.querySelector("[data-site-footer]");

    if (siteHeader) {
        let scrollFrame = 0;
        const syncHeaderChrome = () => {
            scrollFrame = 0;
            const scrollY = window.scrollY || window.pageYOffset || 0;
            siteHeader.classList.toggle("is-scrolled", scrollY > 24);
            const scrollable = Math.max(document.documentElement.scrollHeight - window.innerHeight, 1);
            const progress = Math.max(0, Math.min(1, scrollY / scrollable));
            siteHeader.style.setProperty("--scroll-progress", progress.toFixed(4));
        };
        const scheduleHeaderSync = () => {
            if (!scrollFrame) scrollFrame = window.requestAnimationFrame(syncHeaderChrome);
        };
        window.addEventListener("scroll", scheduleHeaderSync, { passive: true });
        window.addEventListener("resize", scheduleHeaderSync, { passive: true });
        syncHeaderChrome();
    }

    document.querySelector("[data-scroll-top]")?.addEventListener("click", () => {
        window.scrollTo({ top: 0, behavior: reducedMotion ? "auto" : "smooth" });
    });

    if (!reducedMotion && window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
        const bindChromeGlow = (element, varX, varY) => {
            if (!element) return;
            element.addEventListener("pointermove", (event) => {
                const bounds = element.getBoundingClientRect();
                const x = ((event.clientX - bounds.left) / Math.max(bounds.width, 1)) * 100;
                const y = ((event.clientY - bounds.top) / Math.max(bounds.height, 1)) * 100;
                element.style.setProperty(varX, `${x.toFixed(1)}%`);
                element.style.setProperty(varY, `${y.toFixed(1)}%`);
            });
        };
        bindChromeGlow(siteHeader, "--hx", "--hy");
        bindChromeGlow(siteFooter, "--fx", "--fy");

        document.querySelectorAll(".product-card, .media-card, .operation-card").forEach((card) => {
            card.addEventListener("pointermove", (event) => {
                const bounds = card.getBoundingClientRect();
                const x = (event.clientX - bounds.left) / bounds.width - 0.5;
                const y = (event.clientY - bounds.top) / bounds.height - 0.5;
                card.style.setProperty("--tilt-x", `${-y * 5}deg`);
                card.style.setProperty("--tilt-y", `${x * 5}deg`);
                card.style.setProperty("--parallax-x", `${-x * 18}px`);
                card.style.setProperty("--parallax-y", `${-y * 18}px`);
            });
            card.addEventListener("pointerleave", () => {
                card.style.setProperty("--tilt-x", "0deg");
                card.style.setProperty("--tilt-y", "0deg");
                card.style.setProperty("--parallax-x", "0px");
                card.style.setProperty("--parallax-y", "0px");
            });
        });
    }

    function safePath(value) {
        try {
            const parsed = new URL(value, window.location.origin);
            return parsed.origin === window.location.origin && parsed.pathname.startsWith("/")
                ? `${parsed.pathname}${parsed.search}${parsed.hash}`
                : "/";
        } catch {
            return "/";
        }
    }

    function formatUsd(amount) {
        const value = Number.isFinite(amount) ? amount : 0;
        return `$${value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    }

    function parsePrice(value) {
        const num = Number.parseFloat(String(value ?? "").replace(",", "."));
        return Number.isFinite(num) && num >= 0 ? Math.round(num * 100) / 100 : 0;
    }

    function readBusinessModel() {
        try {
            const stored = window.localStorage.getItem(businessModelKey);
            if (stored && Object.prototype.hasOwnProperty.call(MODEL_FACTORS, stored)) {
                return stored;
            }
        } catch {
            // noop
        }
        return "llave_en_mano";
    }

    function saveBusinessModel(model) {
        if (!Object.prototype.hasOwnProperty.call(MODEL_FACTORS, model)) return;
        businessModel = model;
        try {
            window.localStorage.setItem(businessModelKey, model);
        } catch {
            // noop
        }
        renderCart();
        window.dispatchEvent(new CustomEvent("studio-cart-updated", { detail: { cart, businessModel } }));
    }

    function normalizeCartItem(item) {
        if (!item || typeof item.id !== "string" || typeof item.name !== "string") return null;
        const quantity = Number.parseInt(item.quantity, 10);
        if (!Number.isInteger(quantity) || quantity < 1 || quantity > 20) return null;
        const rawId = item.id.slice(0, 180);
        const type = item.type === "servicio" || rawId.startsWith("servicio:") ? "servicio" : "producto";
        const slug = (typeof item.slug === "string" && item.slug)
            ? item.slug.slice(0, 160)
            : rawId.replace(/^(producto|servicio):/, "");
        const price = parsePrice(item.price);
        const rawLabor = parsePrice(item.labor);
        const labor = rawLabor > 0 ? rawLabor : Math.round(price * (type === "servicio" ? 0.4 : 0.35) * 100) / 100;
        return {
            id: `${type}:${slug}`,
            slug,
            type,
            name: item.name.slice(0, 160),
            price,
            labor,
            billing: typeof item.billing === "string" ? item.billing.slice(0, 60) : "Proyecto único",
            url: safePath(item.url || (type === "servicio" ? "/servicios/" : "/catalogo/")),
            image: safePath(item.image || "/static/images/systems-dashboard.svg"),
            quantity,
        };
    }

    function readCart() {
        try {
            const raw = window.localStorage.getItem(cartKey) || window.localStorage.getItem(legacyCartKey) || "[]";
            const stored = JSON.parse(raw);
            if (!Array.isArray(stored)) throw new TypeError("El formato de la selección no es válido.");
            return stored.map(normalizeCartItem).filter(Boolean);
        } catch (error) {
            showStatus("No pudimos recuperar tu selección guardada. La reiniciamos para continuar.");
            try {
                window.localStorage.removeItem(cartKey);
                window.localStorage.removeItem(legacyCartKey);
            } catch {
                showStatus("El almacenamiento del navegador no está disponible en esta sesión.");
            }
            return [];
        }
    }

    function computeCartTotals() {
        let products = 0;
        let services = 0;
        let laborBase = 0;
        cart.forEach((item) => {
            const lineTotal = item.price * item.quantity;
            if (item.type === "servicio") services += lineTotal;
            else products += lineTotal;
            laborBase += item.labor * item.quantity;
        });
        const config = MODEL_FACTORS[businessModel] || MODEL_FACTORS.llave_en_mano;
        const labor = Math.round(laborBase * config.laborFactor * 100) / 100;
        const total = Math.round((products + services + labor) * 100) / 100;
        const deposit = Math.round(total * config.depositPct * 100) / 100;
        return { products, services, labor, total, deposit, depositLabel: config.depositLabel };
    }

    function showStatus(message) {
        if (cartStatus) cartStatus.textContent = message;
    }

    function showToast(message) {
        if (!toastRegion) return;
        const toast = document.createElement("div");
        toast.className = "toast";
        toast.textContent = message;
        toastRegion.append(toast);
        window.setTimeout(() => toast.remove(), 3600);
    }

    function persistCart() {
        try {
            window.localStorage.setItem(cartKey, JSON.stringify(cart));
        } catch {
            showStatus("No pudimos guardar tu selección en este navegador.");
        }
        renderCart();
        window.dispatchEvent(new CustomEvent("studio-cart-updated", { detail: { cart, businessModel } }));
    }

    function renderCart() {
        const totalUnits = cart.reduce((sum, item) => sum + item.quantity, 0);
        document.querySelectorAll("[data-cart-count]").forEach((counter) => {
            counter.textContent = String(totalUnits);
        });
        if (cartModelSelect && cartModelSelect.value !== businessModel) {
            cartModelSelect.value = businessModel;
        }
        if (!cartItems || !cartEmpty || !cartFooter) return;

        cartItems.replaceChildren();
        cart.forEach((item) => {
            const row = document.createElement("article");
            row.className = "cart-row";

            const image = document.createElement("img");
            image.src = item.image;
            image.alt = "";
            image.loading = "lazy";
            row.append(image);

            const details = document.createElement("div");

            const metaLine = document.createElement("div");
            metaLine.className = "cart-row-meta";
            const badge = document.createElement("span");
            badge.className = `cart-type-badge is-${item.type}`;
            badge.textContent = item.type === "servicio" ? "Servicio" : "Producto";
            const unitPrice = document.createElement("span");
            unitPrice.className = "cart-unit-price";
            unitPrice.textContent = item.price > 0 ? `${formatUsd(item.price)} c/u` : "A medida";
            metaLine.append(badge, unitPrice);

            const title = document.createElement("a");
            title.className = "cart-row-title";
            title.href = item.url;
            title.textContent = item.name;

            const note = document.createElement("span");
            note.className = "cart-row-subtitle";
            const lineSubtotal = item.price * item.quantity;
            const lineLabor = item.labor * item.quantity;
            note.textContent = item.price > 0
                ? `Subtotal: ${formatUsd(lineSubtotal)} · Mano de obra: ${formatUsd(lineLabor)}`
                : "Propuesta a medida";

            const controls = document.createElement("div");
            controls.className = "cart-row-controls";
            controls.append(
                actionButton("−", "decrease", item.id, `Reducir cantidad de ${item.name}`),
                Object.assign(document.createElement("span"), {
                    className: "quantity-value",
                    textContent: String(item.quantity),
                }),
                actionButton("+", "increase", item.id, `Aumentar cantidad de ${item.name}`),
            );
            details.append(metaLine, title, note, controls);
            row.append(details, actionButton("Quitar", "remove", item.id, `Quitar ${item.name}`));
            row.lastElementChild.classList.add("remove-item");
            cartItems.append(row);
        });

        const totals = computeCartTotals();
        if (cartSubtotalProductsEl) cartSubtotalProductsEl.textContent = formatUsd(totals.products);
        if (cartSubtotalServicesEl) cartSubtotalServicesEl.textContent = formatUsd(totals.services);
        if (cartLaborEl) cartLaborEl.textContent = formatUsd(totals.labor);
        if (cartTotalEl) cartTotalEl.textContent = `${formatUsd(totals.total)} USD`;
        if (cartDepositEl) cartDepositEl.textContent = formatUsd(totals.deposit);
        if (cartDepositLabelEl) cartDepositLabelEl.textContent = totals.depositLabel;

        const isEmpty = cart.length === 0;
        cartItems.hidden = isEmpty;
        cartEmpty.hidden = !isEmpty;
        cartFooter.hidden = isEmpty;
    }

    const chatPanel = document.querySelector("[data-chat-panel]");
    const chatOpen = document.querySelector("[data-chat-open]");
    const chatToggle = document.querySelector("[data-chat-toggle]");
    const chatMenu = document.querySelector("[data-chat-menu]");
    const chatMenuClose = document.querySelector("[data-chat-menu-close]");
    const chatGrid = document.querySelector("[data-chat-grid]");
    const chatExpand = document.querySelector("[data-chat-expand]");
    const chatExpandLabel = document.querySelector("[data-chat-expand-label]");
    const chatAgent = document.querySelector("[data-chat-agent]");
    const chatWhatsapp = document.querySelector("[data-chat-whatsapp]");
    const chatClose = document.querySelector("[data-chat-close]");
    const chatForm = document.querySelector("[data-chat-form]");
    const chatMessages = document.querySelector("[data-chat-messages]");
    const chatInput = document.querySelector("#chat-message");
    const bubblePositionKey = "mauricio-studio-contact-bubble-v1";
    let bubbleDrag = null;
    let suppressBubbleClick = false;

    function readBubblePosition() {
        try {
            const stored = JSON.parse(window.localStorage.getItem(bubblePositionKey) || "null");
            if (stored === null) return null;
            if (!Number.isFinite(stored.x) || !Number.isFinite(stored.y)) {
                throw new TypeError("La posición guardada de la burbuja no es válida.");
            }
            return { x: stored.x, y: stored.y };
        } catch (error) {
            console.warn("No se pudo leer la posición guardada de la burbuja de contacto.", error);
            return null;
        }
    }

    function applyBubblePosition(x, y) {
        if (!chatAgent) return null;
        const bounds = chatAgent.getBoundingClientRect();
        const margin = 12;
        const maxX = Math.max(margin, window.innerWidth - bounds.width - margin);
        const maxY = Math.max(margin, window.innerHeight - bounds.height - margin);
        const position = {
            x: Math.min(Math.max(x, margin), maxX),
            y: Math.min(Math.max(y, margin), maxY),
        };
        chatAgent.style.left = `${position.x}px`;
        chatAgent.style.top = `${position.y}px`;
        chatAgent.style.right = "auto";
        chatAgent.style.bottom = "auto";
        return position;
    }

    function saveBubblePosition(position) {
        if (!position) return;
        try {
            window.localStorage.setItem(bubblePositionKey, JSON.stringify(position));
        } catch (error) {
            console.warn("No se pudo guardar la posición de la burbuja de contacto.", error);
        }
    }

    function syncChatExpandUI(expanded) {
        if (!chatGrid || !chatExpand) return;
        const extraCount = Math.max(0, chatGrid.querySelectorAll(".chat-social-tile").length - 4);
        if (extraCount <= 0) {
            chatExpand.hidden = true;
            chatGrid.classList.add("is-expanded");
            return;
        }
        chatExpand.hidden = false;
        chatGrid.classList.toggle("is-expanded", expanded);
        chatExpand.setAttribute("aria-expanded", String(expanded));
        if (chatExpandLabel) {
            chatExpandLabel.textContent = expanded
                ? "Mostrar menos"
                : `Ver más canales (+${extraCount})`;
        }
    }

    function positionChatMenu() {
        if (!chatMenu || chatMenu.hidden || !chatAgent) return;
        if (window.innerWidth <= 480) {
            chatMenu.classList.remove("is-align-left", "is-open-below");
            return;
        }
        const anchor = chatAgent.getBoundingClientRect();
        const alignLeft = anchor.right < 384;
        const openBelow = anchor.top < 360;
        chatMenu.classList.toggle("is-align-left", alignLeft);
        chatMenu.classList.toggle("is-open-below", openBelow);
    }

    function closeChatMenu() {
        if (!chatMenu || !chatToggle) return;
        chatMenu.hidden = true;
        chatToggle.setAttribute("aria-expanded", "false");
        chatMenu.classList.remove("is-align-left", "is-open-below");
        syncChatExpandUI(false);
    }

    syncChatExpandUI(false);

    function positionChatPanel() {
        if (!chatPanel?.open || !chatAgent) return;
        if (window.innerWidth <= 600) {
            chatPanel.style.left = "";
            chatPanel.style.top = "";
            chatPanel.style.right = "";
            chatPanel.style.bottom = "";
            return;
        }
        const anchor = chatAgent.getBoundingClientRect();
        const panel = chatPanel.getBoundingClientRect();
        const margin = 12;
        const maxLeft = Math.max(margin, window.innerWidth - panel.width - margin);
        const left = Math.min(Math.max(anchor.right - panel.width, margin), maxLeft);
        const above = anchor.top - panel.height - 14;
        const maxTop = Math.max(margin, window.innerHeight - panel.height - margin);
        const top = above >= margin
            ? above
            : Math.min(anchor.bottom + 14, maxTop);
        chatPanel.style.left = `${left}px`;
        chatPanel.style.top = `${top}px`;
        chatPanel.style.right = "auto";
        chatPanel.style.bottom = "auto";
    }

    const savedBubblePosition = readBubblePosition();
    if (savedBubblePosition && chatAgent) {
        const position = applyBubblePosition(savedBubblePosition.x, savedBubblePosition.y);
        saveBubblePosition(position);
    }

    chatToggle?.addEventListener("click", () => {
        if (suppressBubbleClick || !chatMenu) return;
        const isOpening = chatMenu.hidden;
        chatMenu.hidden = !isOpening;
        chatToggle.setAttribute("aria-expanded", String(isOpening));
        if (isOpening) {
            positionChatMenu();
        } else {
            syncChatExpandUI(false);
        }
    });
    chatMenuClose?.addEventListener("click", () => {
        closeChatMenu();
        chatToggle?.focus();
    });
    chatExpand?.addEventListener("click", () => {
        const isExpanded = chatExpand.getAttribute("aria-expanded") === "true";
        syncChatExpandUI(!isExpanded);
        positionChatMenu();
    });

    chatToggle?.addEventListener("pointerdown", (event) => {
        if (event.button !== 0 || !chatAgent) return;
        const bounds = chatAgent.getBoundingClientRect();
        bubbleDrag = {
            pointerId: event.pointerId,
            startX: event.clientX,
            startY: event.clientY,
            left: bounds.left,
            top: bounds.top,
            moved: false,
        };
        chatToggle.setPointerCapture(event.pointerId);
    });

    chatToggle?.addEventListener("pointermove", (event) => {
        if (!bubbleDrag || bubbleDrag.pointerId !== event.pointerId || !chatAgent) return;
        const deltaX = event.clientX - bubbleDrag.startX;
        const deltaY = event.clientY - bubbleDrag.startY;
        if (!bubbleDrag.moved && Math.hypot(deltaX, deltaY) < 6) return;
        bubbleDrag.moved = true;
        chatAgent.classList.add("is-dragging");
        event.preventDefault();
        applyBubblePosition(bubbleDrag.left + deltaX, bubbleDrag.top + deltaY);
    });

    function finishBubbleDrag(event) {
        if (!bubbleDrag || bubbleDrag.pointerId !== event.pointerId) return;
        if (bubbleDrag.moved && chatAgent) {
            const bounds = chatAgent.getBoundingClientRect();
            saveBubblePosition(applyBubblePosition(bounds.left, bounds.top));
            suppressBubbleClick = true;
            window.setTimeout(() => {
                suppressBubbleClick = false;
            }, 0);
        }
        chatAgent?.classList.remove("is-dragging");
        bubbleDrag = null;
    }

    chatToggle?.addEventListener("pointerup", finishBubbleDrag);
    chatToggle?.addEventListener("pointercancel", finishBubbleDrag);
    chatToggle?.addEventListener("keydown", (event) => {
        const step = event.shiftKey ? 28 : 12;
        const movement = {
            ArrowUp: [0, -step],
            ArrowDown: [0, step],
            ArrowLeft: [-step, 0],
            ArrowRight: [step, 0],
        }[event.key];
        if (!movement || !chatAgent) return;
        event.preventDefault();
        const bounds = chatAgent.getBoundingClientRect();
        saveBubblePosition(applyBubblePosition(bounds.left + movement[0], bounds.top + movement[1]));
    });

    chatOpen?.addEventListener("click", () => {
        closeChatMenu();
        chatPanel?.showModal();
        positionChatPanel();
        window.setTimeout(() => chatInput?.focus(), 100);
    });
    chatClose?.addEventListener("click", () => chatPanel?.close());
    chatPanel?.addEventListener("close", () => {
        closeChatMenu();
    });
    chatPanel?.addEventListener("click", (event) => {
        if (event.target === chatPanel) chatPanel.close();
    });
    chatWhatsapp?.addEventListener("click", closeChatMenu);
    document.addEventListener("click", (event) => {
        if (!chatAgent?.contains(event.target)) closeChatMenu();
    });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") closeChatMenu();
    });
    window.addEventListener("resize", () => {
        if (chatAgent && chatAgent.style.left !== "") {
            const bounds = chatAgent.getBoundingClientRect();
            saveBubblePosition(applyBubblePosition(bounds.left, bounds.top));
        }
        positionChatMenu();
        positionChatPanel();
    });

    function appendChatMessage(text, role) {
        if (!chatMessages) return;
        const message = document.createElement("p");
        message.className = `chat-message chat-message-${role}`;
        message.textContent = text;
        chatMessages.append(message);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return message;
    }

    async function sendChatMessage(message) {
        appendChatMessage(message, "user");
        const loading = appendChatMessage("Buscando la mejor opción...", "agent");
        try {
            const csrf = chatForm?.querySelector("[name=csrfmiddlewaretoken]")?.value;
            const response = await fetch("/catalogo/agente/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrf || "",
                },
                body: JSON.stringify({
                    mensaje: message,
                    seleccion: cart,
                }),
            });
            const contentType = response.headers.get("content-type") || "";
            const data = contentType.includes("application/json") ? await response.json() : {};
            loading?.remove();
            if (!response.ok) {
                appendChatMessage(data.error || "No pude procesar tu consulta.", "agent");
                return;
            }
            appendChatMessage(data.respuesta || "Estas soluciones pueden ayudarte.", "agent");
            if (Array.isArray(data.productos)) {
                data.productos.forEach((producto) => {
                    const card = document.createElement("div");
                    card.className = "chat-product";
                    const link = document.createElement("a");
                    link.href = safePath(producto.url);
                    const name = document.createElement("strong");
                    name.textContent = producto.nombre;
                    const category = document.createElement("span");
                    category.textContent = producto.categoria;
                    link.append(name, category);
                    card.append(link);
                    chatMessages?.append(card);
                });
            }
            if (Array.isArray(data.servicios) && data.servicios.length) {
                data.servicios.forEach((servicio) => {
                    const card = document.createElement("div");
                    card.className = "chat-product chat-service-card";
                    const link = document.createElement("a");
                    link.href = safePath(servicio.url);
                    const name = document.createElement("strong");
                    name.textContent = servicio.nombre;
                    const meta = document.createElement("span");
                    const precio = servicio.precio_usd && servicio.precio_usd !== "0.00"
                        ? ` · $${servicio.precio_usd} USD`
                        : "";
                    meta.textContent = `${servicio.categoria || "Servicio"}${precio}`;
                    link.append(name, meta);
                    card.append(link);
                    chatMessages?.append(card);
                });
            }
            if (Array.isArray(data.canales_inmediatos) && data.canales_inmediatos.length) {
                const strip = document.createElement("div");
                strip.className = "chat-quick-channels";
                data.canales_inmediatos.forEach((canal) => {
                    if (!canal || !canal.url || !canal.nombre) return;
                    const a = document.createElement("a");
                    a.className = `chat-channel-chip is-${canal.clave || "red"}`;
                    if (canal.externo && /^https?:\/\//i.test(canal.url)) {
                        a.href = canal.url;
                        a.target = "_blank";
                        a.rel = "noopener noreferrer";
                    } else {
                        a.href = safePath(canal.url);
                    }
                    a.textContent = `${canal.nombre} ↗`;
                    strip.append(a);
                });
                if (strip.children.length) chatMessages?.append(strip);
            }
            if (chatMessages) chatMessages.scrollTop = chatMessages.scrollHeight;
        } catch {
            loading?.remove();
            appendChatMessage("La conexión no respondió. Puedes abrir el formulario de contacto y contarnos tu reto.", "agent");
        }
    }

    chatForm?.addEventListener("submit", (event) => {
        event.preventDefault();
        const message = chatInput?.value.trim();
        if (!message) return;
        chatInput.value = "";
        sendChatMessage(message);
    });
    document.querySelectorAll("[data-chat-suggestion]").forEach((button) => {
        button.addEventListener("click", () => {
            const suggestion = button.dataset.chatSuggestion?.trim();
            if (suggestion) sendChatMessage(suggestion);
        });
    });

    function actionButton(label, action, id, ariaLabel) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        button.dataset.cartAction = action;
        button.dataset.productId = id;
        button.setAttribute("aria-label", ariaLabel);
        if (action !== "remove") button.className = "quantity-button";
        return button;
    }

    function openDrawer() {
        closeMenus();
        closeChatMenu();
        if (drawer && !drawer.open) drawer.showModal();
    }

    function addProduct(button) {
        const card = button.closest("[data-product-card], [data-cart-quick-item]");
        if (!card) {
            showStatus("No se pudo identificar esta solución. Recarga la página e inténtalo otra vez.");
            return;
        }
        const rawId = card.dataset.productId;
        const name = card.dataset.productName;
        if (!rawId || !name) {
            showStatus("Esta solución no tiene los datos necesarios para añadirla.");
            return;
        }
        const type = card.dataset.itemType === "servicio" || rawId.startsWith("servicio:") ? "servicio" : "producto";
        const slug = card.dataset.productSlug || rawId.replace(/^(producto|servicio):/, "");
        const id = `${type}:${slug}`;
        const price = parsePrice(card.dataset.itemPrice);
        const rawLabor = parsePrice(card.dataset.itemLabor);
        const labor = rawLabor > 0 ? rawLabor : Math.round(price * (type === "servicio" ? 0.4 : 0.35) * 100) / 100;

        const existing = cart.find((item) => item.id === id);
        if (existing) {
            if (existing.quantity >= 20) {
                showStatus("Puedes solicitar hasta 20 unidades de una misma solución.");
                openDrawer();
                return;
            }
            existing.quantity += 1;
            existing.price = price;
            existing.labor = labor;
        } else {
            cart.push({
                id,
                slug,
                type,
                name,
                price,
                labor,
                billing: card.dataset.itemBilling || "Proyecto único",
                url: safePath(card.dataset.productUrl || (type === "servicio" ? "/servicios/" : "/catalogo/")),
                image: safePath(card.dataset.productImage || "/static/images/systems-dashboard.svg"),
                quantity: 1,
            });
        }
        persistCart();
        openDrawer();
        const etiquetaTipo = type === "servicio" ? "Servicio" : "Producto";
        showStatus(`✓ ${etiquetaTipo} «${name}» sumado a tu selección (${formatUsd(price)}).`);
        showToast(`${etiquetaTipo} «${name}» sumado a tu carrito (${formatUsd(price)}).`);
    }

    cartModelSelect?.addEventListener("change", () => {
        saveBusinessModel(cartModelSelect.value);
    });

    window.MauricioStudioCart = {
        getItems: () => cart.map((item) => ({ ...item })),
        getBusinessModel: () => businessModel,
        setBusinessModel: (model) => saveBusinessModel(model),
        upsertItem: (entry) => {
            const normalized = normalizeCartItem(entry);
            if (!normalized) return;
            const existing = cart.find((item) => item.id === normalized.id);
            if (existing) {
                existing.quantity = normalized.quantity;
                existing.price = normalized.price;
                existing.labor = normalized.labor;
            } else {
                cart.push(normalized);
            }
            persistCart();
        },
        removeItem: (id) => {
            cart = cart.filter((entry) => entry.id !== id);
            persistCart();
        },
        clear: () => {
            cart = [];
            persistCart();
        },
    };

    document.querySelectorAll("[data-cart-open]").forEach((button) => {
        button.addEventListener("click", openDrawer);
    });
    document.querySelectorAll("[data-cart-close]").forEach((button) => {
        button.addEventListener("click", () => drawer?.close());
    });
    document.querySelectorAll("[data-cart-add]").forEach((button) => {
        button.addEventListener("click", () => addProduct(button));
    });
    document.querySelectorAll("[data-cart-clear]").forEach((button) => {
        button.addEventListener("click", () => {
            cart = [];
            persistCart();
            showStatus("Selección vaciada. Puedes agregar nuevas soluciones cuando quieras.");
        });
    });

    cartItems?.addEventListener("click", (event) => {
        const button = event.target.closest("[data-cart-action]");
        if (!button) return;
        const item = cart.find((entry) => entry.id === button.dataset.productId);
        if (!item) return;

        if (button.dataset.cartAction === "increase" && item.quantity < 20) {
            item.quantity += 1;
        } else if (button.dataset.cartAction === "decrease" && item.quantity > 1) {
            item.quantity -= 1;
        } else if (button.dataset.cartAction === "remove") {
            cart = cart.filter((entry) => entry.id !== item.id);
        }
        persistCart();
    });

    drawer?.addEventListener("click", (event) => {
        if (event.target === drawer) drawer.close();
    });
    drawer?.addEventListener("close", () => {
        showStatus("");
    });

    const contactMessage = document.querySelector('textarea[name="mensaje"]');
    const isBudgetBuilder = Boolean(document.querySelector("[data-budget-builder]"));
    if (contactMessage && cart.length && !isBudgetBuilder) {
        const totals = computeCartTotals();
        const quote = [
            "Selección para presupuesto (USD):",
            ...cart.map((item) => `• [${item.type === "servicio" ? "Servicio" : "Producto"}] ${item.name} × ${item.quantity} (${formatUsd(item.price * item.quantity)})`),
            `Mano de obra estimada: ${formatUsd(totals.labor)}`,
            `Total estimado: ${formatUsd(totals.total)} USD`,
            "",
        ].join("\n");
        if (!contactMessage.value.trim()) contactMessage.value = quote;
    }

    if (document.querySelector("[data-clear-cart]")) {
        cart = [];
        persistCart();
    }

    document.querySelectorAll(".message-stack .notice").forEach((notice) => {
        if (notice.classList.contains("notice-error")) return;
        const dismiss = () => {
            if (notice.dataset.dismissed) return;
            notice.dataset.dismissed = "true";
            notice.style.transition = reducedMotion ? "none" : "opacity 320ms ease, transform 320ms ease";
            notice.style.opacity = "0";
            notice.style.transform = "translateY(-6px)";
            window.setTimeout(() => {
                const stack = notice.parentElement;
                notice.remove();
                if (stack && stack.classList.contains("message-stack") && !stack.children.length) {
                    stack.remove();
                }
            }, reducedMotion ? 0 : 340);
        };
        notice.style.cursor = "pointer";
        notice.title = "Haz clic para cerrar";
        notice.addEventListener("click", dismiss, { once: true });
        window.setTimeout(dismiss, 6000);
    });

    const navToggle = document.querySelector(".nav-toggle");
    const navLinks = document.querySelector(".nav-links");
    const megaTrigger = document.querySelector(".mega-trigger");
    const megaMenu = document.querySelector("#mega-menu");

    function closeMenus() {
        navToggle?.setAttribute("aria-expanded", "false");
        navLinks?.classList.remove("is-open");
        megaTrigger?.setAttribute("aria-expanded", "false");
        if (megaMenu) megaMenu.hidden = true;
    }

    navToggle?.addEventListener("click", () => {
        const expanded = navToggle.getAttribute("aria-expanded") === "true";
        navToggle.setAttribute("aria-expanded", String(!expanded));
        navLinks?.classList.toggle("is-open", !expanded);
    });
    megaTrigger?.addEventListener("click", () => {
        const expanded = megaTrigger.getAttribute("aria-expanded") === "true";
        if (!expanded) {
            closeChatMenu();
            if (drawer?.open) drawer.close();
        }
        megaTrigger.setAttribute("aria-expanded", String(!expanded));
        if (megaMenu) megaMenu.hidden = expanded;
    });
    navLinks?.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => {
            if (window.matchMedia("(max-width: 760px)").matches) closeMenus();
        });
    });
    document.addEventListener("click", (event) => {
        if (!event.target.closest(".site-nav")) closeMenus();
    });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") closeMenus();
    });

    const lightbox = document.querySelector("[data-lightbox-dialog]");
    const lightboxImage = document.querySelector("[data-lightbox-image]");
    const lightboxCaption = document.querySelector("[data-lightbox-caption]");
    document.querySelectorAll("[data-lightbox]").forEach((trigger) => {
        trigger.addEventListener("click", () => {
            const image = trigger.querySelector("img");
            if (!lightbox || !lightboxImage || !image) return;
            lightboxImage.src = image.currentSrc || image.src;
            lightboxImage.alt = image.alt;
            lightboxImage.hidden = false;
            if (lightboxCaption) lightboxCaption.textContent = image.alt;
            lightbox.showModal();
        });
    });
    document.querySelector("[data-lightbox-close]")?.addEventListener("click", () => lightbox?.close());
    lightbox?.addEventListener("close", () => {
        if (lightboxImage) {
            lightboxImage.removeAttribute("src");
            lightboxImage.alt = "";
            lightboxImage.hidden = true;
        }
        if (lightboxCaption) lightboxCaption.textContent = "";
    });
    lightbox?.addEventListener("click", (event) => {
        if (event.target === lightbox) lightbox.close();
    });

    if ("IntersectionObserver" in window) {
        document.querySelectorAll(
            ".product-card, .operation-card, .stack-card, .journal-grid .content-card, .section-heading-copy, .footer-inner",
        ).forEach((element) => element.setAttribute("data-reveal", ""));
        const revealObserver = new IntersectionObserver((entries, observer) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                entry.target.classList.add("is-visible");
                observer.unobserve(entry.target);
            });
        }, { threshold: 0.14 });
        document.querySelectorAll("[data-reveal], .mask-reveal").forEach((element) => {
            revealObserver.observe(element);
        });

    } else {
        document.querySelectorAll("[data-reveal], .mask-reveal").forEach((element) => {
            element.classList.add("is-visible");
        });
    }

    const craftSection = document.querySelector(".craft-section");
    const sequenceArt = document.querySelector(".sequence-art");
    const sequenceProgress = document.querySelector(".sequence-progress span");
    const craftSteps = [...document.querySelectorAll(".craft-step")];
    const cinematicStage = document.querySelector("[data-cinematic-stage]");
    const cinematicPercent = document.querySelector("[data-cinematic-percent]");
    const analysisViewport = document.querySelector("[data-analysis-viewport]");
    const analysisCards = [...document.querySelectorAll("[data-analysis-card]")];
    const analysisPrev = document.querySelector("[data-analysis-prev]");
    const analysisNext = document.querySelector("[data-analysis-next]");

    if (craftSection && sequenceArt && craftSteps.length) {
        let frame;
        let manualRailScroll = false;
        let manualRailTimer = 0;

        const scrollAnalysisBy = (direction) => {
            if (!analysisViewport) return;
            manualRailScroll = true;
            window.clearTimeout(manualRailTimer);
            manualRailTimer = window.setTimeout(() => { manualRailScroll = false; }, 1800);
            const step = Math.max(260, Math.round(analysisViewport.clientWidth * 0.72));
            analysisViewport.scrollBy({ left: direction * step, behavior: reducedMotion ? "auto" : "smooth" });
        };

        analysisPrev?.addEventListener("click", () => scrollAnalysisBy(-1));
        analysisNext?.addEventListener("click", () => scrollAnalysisBy(1));

        const syncCraftSequence = () => {
            window.cancelAnimationFrame(frame);
            frame = window.requestAnimationFrame(() => {
                const travel = Math.max(craftSection.offsetHeight - window.innerHeight, 1);
                const progress = Math.max(0, Math.min(1, -craftSection.getBoundingClientRect().top / travel));
                sequenceArt.style.backgroundPosition = `${progress * 100}% 50%`;
                if (sequenceProgress) sequenceProgress.style.width = `${Math.max(12, progress * 100)}%`;

                if (cinematicStage && !reducedMotion && window.innerWidth > 760) {
                    const rx = (8 - progress * 14).toFixed(2);
                    const ry = (-12 + progress * 24).toFixed(2);
                    const scale = (0.95 + Math.sin(progress * Math.PI) * 0.06).toFixed(3);
                    cinematicStage.style.setProperty("--cin-rx", `${rx}deg`);
                    cinematicStage.style.setProperty("--cin-ry", `${ry}deg`);
                    cinematicStage.style.setProperty("--cin-scale", scale);
                }

                const activeIndex = Math.min(craftSteps.length - 1, Math.floor(progress * craftSteps.length));
                craftSteps.forEach((step, index) => {
                    step.classList.toggle("is-active", index === activeIndex);
                });

                if (analysisCards.length) {
                    const activeCard = Math.min(analysisCards.length - 1, Math.floor(progress * analysisCards.length));
                    if (cinematicPercent) {
                        cinematicPercent.textContent = `${String(activeCard + 1).padStart(2, "0")} / ${String(analysisCards.length).padStart(2, "0")}`;
                    }
                    analysisCards.forEach((card, index) => {
                        card.classList.toggle("is-active", index === activeCard);
                        const offset = index - activeCard;
                        card.style.setProperty("--card-ry", `${Math.max(-8, Math.min(8, offset * -4))}deg`);
                    });
                    if (analysisViewport && !manualRailScroll && window.innerWidth > 760) {
                        const maxScrollLeft = Math.max(0, analysisViewport.scrollWidth - analysisViewport.clientWidth);
                        if (maxScrollLeft > 0) {
                            analysisViewport.scrollLeft = Math.round(progress * maxScrollLeft);
                        }
                    }
                }
            });
        };
        window.addEventListener("scroll", syncCraftSequence, { passive: true });
        window.addEventListener("resize", syncCraftSequence);
        syncCraftSequence();
    }

    if (!reducedMotion) {
        document.querySelectorAll(".split-text").forEach((heading) => {
            heading.setAttribute("aria-label", heading.textContent);
            const walker = document.createTreeWalker(heading, NodeFilter.SHOW_TEXT);
            const textNodes = [];
            let charIndex = 0;
            while (walker.nextNode()) textNodes.push(walker.currentNode);
            textNodes.forEach((node) => {
                const fragment = document.createDocumentFragment();
                node.textContent.split(/(\s+)/).forEach((piece) => {
                    if (!piece) return;
                    if (/^\s+$/.test(piece)) {
                        fragment.append(document.createTextNode(piece));
                        return;
                    }
                    const word = document.createElement("span");
                    word.className = "split-word";
                    Array.from(piece).forEach((character) => {
                        const span = document.createElement("span");
                        span.className = "split-char";
                        span.setAttribute("aria-hidden", "true");
                        span.style.setProperty("--char-index", String(charIndex));
                        charIndex += 1;
                        span.textContent = character;
                        word.append(span);
                    });
                    fragment.append(word);
                });
                node.replaceWith(fragment);
            });
        });

        const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ";
        document.querySelectorAll("[data-scramble]").forEach((element) => {
            const textNodes = [...element.childNodes].filter(
                (node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim(),
            );
            if (!textNodes.length) return;
            const originals = textNodes.map((node) => node.textContent);
            let frame;
            const restore = () => {
                textNodes.forEach((node, idx) => {
                    node.textContent = originals[idx];
                });
            };
            element.addEventListener("pointerenter", () => {
                window.cancelAnimationFrame(frame);
                const start = performance.now();
                const scramble = (now) => {
                    const progress = Math.min((now - start) / 360, 1);
                    textNodes.forEach((node, idx) => {
                        const original = originals[idx];
                        const stableCount = Math.floor(original.length * progress);
                        node.textContent = Array.from(original, (character, index) => {
                            if (/\s/.test(character) || index < stableCount) return character;
                            return alphabet[Math.floor(Math.random() * alphabet.length)];
                        }).join("");
                    });
                    if (progress < 1) frame = window.requestAnimationFrame(scramble);
                    else restore();
                };
                frame = window.requestAnimationFrame(scramble);
            });
            element.addEventListener("pointerleave", () => {
                window.cancelAnimationFrame(frame);
                restore();
            });
        });
    }

    const productDetail = document.querySelector(".product-detail");
    const stickyBuyBar = document.querySelector(".sticky-buy-bar");
    const mainAddButton = document.querySelector(".product-detail-add");
    if (productDetail && stickyBuyBar && mainAddButton && "IntersectionObserver" in window) {
        const stickyObserver = new IntersectionObserver(([entry]) => {
            stickyBuyBar.classList.toggle("is-visible", !entry.isIntersecting);
        }, { threshold: 0 });
        stickyObserver.observe(mainAddButton);
    }

    const introCarousel = document.querySelector("[data-intro-carousel]");
    if (introCarousel) {
        const viewport = introCarousel.querySelector("[data-carousel-viewport]");
        const slides = Array.from(introCarousel.querySelectorAll("[data-carousel-slide]"));
        const dots = Array.from(introCarousel.querySelectorAll("[data-carousel-dot]"));
        const prevBtn = introCarousel.querySelector("[data-carousel-prev]");
        const nextBtn = introCarousel.querySelector("[data-carousel-next]");
        const counter = introCarousel.querySelector("[data-carousel-counter]");
        let activeIndex = 0;
        let autoTimer = 0;
        let scrollSyncTimer = 0;

        const formatNum = (n) => String(n).padStart(2, "0");

        const updateIndicators = (index) => {
            activeIndex = ((index % slides.length) + slides.length) % slides.length;
            slides.forEach((slide, idx) => slide.classList.toggle("is-active", idx === activeIndex));
            dots.forEach((dot, idx) => {
                const isCurrent = idx === activeIndex;
                dot.classList.toggle("is-active", isCurrent);
                dot.setAttribute("aria-selected", String(isCurrent));
            });
            if (counter) counter.textContent = `${formatNum(activeIndex + 1)} / ${formatNum(slides.length)}`;
        };

        const goToSlide = (index) => {
            if (!viewport || !slides.length) return;
            const target = ((index % slides.length) + slides.length) % slides.length;
            updateIndicators(target);
            const targetSlide = slides[target];
            const maxScroll = Math.max(0, viewport.scrollWidth - viewport.clientWidth);
            const left = Math.min(targetSlide.offsetLeft, maxScroll);
            viewport.scrollTo({
                left: target === 0 ? 0 : left,
                behavior: reducedMotion ? "auto" : "smooth",
            });
        };

        const stopAuto = () => {
            if (autoTimer) {
                window.clearInterval(autoTimer);
                autoTimer = 0;
            }
        };

        const startAuto = () => {
            if (reducedMotion || autoTimer || slides.length < 2) return;
            autoTimer = window.setInterval(() => {
                goToSlide(activeIndex + 1);
            }, 3400);
        };

        prevBtn?.addEventListener("click", () => {
            stopAuto();
            goToSlide(activeIndex - 1);
            startAuto();
        });
        nextBtn?.addEventListener("click", () => {
            stopAuto();
            goToSlide(activeIndex + 1);
            startAuto();
        });
        dots.forEach((dot) => {
            dot.addEventListener("click", () => {
                stopAuto();
                goToSlide(Number(dot.dataset.carouselDot || 0));
                startAuto();
            });
        });

        viewport?.addEventListener("scroll", () => {
            window.clearTimeout(scrollSyncTimer);
            scrollSyncTimer = window.setTimeout(() => {
                const scrollLeft = viewport.scrollLeft;
                let nearest = 0;
                let minDist = Infinity;
                slides.forEach((slide, idx) => {
                    const dist = Math.abs(slide.offsetLeft - scrollLeft);
                    if (dist < minDist) {
                        minDist = dist;
                        nearest = idx;
                    }
                });
                updateIndicators(nearest);
            }, 90);
        }, { passive: true });

        introCarousel.addEventListener("pointerenter", stopAuto);
        introCarousel.addEventListener("pointerleave", startAuto);
        introCarousel.addEventListener("focusin", stopAuto);
        introCarousel.addEventListener("focusout", startAuto);
        startAuto();
    }

    const heroVideo = document.querySelector("[data-hero-video]");
    const heroAudioToggle = document.querySelector("[data-hero-audio-toggle]");
    if (heroVideo && heroAudioToggle) {
        const heroAudioLabel = heroAudioToggle.querySelector("[data-hero-audio-label]");
        let userMutedExplicitly = false;

        const syncHeroAudioUI = () => {
            const isUnmuted = !heroVideo.muted;
            heroAudioToggle.classList.toggle("is-unmuted", isUnmuted);
            heroAudioToggle.setAttribute("aria-pressed", String(isUnmuted));
            heroAudioToggle.setAttribute(
                "aria-label",
                isUnmuted ? "Silenciar video de inicio" : "Activar sonido del video de inicio",
            );
            if (heroAudioLabel) {
                heroAudioLabel.textContent = isUnmuted ? "Silenciar" : "Activar sonido";
            }
        };

        const enableHeroAudio = async () => {
            heroVideo.muted = false;
            heroVideo.volume = 0.75;
            syncHeroAudioUI();
            try {
                await heroVideo.play();
            } catch {
                heroVideo.muted = true;
                heroVideo.play().catch(() => {});
            }
            syncHeroAudioUI();
        };

        const unlockOnFirstInteraction = (event) => {
            if (userMutedExplicitly) return;
            if (heroAudioToggle.contains(event.target)) return;
            enableHeroAudio();
        };

        heroAudioToggle.addEventListener("click", () => {
            if (heroVideo.muted) {
                userMutedExplicitly = false;
                enableHeroAudio();
            } else {
                userMutedExplicitly = true;
                heroVideo.muted = true;
                syncHeroAudioUI();
            }
        });

        enableHeroAudio();
        window.addEventListener("pointerdown", unlockOnFirstInteraction, { once: true, passive: true });
        window.addEventListener("keydown", unlockOnFirstInteraction, { once: true });
    }

    // Lenis Smooth Scrolling (auto-hospedado compatible con CSP)
    let lenis = null;
    if (
        !reducedMotion
        && typeof window.Lenis === "function"
        && !document.body.classList.contains("is-control-panel")
    ) {
        lenis = new window.Lenis({
            lerp: 0.085,
            smoothWheel: true,
            wheelMultiplier: 0.95,
            touchMultiplier: 1.4,
        });
        window.MauricioLenis = lenis;

        const rafLenis = (time) => {
            lenis.raf(time);
            window.requestAnimationFrame(rafLenis);
        };
        window.requestAnimationFrame(rafLenis);

        // Pausar Lenis mientras haya un diálogo modal abierto
        [drawer, lightbox, chatPanel].forEach((dialogEl) => {
            if (!dialogEl) return;
            const obs = new MutationObserver(() => {
                const anyOpen = [drawer, lightbox, chatPanel].some((d) => d && d.open);
                if (anyOpen) lenis.stop();
                else lenis.start();
            });
            obs.observe(dialogEl, { attributes: true, attributeFilter: ["open"] });
        });

        // Enlaces internos (#ancla) con desplazamiento Lenis
        document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
            const targetId = anchor.getAttribute("href");
            if (!targetId || targetId === "#") return;
            anchor.addEventListener("click", (event) => {
                const targetEl = document.querySelector(targetId);
                if (!targetEl) return;
                event.preventDefault();
                lenis.scrollTo(targetEl, { offset: -88 });
            });
        });

        document.querySelector("[data-scroll-top]")?.addEventListener("click", (event) => {
            event.preventDefault();
            lenis.scrollTo(0);
        });
    }

    // Botones magnéticos (respuesta física suave al puntero)
    if (!reducedMotion && window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
        const magneticSelectors = [
            "[data-magnetic]",
            ".button-paper",
            ".button-dark",
            ".nav-contact",
            ".footer-cta",
            ".cinematic-rail-btn",
            ".hero-audio-toggle",
        ].join(", ");

        document.querySelectorAll(magneticSelectors).forEach((el) => {
            el.classList.add("is-magnetic");
            const strength = Number.parseFloat(el.dataset.magneticStrength || "0.26");
            const maxShift = 10;

            el.addEventListener("pointermove", (event) => {
                const rect = el.getBoundingClientRect();
                const relX = event.clientX - rect.left - rect.width / 2;
                const relY = event.clientY - rect.top - rect.height / 2;
                const tx = Math.max(-maxShift, Math.min(maxShift, relX * strength));
                const ty = Math.max(-maxShift, Math.min(maxShift, relY * strength));
                el.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0)`;
            });

            el.addEventListener("pointerleave", () => {
                el.style.transform = "";
            });
        });
    }

    renderCart();
})();
