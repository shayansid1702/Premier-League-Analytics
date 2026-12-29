// Shared UI helpers and reusable components used by every page.
// Loaded after config.js and team-logo.js so `teamLogos` is available.
(function () {
    "use strict";

    const NAV_ITEMS = [
        {
            key: "league",
            label: "League Table",
            href: "index.html",
            icon: '<rect x="3" y="4" width="18" height="16" rx="2"></rect><path d="M3 10h18M9 4v16"></path>'
        },
        {
            key: "fixtures",
            label: "Fixtures & Results",
            href: "fixtures.html",
            icon: '<rect x="3" y="5" width="18" height="16" rx="2"></rect><path d="M16 3v4M8 3v4M3 11h18"></path>'
        },
        {
            key: "team",
            label: "Team Statistics",
            href: "team.html",
            icon: '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3Z"></path><path d="M9 12h6M12 9v6"></path>'
        },
        {
            key: "players",
            label: "Player Statistics",
            href: "players.html",
            icon: '<circle cx="12" cy="8" r="4"></circle><path d="M4 21c0-4 3.5-6 8-6s8 2 8 6"></path>'
        }
    ];

    const SIDEBAR_STORAGE_KEY = "pl-sidebar-collapsed";
    const MOBILE_QUERY = "(max-width: 991.98px)";

    function apiBase() {
        return window.API_BASE_URL ?? "http://127.0.0.1:8000";
    }

    function escapeHtml(value) {
        return String(value ?? "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function teamLogoUrl(teamName) {
        if (typeof teamLogos === "undefined" || !teamName) {
            return "";
        }
        return teamLogos[teamName] || "";
    }

    function initials(name) {
        return String(name || "?")
            .trim()
            .split(/\s+/)
            .slice(0, 2)
            .map(part => part.charAt(0))
            .join("")
            .toUpperCase();
    }

    // Renders the mapped club crest, or a tidy initials badge if no logo exists
    // or the remote image fails to load.
    function teamLogoHtml(teamName, className = "team-logo", lazy = false) {
        const url = teamLogoUrl(teamName);
        const safeClass = escapeHtml(className);
        const fallbackText = escapeHtml(initials(teamName));

        if (!url) {
            return `<span class="logo-fallback ${safeClass}" aria-hidden="true">${fallbackText}</span>`;
        }

        return `<img src="${escapeHtml(url)}" alt="" class="${safeClass}" width="26" height="26"${lazy ? ' loading="lazy"' : ""} onerror="this.hidden=true;if(this.nextElementSibling){this.nextElementSibling.hidden=false;}"><span class="logo-fallback ${safeClass}" hidden aria-hidden="true">${fallbackText}</span>`;
    }

    // Accepts "W-D-L", "W D L" or "WDL" and returns ["W", "D", "L"].
    function formResults(form) {
        if (!form) {
            return [];
        }
        return String(form).toUpperCase().match(/[WDL]/g) || [];
    }

    function formHtml(form) {
        const results = formResults(form);

        if (!results.length) {
            return '<span class="form-empty">–</span>';
        }

        const labels = { W: "Win", D: "Draw", L: "Loss" };

        return `<span class="form-badges">${results
            .map(result => `<span class="form-badge form-${result}" title="${labels[result]}" aria-label="${labels[result]}">${result}</span>`)
            .join("")}</span>`;
    }

    function ordinal(position) {
        const value = Number(position);
        if (!Number.isFinite(value)) {
            return "–";
        }
        const mod100 = value % 100;
        if (mod100 >= 11 && mod100 <= 13) {
            return `${value}th`;
        }
        switch (value % 10) {
            case 1: return `${value}st`;
            case 2: return `${value}nd`;
            case 3: return `${value}rd`;
            default: return `${value}th`;
        }
    }

    function signed(value) {
        const number = Number(value ?? 0);
        return number > 0 ? `+${number}` : `${number}`;
    }

    function formatNumber(value, decimals = 2) {
        if (value === null || value === undefined || value === "") {
            return "–";
        }
        return Number(value).toFixed(decimals);
    }

    function formatSeason(value) {
        if (!value) {
            return "";
        }
        return String(value).replace("-", "/");
    }

    function kickoffDate(value) {
        const raw = String(value || "").trim();
        if (!raw) {
            return null;
        }
        // Kickoff timestamps from the API are stored as UTC without a suffix.
        // Add the UTC marker when it is missing so times never shift by the
        // viewer's local timezone.
        let iso = raw.replace(" ", "T");
        if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$/.test(iso)) {
            iso += "Z";
        }
        const date = new Date(iso);
        return Number.isNaN(date.getTime()) ? null : date;
    }

    function kickoffTime(value) {
        const date = kickoffDate(value);
        return date ? date.getTime() : 0;
    }

    function formatKickoff(value) {
        const raw = String(value || "").trim();
        const date = kickoffDate(raw);

        if (!date) {
            return {
                dayMonth: raw || "Date TBC",
                weekday: "",
                year: "",
                time: "",
                full: raw || "Date TBC"
            };
        }

        const dayMonth = date.toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
        const weekday = date.toLocaleDateString("en-GB", { weekday: "short", timeZone: "UTC" });
        const year = date.toLocaleDateString("en-GB", { year: "numeric", timeZone: "UTC" });
        const time = date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });

        return {
            dayMonth,
            weekday,
            year,
            time,
            full: `${weekday}, ${dayMonth} ${year}`
        };
    }

    function matchStatus(status) {
        const key = String(status || "").trim().toLowerCase();
        if (key === "final") {
            return { key: "final", label: "Full Time", className: "is-final" };
        }
        if (key === "scheduled" || !key) {
            return { key: "scheduled", label: "Scheduled", className: "is-upcoming" };
        }
        const label = key.charAt(0).toUpperCase() + key.slice(1);
        return { key, label, className: "is-upcoming" };
    }

    function outcomeForTeam(match, teamId) {
        if (String(match.status || "").toLowerCase() !== "final" || !teamId) {
            return null;
        }
        const isHome = match.home_team_id === teamId;
        const isAway = match.away_team_id === teamId;
        if (!isHome && !isAway) {
            return null;
        }
        const teamScore = Number(isHome ? match.home_score : match.away_score) || 0;
        const opponentScore = Number(isHome ? match.away_score : match.home_score) || 0;
        return teamScore > opponentScore ? "W" : teamScore < opponentScore ? "L" : "D";
    }

    function matchTeamHtml(teamName, teamId) {
        const safeName = escapeHtml(teamName || "TBC");
        const inner = `
            <span class="match-crest">${teamLogoHtml(teamName, "team-logo team-logo-lg", true)}</span>
            <span class="match-team-name">${safeName}</span>
        `;

        return teamId
            ? `<a class="match-team" href="team.html?id=${encodeURIComponent(teamId)}">${inner}</a>`
            : `<div class="match-team">${inner}</div>`;
    }

    // Reusable match card for the fixtures page and team fixtures section.
    // Pass options.perspectiveTeamId to show W/D/L from that team's point of view.
    function matchCardHtml(match, options = {}) {
        const isFinished = String(match.status || "").toLowerCase() === "final";
        const status = matchStatus(match.status);
        const kickoff = formatKickoff(match.kickoff_at);
        const outcome = options.perspectiveTeamId
            ? outcomeForTeam(match, options.perspectiveTeamId)
            : null;
        const matchweek = options.matchweek ?? match.matchweek;

        const homeScore = match.home_score;
        const awayScore = match.away_score;
        const scoreHtml = isFinished
            ? `<span class="score-num">${escapeHtml(homeScore ?? "–")}</span><span class="score-sep" aria-hidden="true">–</span><span class="score-num">${escapeHtml(awayScore ?? "–")}</span>`
            : '<span class="score-vs">VS</span>';
        const scoreLabel = isFinished
            ? `Final score ${homeScore ?? "unknown"} to ${awayScore ?? "unknown"}`
            : "Match not played yet";

        const outcomeLabels = { W: "Win", D: "Draw", L: "Loss" };
        const topRight = outcome
            ? `<span class="outcome-pill outcome-${outcome}" title="${outcomeLabels[outcome]}" aria-label="${outcomeLabels[outcome]}">${outcome}</span>`
            : `<span class="match-status ${status.className}">${escapeHtml(status.label)}</span>`;

        const topLeft = matchweek !== undefined && matchweek !== null
            ? `<span class="matchweek-badge">Matchweek ${escapeHtml(matchweek)}</span>`
            : '<span class="matchweek-badge">Premier League</span>';

        return `
            <article class="match-card" data-status="${escapeHtml(status.key)}" data-matchweek="${escapeHtml(matchweek ?? "")}">
                <div class="match-card-top">
                    ${topLeft}
                    ${topRight}
                </div>
                <div class="match-body">
                    ${matchTeamHtml(match.home_team, match.home_team_id)}
                    <div class="match-score${isFinished ? "" : " is-vs"}" aria-label="${escapeHtml(scoreLabel)}">
                        ${scoreHtml}
                    </div>
                    ${matchTeamHtml(match.away_team, match.away_team_id)}
                </div>
                <div class="match-foot">
                    <span>${escapeHtml(kickoff.full)}</span>
                    <span class="match-dot" aria-hidden="true">•</span>
                    <span>${escapeHtml(kickoff.time ? `${kickoff.time} UTC` : "Time TBC")}</span>
                </div>
            </article>
        `;
    }

    // Assigns matchweek numbers from fixture order (each round has teams / 2 games).
    function assignMatchweeks(fixtures, teamCount) {
        const map = new Map();
        const list = Array.isArray(fixtures) ? fixtures : [];
        if (!list.length) {
            return map;
        }

        let teams = Number(teamCount) || 0;
        if (!teams) {
            const ids = new Set();
            list.forEach(match => {
                if (match.home_team_id) ids.add(match.home_team_id);
                if (match.away_team_id) ids.add(match.away_team_id);
            });
            teams = ids.size;
        }

        const perRound = Math.max(1, Math.floor(teams / 2));
        const ordered = [...list].sort((a, b) => {
            const diff = kickoffTime(a.kickoff_at) - kickoffTime(b.kickoff_at);
            return diff || String(a.fixture_id || "").localeCompare(String(b.fixture_id || ""));
        });

        ordered.forEach((match, index) => {
            map.set(match.fixture_id, Math.floor(index / perRound) + 1);
        });

        return map;
    }

    function skeletonRows(rowCount, cellCount) {
        const cells = Array.from({ length: cellCount }, () => '<td><span class="skeleton"></span></td>').join("");
        return Array.from({ length: rowCount }, () => `<tr class="skeleton-row" aria-hidden="true">${cells}</tr>`).join("");
    }

    function errorRow(colSpan, message, retryLabel = "Try again") {
        return `
            <tr>
                <td colspan="${colSpan}" class="empty-cell">
                    <p class="empty-title">${escapeHtml(message)}</p>
                    <p class="empty-text">Please check that the API is running and try again.</p>
                    <button class="btn-retry" type="button">${escapeHtml(retryLabel)}</button>
                </td>
            </tr>
        `;
    }

    function skeletonCards(count = 6) {
        return Array.from({ length: count }, () => `
            <div class="match-card is-skeleton" aria-hidden="true">
                <div class="match-card-top">
                    <span class="skeleton skeleton-pill"></span>
                    <span class="skeleton skeleton-pill"></span>
                </div>
                <div class="skeleton-match-body">
                    <span class="skeleton skeleton-crest"></span>
                    <span class="skeleton skeleton-score"></span>
                    <span class="skeleton skeleton-crest"></span>
                </div>
                <div class="skeleton-match-foot">
                    <span class="skeleton"></span>
                </div>
            </div>
        `).join("");
    }

    function emptyStateHtml(title, text, actionHtml = "") {
        return `
            <div class="empty-state">
                <p class="empty-title">${escapeHtml(title)}</p>
                <p class="empty-text">${escapeHtml(text)}</p>
                ${actionHtml}
            </div>
        `;
    }

    function errorStateHtml(title, text) {
        return `
            <div class="empty-state">
                <p class="empty-title">${escapeHtml(title)}</p>
                <p class="empty-text">${escapeHtml(text)}</p>
                <button class="btn-retry" type="button">Try again</button>
            </div>
        `;
    }

    function paginationHtml(currentPage, totalPages) {
        if (totalPages <= 1) {
            return "";
        }

        const visible = new Set([1, totalPages, currentPage, currentPage - 1, currentPage + 1]);
        if (currentPage <= 2) {
            visible.add(2);
            visible.add(3);
        }
        if (currentPage >= totalPages - 1) {
            visible.add(totalPages - 1);
            visible.add(totalPages - 2);
        }

        const pages = [...visible]
            .filter(page => page >= 1 && page <= totalPages)
            .sort((a, b) => a - b);

        let html = `<button type="button" class="page-btn" data-page="${currentPage - 1}" ${currentPage <= 1 ? "disabled" : ""} aria-label="Previous page">‹</button>`;
        let previous = 0;

        pages.forEach(page => {
            if (previous && page - previous > 1) {
                html += '<span class="page-ellipsis" aria-hidden="true">…</span>';
            }
            const isActive = page === currentPage;
            html += `<button type="button" class="page-btn${isActive ? " is-active" : ""}" data-page="${page}"${isActive ? ' aria-current="page"' : ""} aria-label="Page ${page}">${page}</button>`;
            previous = page;
        });

        html += `<button type="button" class="page-btn" data-page="${currentPage + 1}" ${currentPage >= totalPages ? "disabled" : ""} aria-label="Next page">›</button>`;
        return html;
    }

    function renderSidebar(sidebar, activeKey) {
        const links = NAV_ITEMS.map(item => {
            const isActive = item.key === activeKey;
            return `
                <a class="sidebar-link${isActive ? " active" : ""}" href="${item.href}"${isActive ? ' aria-current="page"' : ""} title="${escapeHtml(item.label)}">
                    <span class="nav-icon" aria-hidden="true">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${item.icon}</svg>
                    </span>
                    <span class="nav-label">${escapeHtml(item.label)}</span>
                </a>
            `;
        }).join("");

        sidebar.innerHTML = `
            <div class="sidebar-inner">
                <a class="sidebar-brand" href="index.html" title="Premier League Analytics">
                    <span class="brand-mark" aria-hidden="true">PL</span>
                    <span class="brand-text">Premier League <span>Analytics</span></span>
                </a>
                <nav class="sidebar-nav" aria-label="Primary navigation">
                    <span class="sidebar-label">Menu</span>
                    ${links}
                </nav>
            </div>
        `;
    }

    function mountLayout(pageKey) {
        const sidebar = document.getElementById("sidebar");
        if (!sidebar) {
            return;
        }

        const activeKey = pageKey === "player" ? "players" : pageKey;
        renderSidebar(sidebar, activeKey);

        const shell = document.querySelector(".app-shell");
        const toggle = document.getElementById("sidebarToggle");
        const backdrop = document.getElementById("sidebarBackdrop");
        const mobileQuery = window.matchMedia(MOBILE_QUERY);

        try {
            if (localStorage.getItem(SIDEBAR_STORAGE_KEY) === "1") {
                shell.classList.add("is-collapsed");
            }
        } catch (error) {
            // Storage can be unavailable in private browsing; ignore.
        }

        function isMobile() {
            return mobileQuery.matches;
        }

        function closeMobileSidebar() {
            shell.classList.remove("is-mobile-open");
            updateToggleState();
        }

        function updateToggleState() {
            if (!toggle) {
                return;
            }
            if (isMobile()) {
                const open = shell.classList.contains("is-mobile-open");
                toggle.setAttribute("aria-expanded", String(open));
                toggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
            } else {
                const collapsed = shell.classList.contains("is-collapsed");
                toggle.setAttribute("aria-expanded", String(!collapsed));
                toggle.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
            }
        }

        if (toggle) {
            toggle.addEventListener("click", () => {
                if (isMobile()) {
                    shell.classList.toggle("is-mobile-open");
                } else {
                    const collapsed = shell.classList.toggle("is-collapsed");
                    try {
                        localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed ? "1" : "0");
                    } catch (error) {
                        // Ignore storage failures.
                    }
                }
                updateToggleState();
            });
        }

        if (backdrop) {
            backdrop.addEventListener("click", closeMobileSidebar);
        }

        sidebar.querySelectorAll(".sidebar-link").forEach(link => {
            link.addEventListener("click", () => {
                if (isMobile()) {
                    closeMobileSidebar();
                }
            });
        });

        document.addEventListener("keydown", event => {
            if (event.key === "Escape" && shell.classList.contains("is-mobile-open")) {
                closeMobileSidebar();
                toggle?.focus();
            }
        });

        const handleQueryChange = () => {
            shell.classList.remove("is-mobile-open");
            updateToggleState();
        };

        if (mobileQuery.addEventListener) {
            mobileQuery.addEventListener("change", handleQueryChange);
        } else {
            mobileQuery.addListener(handleQueryChange);
        }

        updateToggleState();
    }

    let seasonsPromise = null;

    // Loads available seasons from fixtures so selectors are never hardcoded.
    function fetchSeasons() {
        if (!seasonsPromise) {
            seasonsPromise = fetch(`${apiBase()}/api/fixtures`)
                .then(response => {
                    if (!response.ok) {
                        throw new Error(`Unable to load seasons (${response.status})`);
                    }
                    return response.json();
                })
                .then(data => {
                    const seasons = [...new Set(
                        (data.fixtures || [])
                            .map(match => match.season)
                            .filter(Boolean)
                    )];
                    return seasons.sort().reverse();
                })
                .catch(error => {
                    seasonsPromise = null;
                    throw error;
                });
        }
        return seasonsPromise;
    }

    if (document.body && document.body.dataset.page) {
        mountLayout(document.body.dataset.page);
    }

    window.PL = {
        apiBase,
        escapeHtml,
        teamLogoUrl,
        teamLogoHtml,
        formResults,
        formHtml,
        ordinal,
        signed,
        formatNumber,
        formatSeason,
        kickoffDate,
        kickoffTime,
        formatKickoff,
        matchStatus,
        matchCardHtml,
        assignMatchweeks,
        skeletonRows,
        skeletonCards,
        errorRow,
        emptyStateHtml,
        errorStateHtml,
        paginationHtml,
        mountLayout,
        fetchSeasons
    };
})();
