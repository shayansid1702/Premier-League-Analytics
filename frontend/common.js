// Shared UI helpers used by every page.
// Loaded after team-logo.js so `teamLogos` is available.
(function () {
    "use strict";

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

    // Renders the mapped club crest, or a tidy initials badge if no logo exists.
    function teamLogoHtml(teamName, className = "team-logo", lazy = false) {
        const url = teamLogoUrl(teamName);

        if (!url) {
            return `<span class="logo-fallback ${escapeHtml(className)}" aria-hidden="true">${escapeHtml(initials(teamName))}</span>`;
        }

        return `<img src="${escapeHtml(url)}" alt="" class="${escapeHtml(className)}" width="26" height="26"${lazy ? ' loading="lazy"' : ""}>`;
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

    function skeletonRows(rowCount, cellCount) {
        const cells = Array.from({ length: cellCount }, () => '<td><span class="skeleton"></span></td>').join("");
        return Array.from({ length: rowCount }, () => `<tr class="skeleton-row" aria-hidden="true">${cells}</tr>`).join("");
    }

    function skeletonCardHtml() {
        return `
            <article class="match-card" aria-hidden="true">
                <div class="match-card-head"><span class="skeleton" style="width: 40%;"></span><span class="skeleton" style="width: 20%;"></span></div>
                <div class="match-card-body">
                    <span class="skeleton" style="width: 80%;"></span>
                    <span class="skeleton" style="width: 34px;"></span>
                    <span class="skeleton" style="width: 80%;"></span>
                </div>
                <div class="match-card-foot"><span class="skeleton" style="width: 45%;"></span></div>
            </article>
        `;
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

    function formatKickoff(value) {
        const raw = String(value || "").trim();
        const date = new Date(raw.replace(" ", "T"));

        if (Number.isNaN(date.getTime())) {
            return { dayMonth: raw || "Date TBC", year: "", time: "", full: raw || "Date TBC" };
        }

        const dayMonth = date.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
        const year = date.toLocaleDateString("en-GB", { year: "numeric" });
        const time = date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });

        return { dayMonth, year, time, full: `${dayMonth} ${year}` };
    }

    function fixtureTeamHtml(teamName, teamId, side) {
        const safeName = escapeHtml(teamName || "TBC");
        const logo = teamLogoHtml(teamName, "team-logo team-logo-sm", true);
        const name = teamId
            ? `<a class="fx-team-name" href="team.html?id=${encodeURIComponent(teamId)}" title="${safeName}">${safeName}</a>`
            : `<span class="fx-team-name" title="${safeName}">${safeName}</span>`;
        const inner = side === "home" ? `${name}${logo}` : `${logo}${name}`;

        return `<span class="fx-team-inner">${inner}</span>`;
    }

    // Renders one modern match card for the fixtures grid.
    function matchCardHtml(match, options = {}) {
        const isFinished = match.status === "final";
        const kickoff = formatKickoff(match.kickoff_at);
        const homeScore = match.home_score ?? 0;
        const awayScore = match.away_score ?? 0;

        const scoreHtml = isFinished
            ? `<span class="mc-score" aria-label="Final score ${escapeHtml(homeScore)} to ${escapeHtml(awayScore)}">${escapeHtml(homeScore)} – ${escapeHtml(awayScore)}</span>`
            : '<span class="mc-score is-vs">vs</span>';

        const statusHtml = isFinished
            ? '<span class="fixture-badge">FT</span>'
            : `<span class="fixture-badge is-upcoming">${escapeHtml(String(match.status || "Upcoming").replace(/^\w/, letter => letter.toUpperCase()))}</span>`;

        const gwHtml = match.matchweek
            ? `<span class="gw-pill">MW ${escapeHtml(match.matchweek)}</span>`
            : "";

        let homeSide = `<span class="mc-team-name" title="${escapeHtml(match.home_team || "TBC")}">${escapeHtml(match.home_team || "TBC")}</span>${teamLogoHtml(match.home_team, "team-logo team-logo-sm", true)}`;
        let awaySide = `${teamLogoHtml(match.away_team, "team-logo team-logo-sm", true)}<span class="mc-team-name" title="${escapeHtml(match.away_team || "TBC")}">${escapeHtml(match.away_team || "TBC")}</span>`;

        if (options.perspectiveTeamId) {
            // Perspective mode: show the user's team first (or as the outcome side).
            if (match.away_team_id === options.perspectiveTeamId) {
                [homeSide, awaySide] = [awaySide, homeSide];
            }
        }

        const homeLink = match.home_team_id
            ? `<a class="mc-team-name" href="team.html?id=${encodeURIComponent(match.home_team_id)}" title="${escapeHtml(match.home_team || "TBC")}">${escapeHtml(match.home_team || "TBC")}</a>${teamLogoHtml(match.home_team, "team-logo team-logo-sm", true)}`
            : `<span class="mc-team-name">${escapeHtml(match.home_team || "TBC")}</span>${teamLogoHtml(match.home_team, "team-logo team-logo-sm", true)}`;

        const awayLink = match.away_team_id
            ? `${teamLogoHtml(match.away_team, "team-logo team-logo-sm", true)}<a class="mc-team-name" href="team.html?id=${encodeURIComponent(match.away_team_id)}" title="${escapeHtml(match.away_team || "TBC")}">${escapeHtml(match.away_team || "TBC")}</a>`
            : `${teamLogoHtml(match.away_team, "team-logo team-logo-sm", true)}<span class="mc-team-name">${escapeHtml(match.away_team || "TBC")}</span>`;

        void homeSide;
        void awaySide;

        return `
            <article class="match-card">
                <div class="match-card-head">
                    <span>${escapeHtml(kickoff.full)}</span>
                    ${gwHtml}
                </div>
                <div class="match-card-body">
                    <span class="mc-side is-home">${homeLink}</span>
                    ${scoreHtml}
                    <span class="mc-side is-away">${awayLink}</span>
                </div>
                <div class="match-card-foot">
                    <span>${kickoff.time ? `${escapeHtml(kickoff.dayMonth)} · ${escapeHtml(kickoff.time)}` : escapeHtml(kickoff.dayMonth)}</span>
                    ${statusHtml}
                </div>
            </article>
        `;
    }

    function seasonLabel() {
        return "2026/27 Season";
    }

    // Renders one compact match row for the fixtures tables.
    // Pass options.perspectiveTeamId to show W/D/L from that team's point of view.
    function fixtureRowHtml(match, options = {}) {
        const isFinished = match.status === "final";
        const kickoff = formatKickoff(match.kickoff_at);
        const homeScore = match.home_score ?? 0;
        const awayScore = match.away_score ?? 0;

        const scoreHtml = isFinished
            ? `<span class="fx-score-box" aria-label="Final score ${escapeHtml(homeScore)} to ${escapeHtml(awayScore)}">${escapeHtml(homeScore)}<span class="fx-score-sep" aria-hidden="true">–</span>${escapeHtml(awayScore)}</span>`
            : '<span class="fx-score-box is-vs">vs</span>';

        let statusHtml;

        if (options.perspectiveTeamId) {
            const isHome = match.home_team_id === options.perspectiveTeamId;
            const isAway = match.away_team_id === options.perspectiveTeamId;

            if (isFinished && (isHome || isAway)) {
                const teamScore = Number(isHome ? homeScore : awayScore) || 0;
                const opponentScore = Number(isHome ? awayScore : homeScore) || 0;
                const outcome = teamScore > opponentScore ? "W" : teamScore < opponentScore ? "L" : "D";
                const labels = { W: "Win", D: "Draw", L: "Loss" };

                statusHtml = `<span class="outcome-pill outcome-${outcome}" title="${labels[outcome]}" aria-label="${labels[outcome]}">${outcome}</span>`;
            } else {
                const label = String(match.status || "Upcoming").replace(/^\w/, letter => letter.toUpperCase());
                statusHtml = `<span class="fixture-badge is-upcoming">${escapeHtml(label)}</span>`;
            }
        } else if (isFinished) {
            statusHtml = '<span class="fixture-badge">FT</span>';
        } else {
            const label = String(match.status || "Upcoming").replace(/^\w/, letter => letter.toUpperCase());
            statusHtml = `<span class="fixture-badge is-upcoming">${escapeHtml(label)}</span>`;
        }

        const searchText = `${match.home_team || ""} ${match.away_team || ""}`.trim();

        return `
            <tr class="fixture-row" title="${escapeHtml(searchText)}">
                <td class="fx-date">
                    <span class="fx-date-main">${escapeHtml(kickoff.dayMonth)}${kickoff.year ? ` <span class="fx-date-year">${escapeHtml(kickoff.year)}</span>` : ""}</span>
                    ${kickoff.time ? `<span class="fx-date-time">${escapeHtml(kickoff.time)}</span>` : ""}
                </td>
                <td class="fx-team fx-home">${fixtureTeamHtml(match.home_team, match.home_team_id, "home")}</td>
                <td class="fx-score">${scoreHtml}</td>
                <td class="fx-team fx-away">${fixtureTeamHtml(match.away_team, match.away_team_id, "away")}</td>
                <td class="fx-status">${statusHtml}</td>
            </tr>
        `;
    }

    window.PL = {
        escapeHtml,
        teamLogoUrl,
        teamLogoHtml,
        formResults,
        formHtml,
        ordinal,
        signed,
        formatNumber,
        skeletonRows,
        errorRow,
        formatKickoff,
        matchCardHtml,
        skeletonCardHtml,
        seasonLabel,
        fixtureRowHtml
    };
})();
