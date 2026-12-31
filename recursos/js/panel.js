(() => {
    const layout = document.querySelector("[data-panel-layout]");
    if (!layout) return;

    const toggle = layout.querySelector("[data-panel-toggle]");
    const closeButtons = layout.querySelectorAll("[data-panel-close]");
    const mobileQuery = window.matchMedia("(max-width: 900px)");

    function setSidebar(open, moveFocus = false) {
        const mobile = mobileQuery.matches;
        layout.classList.toggle("is-sidebar-open", mobile && open);
        layout.classList.toggle("is-sidebar-collapsed", !mobile && !open);
        toggle?.setAttribute("aria-expanded", String(open));
        toggle?.setAttribute("aria-label", open ? "Contraer navegación" : "Expandir navegación");
        if (moveFocus && mobile && open) {
            layout.querySelector(".panel-sidebar-close")?.focus();
        } else if (moveFocus && mobile) {
            toggle?.focus();
        }
    }

    toggle?.addEventListener("click", () => {
        const expanded = toggle.getAttribute("aria-expanded") === "true";
        setSidebar(!expanded, true);
    });
    closeButtons.forEach((button) => button.addEventListener("click", () => setSidebar(false, true)));
    layout.querySelectorAll(".dash-nav a").forEach((link) => {
        link.addEventListener("click", () => {
            if (mobileQuery.matches) setSidebar(false, true);
        });
    });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && layout.classList.contains("is-sidebar-open")) {
            setSidebar(false, true);
        }
    });
    mobileQuery.addEventListener("change", () => setSidebar(!mobileQuery.matches));
    setSidebar(!mobileQuery.matches);

    // Validación preventiva de tamaño de archivos (evita error 413 Payload Too Large de Cloudflare)
    const MAX_UPLOAD_BYTES_DEFAULT = 95 * 1024 * 1024;
    const formatMb = (bytes) => `${(bytes / (1024 * 1024)).toFixed(1)} MB`;

    function clearUploadError(container) {
        const prev = container.querySelector("[data-upload-error]");
        if (prev) prev.remove();
    }

    function showUploadError(form, targetInput, mensaje) {
        clearUploadError(form);
        const errorBox = document.createElement("div");
        errorBox.className = "panel-form-errors panel-upload-error";
        errorBox.setAttribute("role", "alert");
        errorBox.dataset.uploadError = "true";
        errorBox.textContent = mensaje;
        const field = targetInput?.closest(".panel-form-field") || form;
        if (field === form) {
            form.prepend(errorBox);
        } else {
            field.append(errorBox);
        }
        errorBox.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    function validateFileInput(input) {
        const maxBytes = Number(input.dataset.maxBytes) || MAX_UPLOAD_BYTES_DEFAULT;
        const maxMb = Math.round(maxBytes / (1024 * 1024));
        const files = Array.from(input.files || []);
        for (const file of files) {
            if (file.size > maxBytes) {
                return `El archivo «${file.name}» pesa ${formatMb(file.size)} y supera el máximo permitido de ${maxMb} MB. Comprímelo o elige un archivo más ligero antes de enviarlo.`;
            }
        }
        return "";
    }

    function validateFormUploads(form) {
        const inputs = Array.from(form.querySelectorAll('input[type="file"]'));
        if (!inputs.length) return true;
        clearUploadError(form);
        let totalBytes = 0;
        let firstInput = inputs[0];
        for (const input of inputs) {
            const msg = validateFileInput(input);
            if (msg) {
                input.value = "";
                showUploadError(form, input, msg);
                input.focus();
                return false;
            }
            for (const file of Array.from(input.files || [])) {
                totalBytes += file.size;
            }
        }
        if (totalBytes > MAX_UPLOAD_BYTES_DEFAULT) {
            showUploadError(
                form,
                firstInput,
                `El peso total de los archivos adjuntos (${formatMb(totalBytes)}) supera el límite máximo permitido de 95 MB. Reduce o divide la carga antes de enviar.`,
            );
            return false;
        }
        return true;
    }

    document.querySelectorAll('input[type="file"]').forEach((input) => {
        if (!input.dataset.maxBytes) {
            input.dataset.maxBytes = String(MAX_UPLOAD_BYTES_DEFAULT);
        }
        input.addEventListener("change", () => {
            const form = input.closest("form");
            if (!form) return;
            clearUploadError(form);
            const msg = validateFileInput(input);
            if (msg) {
                input.value = "";
                showUploadError(form, input, msg);
            }
        });
    });

    document.querySelectorAll("form").forEach((form) => {
        if (form.querySelector('input[type="file"]')) {
            form.addEventListener("submit", (event) => {
                if (!validateFormUploads(form)) {
                    event.preventDefault();
                    event.stopImmediatePropagation();
                }
            }, true);
        }
    });

    document.querySelectorAll("[data-loading-form]").forEach((form) => {
        form.addEventListener("submit", () => {
            const button = form.querySelector("[data-loading-submit]");
            if (!button) return;
            if (!button.dataset.originalLabel) {
                button.dataset.originalLabel = button.textContent;
            }
            const rect = button.getBoundingClientRect();
            if (rect.width > 0) {
                button.style.minWidth = `${Math.ceil(rect.width)}px`;
            }
            button.disabled = true;
            button.setAttribute("aria-busy", "true");
            button.textContent = button.dataset.loadingLabel || "Procesando…";
        });
    });

    window.addEventListener("pageshow", () => {
        document.querySelectorAll("[data-loading-submit]").forEach((button) => {
            button.disabled = false;
            button.removeAttribute("aria-busy");
            if (button.dataset.originalLabel) {
                button.textContent = button.dataset.originalLabel;
            }
        });
    });

    const topbar = layout.querySelector("[data-panel-topbar]");
    if (topbar) {
        let frame = 0;
        const syncTopbar = () => {
            frame = 0;
            const scrollY = window.scrollY || window.pageYOffset || 0;
            topbar.classList.toggle("is-scrolled", scrollY > 18);
            const scrollable = Math.max(document.documentElement.scrollHeight - window.innerHeight, 1);
            const progress = Math.max(0, Math.min(1, scrollY / scrollable));
            topbar.style.setProperty("--panel-scroll-progress", progress.toFixed(4));
        };
        const scheduleSync = () => {
            if (!frame) frame = window.requestAnimationFrame(syncTopbar);
        };
        window.addEventListener("scroll", scheduleSync, { passive: true });
        window.addEventListener("resize", scheduleSync, { passive: true });
        syncTopbar();
    }

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!reducedMotion && window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
        const bindGlow = (element) => {
            if (!element) return;
            element.addEventListener("pointermove", (event) => {
                const bounds = element.getBoundingClientRect();
                const x = ((event.clientX - bounds.left) / Math.max(bounds.width, 1)) * 100;
                const y = ((event.clientY - bounds.top) / Math.max(bounds.height, 1)) * 100;
                element.style.setProperty("--px", `${x.toFixed(1)}%`);
                element.style.setProperty("--py", `${y.toFixed(1)}%`);
            });
        };
        bindGlow(layout.querySelector(".dash-sidebar"));
        bindGlow(layout.querySelector(".dash-welcome"));
        bindGlow(layout.querySelector(".panel-page-heading"));
    }
})();
