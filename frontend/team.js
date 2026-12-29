const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const { escapeHtml, teamLogoHtml, formHtml, ordinal, signed } = window.PL;

const params = new URLSearchParams(window.location.search);
const teamSelect = document.getElementById("teamSelect");
const teamStatus = document.getElementById("team-status");

function setText(id, value) {
    const element = document.getElementById(id);
    if (element) {
        element.textContent = value ?? "–";
    }
}

function clearTeamContent() {
    document.getElementById("team-hero").hidden = true;
    document.getElementById("stats-panel").hidden = true;
    teamStatus.textContent = "";
}

function renderTeam(team) {
    const nameEl = document.getElementById("team-name");
    const positionEl = document.getElementById("team-position");

    nameEl.innerHTML = `
        ${teamLogoHtml(team.team_name, "team-logo team-logo-xl")}
        <span>${escapeHtml(team.team_name)}</span>
    `;

    positionEl.textContent = `${ordinal(team.position)} in the Premier League`;
    document.getElementById("team-form").innerHTML = formHtml(team.form);

    setText("team-position-table", ordinal(team.position));
    setText("team-points", team.points);
    setText("team-played", team.played);
    setText("team-wins", team.won);
    setText("team-drawn", team.drawn);
    setText("team-lost", team.lost);
    setText("team-goals", team.goals_for);
    setText("team-conceded", team.goals_against);
    setText("team-difference", signed(team.goal_difference));

    document.title = `${team.team_name} | Premier League Analytics`;

    document.getElementById("team-hero").hidden = false;
    document.getElementById("stats-panel").hidden = false;
}

async function loadTeamDetails(id) {
    teamStatus.hidden = false;
    teamStatus.textContent = "Loading team…";

    try {
        const response = await fetch(
            `${API_BASE}/api/teams/${encodeURIComponent(id)}`
        );

        if (!response.ok) {
            throw new Error(`Unable to fetch team statistics (${response.status})`);
        }

        const team = await response.json();

        renderTeam(team);
        teamStatus.textContent = "";
    } catch (error) {
        console.error("Team Details Error:", error);
        clearTeamContent();
        teamStatus.hidden = false;
        teamStatus.textContent = "Unable to load team statistics. The team may not exist or the API may be unavailable.";
    }
}

function selectTeam(id, { updateUrl = false } = {}) {
    if (!id) {
        clearTeamContent();
        document.title = "Team Statistics | Premier League Analytics";
        return;
    }

    if (updateUrl) {
        const url = new URL(window.location);
        url.searchParams.set("id", id);
        window.history.replaceState(null, "", url);
    }

    loadTeamDetails(id);
}

async function loadTeams(initialId) {
    try {
        const response = await fetch(`${API_BASE}/api/teams`);

        if (!response.ok) {
            throw new Error("Failed to fetch teams");
        }

        const data = await response.json();
        const teams = data.teams || [];

        if (!teams.length) {
            teamSelect.innerHTML = '<option value="">No teams available</option>';
            return;
        }

        teamSelect.innerHTML = [
            '<option value="">Select a team…</option>',
            ...teams.map(team => `
                <option value="${escapeHtml(team.team_id)}">${escapeHtml(team.team_name)}</option>
            `)
        ].join("");

        const initial = initialId && teams.some(team => team.team_id === initialId)
            ? initialId
            : "";

        if (initial) {
            teamSelect.value = initial;
        }

        selectTeam(initial);
    } catch (error) {
        console.error("Teams Error:", error);
        teamSelect.innerHTML = '<option value="">Unable to load teams</option>';
    }
}

teamSelect.addEventListener("change", event => {
    selectTeam(event.target.value, { updateUrl: true });
});

loadTeams(params.get("id"));
