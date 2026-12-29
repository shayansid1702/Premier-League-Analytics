const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";
const STANDINGS_URL = `${API_BASE}/api/standings`;

const standingsBody = document.getElementById("standings-body");
const statusEl = document.getElementById("status");
const seasonLabelEl = document.getElementById("season-label");
const seasonSelect = document.getElementById("seasonSelect");

const { escapeHtml, teamLogoHtml, formHtml, signed, skeletonRows, errorRow } = window.PL;

const COLUMN_COUNT = 11;

function zoneClass(position, totalTeams) {
    if (position <= 4) {
        return "zone-top";
    }
    if (position <= 6) {
        return "zone-europa";
    }
    if (position > totalTeams - 3) {
        return "zone-bottom";
    }
    return "";
}

function renderTeamRow(team, totalTeams) {
    const position = Number(team.position);
    const goalDifference = Number(team.goal_difference ?? 0);
    const gdClass = goalDifference > 0 ? "gd-positive" : goalDifference < 0 ? "gd-negative" : "";
    const zone = zoneClass(position, totalTeams);

    return `
        <tr class="${zone ? `is-${zone}` : ""}">
            <td class="col-pos">
                <span class="pos-cell">
                    ${zone ? `<span class="zone-strip ${zone}" title="${zoneTitle(zone)}"></span>` : ""}
                    ${escapeHtml(team.position)}
                </span>
            </td>
            <td class="col-team">
                <div class="team-cell">
                    ${teamLogoHtml(team.team_name, "team-logo")}
                    <a
                        class="team-link"
                        href="team.html?id=${encodeURIComponent(team.team_id)}"
                    >${escapeHtml(team.team_name)}</a>
                </div>
            </td>
            <td class="col-num">${escapeHtml(team.played)}</td>
            <td class="col-num col-extra">${escapeHtml(team.won)}</td>
            <td class="col-num col-extra">${escapeHtml(team.drawn)}</td>
            <td class="col-num col-extra">${escapeHtml(team.lost)}</td>
            <td class="col-num col-extra">${escapeHtml(team.goals_for)}</td>
            <td class="col-num col-extra">${escapeHtml(team.goals_against)}</td>
            <td class="col-num ${gdClass}">${escapeHtml(signed(goalDifference))}</td>
            <td class="col-num col-pts">${escapeHtml(team.points)}</td>
            <td class="col-form">${formHtml(team.form)}</td>
        </tr>
    `;
}

function zoneTitle(zone) {
    if (zone === "zone-top") {
        return "Champions League qualification";
    }
    if (zone === "zone-europa") {
        return "Europa League qualification";
    }
    return "Relegation";
}

function updateSeasonLabel() {
    if (seasonLabelEl && seasonSelect) {
        seasonLabelEl.textContent = `${seasonSelect.value} Season`;
    }
}

async function loadStandings() {
    standingsBody.innerHTML = skeletonRows(10, COLUMN_COUNT);
    statusEl.textContent = "Loading…";

    try {
        const response = await fetch(STANDINGS_URL);

        if (!response.ok) {
            throw new Error(`Unable to retrieve standings (${response.status})`);
        }

        const result = await response.json();

        // Always show the table sorted by league position.
        const teams = [...(result.standings || [])].sort(
            (a, b) => Number(a.position) - Number(b.position)
        );

        if (!teams.length) {
            standingsBody.innerHTML = `
                <tr>
                    <td colspan="${COLUMN_COUNT}" class="empty-cell">
                        <p class="empty-title">No standings data available.</p>
                        <p class="empty-text">Run the standings pipeline to populate the table.</p>
                    </td>
                </tr>
            `;
            statusEl.textContent = "";
            return;
        }

        standingsBody.innerHTML = teams
            .map(team => renderTeamRow(team, teams.length))
            .join("");

        statusEl.textContent = "";
    } catch (error) {
        console.error("Standings Error:", error);
        standingsBody.innerHTML = errorRow(COLUMN_COUNT, "Unable to load the league table.");
        standingsBody.querySelector(".btn-retry")?.addEventListener("click", loadStandings);
        statusEl.textContent = "Error";
    }
}

seasonSelect?.addEventListener("change", () => {
    updateSeasonLabel();
    loadStandings();
});

updateSeasonLabel();
loadStandings();
