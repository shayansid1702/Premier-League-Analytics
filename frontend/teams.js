const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const { escapeHtml, teamLogoHtml, formHtml, ordinal } = window.PL;

const teamsGrid = document.getElementById("teams-grid");

function zoneClass(position, totalTeams) {
    if (position <= 4) {
        return "zone-top";
    }
    if (position > totalTeams - 3) {
        return "zone-bottom";
    }
    return "";
}

function skeletonCards(count) {
    return Array.from({ length: count }, () => `
        <div class="team-card is-skeleton" aria-hidden="true">
            <span class="skeleton is-logo"></span>
            <span class="skeleton"></span>
            <span class="skeleton is-sm"></span>
        </div>
    `).join("");
}

function renderTeamCard(team, totalTeams) {
    const position = Number(team.position);

    return `
        <a class="team-card ${zoneClass(position, totalTeams)}" href="team.html?id=${encodeURIComponent(team.team_id)}">
            <span class="team-card-pos" title="League position">${escapeHtml(ordinal(position))}</span>
            <span class="team-card-logo-wrap">
                ${teamLogoHtml(team.team_name, "team-logo team-logo-xl", true)}
            </span>
            <h2 class="team-card-name">${escapeHtml(team.team_name)}</h2>
            <span class="team-card-form">${formHtml(team.form)}</span>
            <span class="team-card-hint" aria-hidden="true">View team →</span>
        </a>
    `;
}

async function loadTeams() {
    teamsGrid.innerHTML = skeletonCards(8);

    try {
        const response = await fetch(`${API_BASE}/api/standings`);

        if (!response.ok) {
            throw new Error(`Unable to retrieve teams (${response.status})`);
        }

        const result = await response.json();
        const teams = [...(result.standings || [])].sort(
            (a, b) => Number(a.position) - Number(b.position)
        );

        if (!teams.length) {
            teamsGrid.innerHTML = `
                <div class="grid-message">
                    <p class="empty-title">No teams available.</p>
                    <p class="empty-text">Run the standings pipeline to populate the teams.</p>
                </div>
            `;
            return;
        }

        teamsGrid.innerHTML = teams
            .map(team => renderTeamCard(team, teams.length))
            .join("");
    } catch (error) {
        console.error("Teams Error:", error);
        teamsGrid.innerHTML = `
            <div class="grid-message">
                <p class="empty-title">Unable to load teams.</p>
                <p class="empty-text">Please check that the API is running and try again.</p>
                <button class="btn-retry" type="button" id="teams-retry">Try again</button>
            </div>
        `;
        document.getElementById("teams-retry")?.addEventListener("click", loadTeams);
    }
}

loadTeams();
