(() => {
    const roots = document.querySelectorAll("[data-live-chat]");
    if (!roots.length) return;

    const getCsrfToken = (form) => {
        const input = form ? form.querySelector('input[name="csrfmiddlewaretoken"]') : null;
        if (input && input.value) return input.value;
        const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? decodeURIComponent(match[1]) : "";
    };

    const createReceiptSvg = (isRead) => {
        const ns = "http://www.w3.org/2000/svg";
        const svg = document.createElementNS(ns, "svg");
        svg.setAttribute("viewBox", "0 0 24 24");
        svg.setAttribute("fill", "none");
        svg.setAttribute("stroke", "currentColor");
        svg.setAttribute("stroke-width", "2.1");
        svg.setAttribute("stroke-linecap", "round");
        svg.setAttribute("stroke-linejoin", "round");
        svg.setAttribute("aria-hidden", "true");
        const p1 = document.createElementNS(ns, "path");
        if (isRead) {
            p1.setAttribute("d", "M18 6 7 17l-5-5");
            const p2 = document.createElementNS(ns, "path");
            p2.setAttribute("d", "m22 10-7.5 7.5L13 16");
            svg.appendChild(p1);
            svg.appendChild(p2);
        } else {
            p1.setAttribute("d", "M20 6 9 17l-5-5");
            svg.appendChild(p1);
        }
        return svg;
    };

    const createCheckSvg = () => createReceiptSvg(false);

    roots.forEach((root) => {
        const apiUrl = root.dataset.apiUrl;
        const ownOrigin = root.dataset.ownOrigin || "cliente";
        const pollMs = Math.max(1500, parseInt(root.dataset.pollMs || "2500", 10));

        const stream = root.querySelector("[data-chat-stream]");
        const form = root.querySelector("[data-chat-composer-form]");
        const textarea = root.querySelector("[data-chat-input]");
        const sendBtn = root.querySelector("[data-chat-send]");
        const errorBox = root.querySelector("[data-chat-error]");
        const emptyHint = root.querySelector("[data-chat-empty]");
        const liveIndicator = root.querySelector("[data-chat-live]");
        const liveText = root.querySelector("[data-chat-live-text]");
        const countNodes = document.querySelectorAll("[data-chat-count-label]");
        const statusNodes = document.querySelectorAll("[data-chat-status-pill]");

        if (!apiUrl || !stream) return;

        let lastId = parseInt(root.dataset.lastId || "0", 10) || 0;
        const renderedIds = new Set();
        stream.querySelectorAll("[data-msg-id]").forEach((el) => {
            const id = parseInt(el.dataset.msgId || "0", 10);
            if (id > 0) {
                renderedIds.add(id);
                if (id > lastId) lastId = id;
            }
        });

        const scrollToBottom = (force = false) => {
            const distance = stream.scrollHeight - stream.scrollTop - stream.clientHeight;
            if (force || distance < 140) {
                stream.scrollTop = stream.scrollHeight;
            }
        };

        const autoResize = () => {
            if (!textarea) return;
            textarea.style.height = "auto";
            textarea.style.height = `${Math.min(textarea.scrollHeight, 160)}px`;
        };

        const updateHeaderMeta = (estado, estadoLabel, totalRespuestas) => {
            if (estado && estadoLabel) {
                statusNodes.forEach((node) => {
                    node.dataset.status = estado;
                    node.textContent = estadoLabel;
                });
            }
            if (typeof totalRespuestas === "number") {
                const suffix = totalRespuestas === 1 ? "respuesta" : "respuestas";
                countNodes.forEach((node) => {
                    node.textContent = `${totalRespuestas} ${suffix}`;
                });
            }
        };

        const buildMessageNode = (msg) => {
            const isOwn = msg.origen === ownOrigin;
            const row = document.createElement("div");
            row.className = `chat-msg-row ${isOwn ? "is-own" : "is-peer"}`;
            row.dataset.msgId = String(msg.id);

            const avatar = document.createElement("span");
            avatar.className = "chat-msg-avatar";
            avatar.setAttribute("aria-hidden", "true");
            avatar.textContent = msg.iniciales || (isOwn ? "TU" : "ID");

            const bubble = document.createElement("article");
            bubble.className = "chat-msg-bubble";

            const header = document.createElement("header");
            header.className = "chat-msg-header";

            const sender = document.createElement("span");
            sender.className = "chat-msg-sender";
            sender.textContent = isOwn
                ? (ownOrigin === "cliente" ? "Tú" : (msg.autor || "Equipo"))
                : (msg.origen === "equipo" ? "Equipo Impulso Digital" : (msg.autor || "Cliente"));

            const badge = document.createElement("span");
            badge.className = "chat-msg-badge";
            badge.textContent = msg.canal_label || msg.origen_label || "Plataforma";

            header.appendChild(sender);
            header.appendChild(badge);

            const body = document.createElement("div");
            body.className = "chat-msg-body";
            body.textContent = msg.cuerpo || "";

            const footer = document.createElement("footer");
            footer.className = "chat-msg-footer";

            if (msg.enviado_por_correo) {
                const mailTag = document.createElement("span");
                mailTag.className = "chat-mail-tag";
                mailTag.appendChild(createCheckSvg());
                mailTag.appendChild(document.createTextNode("Correo enviado"));
                footer.appendChild(mailTag);
            }

            const timeEl = document.createElement("time");
            if (msg.creado_iso) timeEl.setAttribute("datetime", msg.creado_iso);
            timeEl.textContent = msg.creado_fmt || "";
            footer.appendChild(timeEl);

            if (isOwn) {
                const receipt = document.createElement("span");
                receipt.className = `chat-receipt${msg.leido ? " is-read" : ""}`;
                receipt.dataset.receiptFor = String(msg.id);
                receipt.appendChild(createReceiptSvg(Boolean(msg.leido)));
                receipt.appendChild(document.createTextNode(msg.leido ? "Leído" : "Entregado"));
                footer.appendChild(receipt);
            }

            bubble.appendChild(header);
            bubble.appendChild(body);
            bubble.appendChild(footer);

            row.appendChild(avatar);
            row.appendChild(bubble);
            return row;
        };

        const playNotificationChime = () => {
            if (soundMuted) return;
            try {
                const AudioCtx = window.AudioContext || window.webkitAudioContext;
                if (!AudioCtx) return;
                const ctx = new AudioCtx();
                const now = ctx.currentTime;
                [587.33, 880].forEach((freq, idx) => {
                    const osc = ctx.createOscillator();
                    const gain = ctx.createGain();
                    osc.type = "sine";
                    osc.frequency.setValueAtTime(freq, now + idx * 0.09);
                    gain.gain.setValueAtTime(0.001, now + idx * 0.09);
                    gain.gain.exponentialRampToValueAtTime(0.08, now + idx * 0.09 + 0.02);
                    gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.09 + 0.22);
                    osc.connect(gain);
                    gain.connect(ctx.destination);
                    osc.start(now + idx * 0.09);
                    osc.stop(now + idx * 0.09 + 0.24);
                });
                window.setTimeout(() => ctx.close().catch(() => {}), 500);
            } catch (_err) {
                // Ignorar si el navegador aún requiere interacción previa del usuario
            }
        };

        const baseTitle = document.title;
        let unreadCount = 0;
        let soundMuted = false;
        try {
            soundMuted = window.localStorage.getItem("impulso_chat_muted") === "1";
        } catch (_err) {}

        const chatHeader = root.querySelector(".studio-chat-header");
        if (chatHeader && !chatHeader.querySelector("[data-chat-sound-toggle]")) {
            const soundBtn = document.createElement("button");
            soundBtn.type = "button";
            soundBtn.dataset.chatSoundToggle = "1";
            soundBtn.style.cssText =
                "display:inline-flex;align-items:center;gap:6px;padding:0.35rem 0.72rem;border-radius:999px;border:1px solid rgba(255,255,255,0.22);background:rgba(255,255,255,0.08);color:inherit;font-size:0.78rem;font-weight:600;cursor:pointer;";
            const syncSoundBtn = () => {
                soundBtn.textContent = soundMuted ? "Sonido: Silenciado" : "Sonido: Activo";
                soundBtn.setAttribute("aria-pressed", String(!soundMuted));
            };
            soundBtn.addEventListener("click", () => {
                soundMuted = !soundMuted;
                try {
                    window.localStorage.setItem("impulso_chat_muted", soundMuted ? "1" : "0");
                } catch (_err) {}
                syncSoundBtn();
                if (!soundMuted) playNotificationChime();
            });
            syncSoundBtn();
            chatHeader.appendChild(soundBtn);
        }

        const appendMessages = (mensajes, forceScroll = false) => {
            if (!Array.isArray(mensajes) || !mensajes.length) return;
            let added = false;
            let peerAdded = 0;
            mensajes.forEach((msg) => {
                if (!msg || renderedIds.has(msg.id)) return;
                renderedIds.add(msg.id);
                if (msg.id > lastId) lastId = msg.id;
                if (emptyHint) emptyHint.hidden = true;
                stream.appendChild(buildMessageNode(msg));
                added = true;
                if (msg.origen !== ownOrigin) peerAdded += 1;
            });
            if (added) {
                root.dataset.lastId = String(lastId);
                scrollToBottom(forceScroll);
            }
            if (peerAdded > 0) {
                playNotificationChime();
                if (document.hidden) {
                    unreadCount += peerAdded;
                    document.title = `(${unreadCount}) ${baseTitle}`;
                }
            }
        };

        const setLiveState = (state, label) => {
            if (!liveIndicator || !liveText) return;
            liveIndicator.classList.toggle("is-syncing", state === "syncing");
            liveIndicator.classList.toggle("is-offline", state === "offline");
            liveText.textContent = label;
        };

        const syncReadReceipts = (leidosIds) => {
            if (!Array.isArray(leidosIds) || !leidosIds.length) return;
            const readSet = new Set(leidosIds.map(String));
            stream.querySelectorAll("[data-receipt-for]").forEach((node) => {
                if (readSet.has(node.dataset.receiptFor) && !node.classList.contains("is-read")) {
                    node.classList.add("is-read");
                    node.textContent = "";
                    node.appendChild(createReceiptSvg(true));
                    node.appendChild(document.createTextNode("Leído"));
                }
            });
        };

        let polling = false;
        let sending = false;
        let timerId = null;

        const pollOnce = async () => {
            if (polling || document.hidden) return;
            polling = true;
            try {
                const sep = apiUrl.includes("?") ? "&" : "?";
                const resp = await fetch(`${apiUrl}${sep}after=${lastId}`, {
                    headers: { Accept: "application/json", "X-Requested-With": "XMLHttpRequest" },
                    credentials: "same-origin",
                });
                const contentType = resp.headers.get("content-type") || "";
                if (resp.redirected || !contentType.includes("application/json")) {
                    if (timerId) {
                        clearInterval(timerId);
                        timerId = null;
                    }
                    setLiveState("offline", "Sesión expirada. Recarga la página.");
                    return;
                }
                if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
                const data = await resp.json();
                appendMessages(data.mensajes, false);
                syncReadReceipts(data.leidos_ids);
                updateHeaderMeta(data.estado, data.estado_label, data.total_respuestas);
                setLiveState("online", "Tiempo real activo");
            } catch (_err) {
                setLiveState("offline", "Reconectando...");
            } finally {
                polling = false;
            }
        };

        const startPolling = () => {
            if (timerId) clearInterval(timerId);
            timerId = window.setInterval(pollOnce, pollMs);
        };

        document.addEventListener("visibilitychange", () => {
            if (!document.hidden) {
                unreadCount = 0;
                document.title = baseTitle;
                pollOnce();
            }
        });
        window.addEventListener("focus", () => {
            unreadCount = 0;
            document.title = baseTitle;
        });

        if (textarea) {
            textarea.addEventListener("input", autoResize);
            textarea.addEventListener("keydown", (ev) => {
                if (ev.key === "Enter" && !ev.shiftKey) {
                    ev.preventDefault();
                    if (form && textarea.value.trim()) {
                        form.requestSubmit();
                    }
                }
            });
            autoResize();
        }

        if (form && textarea) {
            form.addEventListener("submit", async (ev) => {
                ev.preventDefault();
                if (sending) return;
                const cuerpo = textarea.value.trim();
                if (!cuerpo) {
                    if (errorBox) {
                        errorBox.textContent = "Escribe un mensaje antes de enviar.";
                        errorBox.hidden = false;
                    }
                    textarea.focus();
                    return;
                }
                if (errorBox) {
                    errorBox.textContent = "";
                    errorBox.hidden = true;
                }
                sending = true;
                if (sendBtn) sendBtn.disabled = true;
                setLiveState("syncing", "Enviando...");

                const payload = { cuerpo };
                const canalField = form.querySelector('[name="canal_entrega"]');
                const correoField = form.querySelector('[name="enviar_correo"]');
                if (canalField) payload.canal_entrega = canalField.value;
                if (correoField) payload.enviar_correo = Boolean(correoField.checked);

                try {
                    const resp = await fetch(apiUrl, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                            Accept: "application/json",
                            "X-CSRFToken": getCsrfToken(form),
                            "X-Requested-With": "XMLHttpRequest",
                        },
                        credentials: "same-origin",
                        body: JSON.stringify(payload),
                    });
                    const contentType = resp.headers.get("content-type") || "";
                    if (resp.redirected || !contentType.includes("application/json")) {
                        throw new Error("Tu sesión expiró o no tienes permiso. Recarga la página e inténtalo de nuevo.");
                    }
                    const data = await resp.json();
                    if (!resp.ok) {
                        throw new Error(data.error || "No se pudo enviar el mensaje.");
                    }
                    if (data.mensaje) {
                        appendMessages([data.mensaje], true);
                    }
                    updateHeaderMeta(data.estado, data.estado_label, data.total_respuestas);
                    textarea.value = "";
                    autoResize();
                    textarea.focus();
                    setLiveState("online", "Tiempo real activo");
                } catch (err) {
                    if (errorBox) {
                        errorBox.textContent = err.message || "Error de conexión al enviar.";
                        errorBox.hidden = false;
                    }
                    setLiveState("offline", "Error al enviar");
                } finally {
                    sending = false;
                    if (sendBtn) sendBtn.disabled = false;
                }
            });
        }

        scrollToBottom(true);
        startPolling();
    });
})();
