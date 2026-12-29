// Reusable sidebar navigation injected into every page.
// Each page sets <body data-page="index|fixtures|team|players|player">.
(function () {
    "use strict";

    const ICONS = {
        table: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"></rect><path d="M3 9h18M9 21V9"></path></svg>',
        fixtures: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2"></rect><path d="M16 2v4M8 2v4M3 10h18M9 16l2 2 4-4"></path></svg>',
        teams: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 2v5a6 6 0 0 0 12 0V2"></path><path d="M12 13v4M8 21h8M10 21a2 2 0 0 0 4 0"></path></svg>',
        players: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2 15 8l6 1-4.5 4.3L18 20l-6-3-6 3 1.5-6.7L3 9l6-1z"></path></svg>'
    };

    const LINKS = [
        { key: "index", href: "index.html", label: "League Table", icon: "table" },
        { key: "fixtures", href: "fixtures.html", label: "Fixtures & Results", icon: "fixtures" },
        { key: "team", href: "team.html", label: "Team Statistics", icon: "teams" },
        { key: "players", href: "players.html", label: "Player Statistics", icon: "players" }
    ];

    const CHEVRON = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"></path></svg>';

    const MOBILE_BREAKPOINT = 1024;

    function html(activeKey) {
        const links = LINKS.map(link => `
            <a
                class="sidebar-link${link.key === activeKey ? " active" : ""}"
                href="${link.href}"
                ${link.key === activeKey ? 'aria-current="page"' : ""}
                title="${link.label}"
            >
                ${ICONS[link.icon]}
                <span class="sidebar-label">${link.label}</span>
            </a>
        `).join("");

        return `
            <aside class="sidebar" id="sidebar" aria-label="Main navigation">
                <a class="sidebar-logo" href="index.html">
                    <span class="brand-mark" aria-hidden="true">PL</span>
                    <span class="sidebar-logo-text">
                        <strong>Premier League <span class="brand-accent">Analytics</span></strong>
                        <span>Data Platform</span>
                    </span>
                </a>
                <nav class="sidebar-nav">${links}</nav>
                <button class="sidebar-toggle" id="sidebar-toggle" type="button" aria-label="Collapse navigation" aria-expanded="true">
                    ${CHEVRON}
                </button>
            </aside>
            <button class="sidebar-backdrop" id="sidebar-backdrop" type="button" tabindex="-1" aria-hidden="true"></button>
        `;
    }

    function init() {
        const body = document.body;
        const activeKey = body.dataset.page || "index";
        body.insertAdjacentHTML("afterbegin", html(activeKey));

        const sidebar = document.getElementById("sidebar");
        const toggle = document.getElementById("sidebar-toggle");
        const backdrop = document.getElementById("sidebar-backdrop");
        const isMobile = () => window.innerWidth <= MOBILE_BREAKPOINT;

        const apply = () => {
            if (isMobile()) {
                const expanded = sidebar.classList.contains("is-expanded");
                toggle.setAttribute("aria-expanded", String(expanded));
                toggle.setAttribute("aria-label", expanded ? "Close navigation" : "Open navigation");
            } else {
                const collapsed = sidebar.classList.contains("is-collapsed");
                toggle.setAttribute("aria-expanded", String(!collapsed));
                toggle.setAttribute("aria-label", collapsed ? "Expand navigation" : "Collapse navigation");
            }
        };

        toggle.addEventListener("click", () => {
            if (isMobile()) {
                sidebar.classList.toggle("is-expanded");
            } else {
                sidebar.classList.toggle("is-collapsed");
            }
            apply();
        });

        backdrop.addEventListener("click", () => {
            sidebar.classList.remove("is-expanded");
            apply();
        });

        window.addEventListener("resize", () => {
            if (!isMobile()) {
                sidebar.classList.remove("is-expanded");
                backdrop.style.display = "";
            }
            apply();
        });

        apply();
    }

    window.PL_SIDEBAR = { init };
})();
