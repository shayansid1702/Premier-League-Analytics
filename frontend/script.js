const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const {
    escapeHtml,
    teamLogoHtml,
    ordinal,
    signed,
    skeletonRows,
    errorRow,
    fetchSeasons
} = window.PL;

const standingsBody = document.getElementById("standings-body");
const statusEl = document.getElementById("status");
const seasonSelect = document.getElementById("seasonSelect");
const subtitleEl = document.getElementById("standings-subtitle");

const COLUMN_COUNT = 10;

function zoneClass(position, totalTeams) {
    if (position <= 4) {
        return "zone-champions";
    }
    if (position <= 6) {
        return "zone-europa";
    }
    if (position > totalTeams - 3) {
        return "zone-relegation";
    }
    return "";
}

function renderTeamRow(team, totalTeams) {
    const position = Number(team.position);
    const goalDifference = Number(team.goal_difference ?? 0);
    const gdClass = goalDifference > 0 ? "gd-positive" : goalDifference < 0 ? "gd-negative" : "";

    return `
        <tr class="${zoneClass(position, totalTeams)}">
            <td class="col-pos">${escapeHtml(team.position)}</td>
            <td class="col-team">
                <div class="team-cell">
                    ${teamLogoHtml(team.team_name, "team-logo", true)}
                    <a class="team-link" href="team.html?id=${encodeURIComponent(team.team_id)}">${escapeHtml(team.team_name)}</a>
                </div>
            </td>
            <td class="col-num">${escapeHtml(team.played)}</td>
            <td class="col-num">${escapeHtml(team.won)}</td>
            <td class="col-num">${escapeHtml(team.drawn)}</td>
            <td class="col-num">${escapeHtml(team.lost)}</td>
            <td class="col-num">${escapeHtml(team.goals_for)}</td>
            <td class="col-num">${escapeHtml(team.goals_against)}</td>
            <td class="col-num ${gdClass}">${escapeHtml(signed(goalDifference))}</td>
            <td class="col-num col-pts">${escapeHtml(team.points)}</td>
        </tr>
    `;
}

async function loadSeasonSelector() {
    try {
        const seasons = await fetchSeasons();

        if (!seasons.length) {
            seasonSelect.innerHTML = '<option value="">Current season</option>';
            return;
        }

        seasonSelect.innerHTML = seasons
            .map(season => `<option value="${escapeHtml(season)}">${escapeHtml(window.PL.formatSeason(season))}</option>`)
            .join("");

        const selected = seasons[0];
        seasonSelect.value = selected;
        updateSeasonLabel(selected);
    } catch (error) {
        console.warn("Season Selector Error:", error);
        seasonSelect.innerHTML = '<option value="">Current season</option>';
    }
}

function updateSeasonLabel(season) {
    if (!season) {
        subtitleEl.textContent = "Current Premier League standings.";
        return;
    }
    subtitleEl.textContent = `Standings for the ${window.PL.formatSeason(season)} Premier League season.`;
}

async function loadStandings() {
    standingsBody.innerHTML = skeletonRows(10, COLUMN_COUNT);
    statusEl.textContent = "Loading…";

    try {
        const response = await fetch(`${API_BASE}/api/standings`);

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
            statusEl.textContent = "0 teams";
            return;
        }

        standingsBody.innerHTML = teams
            .map(team => renderTeamRow(team, teams.length))
            .join("");

        statusEl.textContent = `${teams.length} teams`;
    } catch (error) {
        console.error("Standings Error:", error);
        standingsBody.innerHTML = errorRow(COLUMN_COUNT, "Unable to load the league table.");
        standingsBody.querySelector(".btn-retry")?.addEventListener("click", loadStandings);
        statusEl.textContent = "Error";
    }
}

seasonSelect.addEventListener("change", () => {
    updateSeasonLabel(seasonSelect.value);
});

loadSeasonSelector();
loadStandings();
