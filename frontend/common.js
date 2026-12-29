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
        errorRow
    };
})();
