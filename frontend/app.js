/* ==========================================================================
   app.js - shared helpers used by every page.
   Load order on each page: config.js -> team-logo.js -> app.js -> page.js
   Everything is exposed on a single global `PL` object to keep pages tidy.
   ========================================================================== */
(function () {
    "use strict";

    const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

    const prefersReducedMotion =
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    /* ---------------------------------------------------------------
       Data helpers
       --------------------------------------------------------------- */

    // Fetch JSON from the FastAPI backend. Throws on any non-2xx response.
    async function api(path) {
        const response = await fetch(`${API_BASE}${path}`);

        if (!response.ok) {
            const error = new Error(`Request failed (${response.status})`);
            error.status = response.status;
            throw error;
        }

        return response.json();
    }

    // Escape any API/user text before it goes into innerHTML.
    function esc(value) {
        return String(value ?? "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    // Format numbers; null/undefined become an en dash.
    function fmt(value, decimals = 0) {
        if (value === null || value === undefined || value === "") {
            return "\u2013";
        }

        const number = Number(value);

        if (Number.isNaN(number)) {
            return esc(value);
        }

        return number.toLocaleString("en-GB", {
            minimumFractionDigits: decimals,
            maximumFractionDigits: decimals
        });
    }

    function playerName(player) {
        return (
            player.known_as ||
            [player.first_name, player.last_name].filter(Boolean).join(" ") ||
            "Unknown player"
        );
    }

    /* ---------------------------------------------------------------
       Icons (inline SVG, Lucide paths) - no icon font download
       --------------------------------------------------------------- */
    const ICONS = {
        trophy: '<path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/>',
        target: '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
        goal: '<circle cx="12" cy="12" r="10"/><path d="m12 7 4 3-1.5 4.5h-5L8 10z"/>',
        calendar: '<rect width="18" height="18" x="3" y="4" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
        users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
        search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
        arrowLeft: '<path d="m12 19-7-7 7-7M19 12H5"/>',
        arrowRight: '<path d="M5 12h14M12 5l7 7-7 7"/>',
        menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
        close: '<path d="M18 6 6 18M6 6l12 12"/>',
        alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4M12 17h.01"/>',
        inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
        refresh: '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
        sort: '<path d="m21 16-4 4-4-4M17 20V4M3 8l4-4 4 4M7 4v16"/>',
        activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
        shield: '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
        clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
        spark: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>'
    };

    function icon(name, size = 16) {
        return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICONS[name] || ""}</svg>`;
    }

    /* ---------------------------------------------------------------
       Club crests - reuses the `teamLogos` map from team-logo.js.
       Unknown clubs get a monogram so layout never shifts.
       --------------------------------------------------------------- */
    function initials(name) {
        return String(name || "?")
            .replace(/[^A-Za-z\s']/g, "")
            .split(/\s+/)
            .filter(Boolean)
            .map(word => word[0])
            .join("")
            .slice(0, 3)
            .toUpperCase() || "?";
    }

    function crest(teamName, { size = "", label = "", shortName = "", lazy = true } = {}) {
        const logos = typeof teamLogos !== "undefined" ? teamLogos : {};
        const url = logos[teamName];
        const sizeClass = size ? `crest-${size}` : "";
        const alt = label ? esc(label) : "";

        if (url) {
            // width/height reserve space; onerror swaps in the monogram.
            return `<img src="${esc(url)}" alt="${alt}" class="crest ${sizeClass}" width="40" height="40" ${lazy ? 'loading="lazy"' : ""} decoding="async" data-fallback="${esc(shortName || initials(teamName))}">`;
        }

        return `<span class="crest crest-fallback ${sizeClass}" ${alt ? `role="img" aria-label="${alt}"` : 'aria-hidden="true"'}>${esc(shortName || initials(teamName))}</span>`;
    }

    // Replace any crest image that fails to load with its monogram.
    document.addEventListener("error", event => {
        const img = event.target;

        if (!(img instanceof HTMLImageElement) || !img.classList.contains("crest")) {
            return;
        }

        const fallback = document.createElement("span");
        fallback.className = img.className + " crest-fallback";
        fallback.textContent = img.dataset.fallback || "?";

        if (img.alt) {
            fallback.setAttribute("role", "img");
            fallback.setAttribute("aria-label", img.alt);
        } else {
            fallback.setAttribute("aria-hidden", "true");
        }

        img.replaceWith(fallback);
    }, true);

    /* ---------------------------------------------------------------
       Form guide ("W-D-L-W-W") -> coloured pills
       --------------------------------------------------------------- */
    const FORM_LABELS = { W: "Win", D: "Draw", L: "Loss" };

    function formPills(form, limit = 5) {
        const results = String(form || "")
            .split("-")
            .map(result => result.trim().toUpperCase())
            .filter(result => FORM_LABELS[result])
            .slice(-limit);

        if (!results.length) {
            return '<span class="dim">\u2013</span>';
        }

        const label = `Form, oldest to latest: ${results.map(r => FORM_LABELS[r]).join(", ")}`;

        return `<span class="form-list" role="img" aria-label="${label}">${results
            .map(r => `<span class="form-pill form-${r}" aria-hidden="true">${r}</span>`)
            .join("")}</span>`;
    }

    /* ---------------------------------------------------------------
       Loading / empty / error states
       --------------------------------------------------------------- */
    function stateHTML({ kind = "empty", title, message = "", retry = false }) {
        const iconName = kind === "error" ? "alert" : "inbox";

        return `
            <div class="state state-${kind}" role="${kind === "error" ? "alert" : "status"}">
                <span class="state-icon">${icon(iconName, 22)}</span>
                <h3>${esc(title)}</h3>
                ${message ? `<p>${esc(message)}</p>` : ""}
                ${retry ? `<button type="button" class="btn-x btn-primary-x" data-retry>${icon("refresh")} Try again</button>` : ""}
            </div>
        `;
    }

    // Render a state into `container`. For table bodies pass `colspan`.
    function renderState(container, options) {
        const html = stateHTML({ ...options, retry: Boolean(options.onRetry) });

        container.innerHTML = options.colspan
            ? `<tr><td colspan="${options.colspan}" class="p-0">${html}</td></tr>`
            : html;

        if (options.onRetry) {
            container.querySelector("[data-retry]").addEventListener("click", options.onRetry);
        }
    }

    function errorMessage(error) {
        return error && error.status === 404
            ? "We couldn't find that record. It may have been removed."
            : "The analytics API didn't respond. Check that the backend is running, then try again.";
    }

    function skeletonRows(columns, rows = 8) {
        const cell = '<td><span class="skeleton skeleton-text"></span></td>';

        return Array.from({ length: rows }, () =>
            `<tr aria-hidden="true">${cell.repeat(columns)}</tr>`
        ).join("");
    }

    /* ---------------------------------------------------------------
       Motion helpers
       --------------------------------------------------------------- */

    // Animate a number from 0 to `value`. Respects reduced motion.
    function countUp(element, value, decimals = 0, suffix = "") {
        if (!element) {
            return;
        }

        const target = Number(value);

        if (Number.isNaN(target) || prefersReducedMotion) {
            element.textContent = `${fmt(value, decimals)}${suffix}`;
            return;
        }

        const duration = 900;
        const start = performance.now();

        function frame(now) {
            const progress = Math.min((now - start) / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);

            element.textContent = `${fmt(target * eased, decimals)}${suffix}`;

            if (progress < 1) {
                requestAnimationFrame(frame);
            }
        }

        requestAnimationFrame(frame);
    }

    // Add staggered reveal classes to a list of elements.
    function reveal(elements) {
        Array.from(elements).forEach((element, index) => {
            element.style.setProperty("--i", Math.min(index, 12));
            element.classList.add("reveal");
        });
    }

    /* ---------------------------------------------------------------
       Clickable table rows: whole row navigates, but the real <a>
       inside it stays the keyboard/screen-reader target.
       --------------------------------------------------------------- */
    function linkRows(tbody) {
        tbody.addEventListener("click", event => {
            const row = event.target.closest("tr[data-href]");

            if (!row || event.target.closest("a, button")) {
                return;
            }

            // Respect "open in new tab" modifiers.
            if (event.metaKey || event.ctrlKey) {
                window.open(row.dataset.href, "_blank");
            } else {
                window.location.href = row.dataset.href;
            }
        });
    }

    /* ---------------------------------------------------------------
       Chart.js theme - applied once if Chart.js is on the page
       --------------------------------------------------------------- */
    const COLORS = {
        brand: "#37003c",
        brandSoft: "#c9a9cc",
        accent: "#00ff85",
        accentInk: "#00804a",
        loss: "#e90052",
        ink: "#1b0b1f",
        muted: "#625a66",
        grid: "#eeebf0"
    };

    function applyChartTheme() {
        if (typeof Chart === "undefined") {
            return;
        }

        Chart.defaults.font.family = "Inter, system-ui, sans-serif";
        Chart.defaults.font.size = 12;
        Chart.defaults.color = COLORS.muted;
        Chart.defaults.borderColor = COLORS.grid;
        Chart.defaults.maintainAspectRatio = false;
        Chart.defaults.animation.duration = prefersReducedMotion ? 0 : 800;
        Chart.defaults.plugins.legend.labels.usePointStyle = true;
        Chart.defaults.plugins.legend.labels.boxWidth = 8;
        Chart.defaults.plugins.tooltip.backgroundColor = COLORS.ink;
        Chart.defaults.plugins.tooltip.padding = 10;
        Chart.defaults.plugins.tooltip.cornerRadius = 8;
        Chart.defaults.plugins.tooltip.titleFont = { weight: "600" };
    }

    // Describe chart data for screen readers (canvas is role="img").
    function describeChart(canvas, summary) {
        canvas.setAttribute("role", "img");
        canvas.setAttribute("aria-label", summary);
        canvas.textContent = summary;
    }

    /* ---------------------------------------------------------------
       Shared header + footer
       --------------------------------------------------------------- */
    const NAV = [
        { href: "index.html", label: "Dashboard", key: "dashboard" },
        { href: "fixtures.html", label: "Fixtures", key: "fixtures" },
        { href: "players.html", label: "Players", key: "players" }
    ];

    function renderShell() {
        const active = document.body.dataset.page;
        const header = document.getElementById("site-header");
        const footer = document.getElementById("site-footer");

        if (header) {
            header.innerHTML = `
                <nav class="container nav-inner" aria-label="Main">
                    <a class="brand" href="index.html">
                        <span class="brand-mark">${icon("activity", 18)}</span>
                        <span>PL Analytics<small>Premier League data hub</small></span>
                    </a>
                    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="nav-links" aria-label="Open menu">
                        ${icon("menu", 20)}
                    </button>
                    <ul class="nav-links" id="nav-links">
                        ${NAV.map(item => `
                            <li><a href="${item.href}" ${item.key === active ? 'aria-current="page"' : ""}>${item.label}</a></li>
                        `).join("")}
                    </ul>
                </nav>
            `;

            const toggle = header.querySelector(".nav-toggle");
            const links = header.querySelector(".nav-links");

            const setOpen = open => {
                links.classList.toggle("is-open", open);
                toggle.setAttribute("aria-expanded", String(open));
                toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
                toggle.innerHTML = icon(open ? "close" : "menu", 20);
            };

            toggle.addEventListener("click", () => setOpen(!links.classList.contains("is-open")));

            document.addEventListener("keydown", event => {
                if (event.key === "Escape" && links.classList.contains("is-open")) {
                    setOpen(false);
                    toggle.focus();
                }
            });
        }

        if (footer) {
            footer.innerHTML = `
                <div class="container footer-inner">
                    <span>Premier League Analytics &middot; Data pipeline: Airflow &rarr; MySQL &rarr; FastAPI</span>
                    <span>Club crests &copy; their respective owners</span>
                </div>
            `;
        }
    }

    // Static markup can ask for an icon with data-icon="name".
    function hydrateIcons(root = document) {
        root.querySelectorAll("[data-icon]").forEach(element => {
            element.insertAdjacentHTML("afterbegin", icon(element.dataset.icon));
            element.removeAttribute("data-icon");
        });
    }

    renderShell();
    hydrateIcons();
    applyChartTheme();

    window.PL = {
        api,
        esc,
        fmt,
        icon,
        crest,
        formPills,
        playerName,
        renderState,
        errorMessage,
        skeletonRows,
        countUp,
        reveal,
        linkRows,
        describeChart,
        COLORS,
        prefersReducedMotion
    };
})();
