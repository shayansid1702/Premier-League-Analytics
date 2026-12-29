const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const {
    escapeHtml,
    teamLogoHtml,
    formHtml,
    ordinal,
    signed,
    formatNumber,
    matchCardHtml,
    assignMatchweeks,
    kickoffTime,
    skeletonRows,
    skeletonCards,
    errorRow,
    emptyStateHtml,
    errorStateHtml
} = window.PL;

const teamSelect = document.getElementById("teamSelect");
const teamStatus = document.getElementById("team-status");
const teamStatusText = document.getElementById("team-status-text");
const teamRetry = document.getElementById("team-retry");

const teamCrest = document.getElementById("team-crest");
const teamNameEl = document.getElementById("team-name");
const teamPositionEl = document.getElementById("team-position");
const teamFormEl = document.getElementById("team-form");
const teamSeasonLabel = document.getElementById("team-season-label");

const fixturesGrid = document.getElementById("team-fixtures-grid");
const fixturesStatus = document.getElementById("team-fixtures-status");
const squadBody = document.getElementById("squad-body");
const squadStatus = document.getElementById("squad-status");

const SQUAD_COLUMNS = 7;

let teams = [];
let selectedTeamId = new URLSearchParams(window.location.search).get("id") || "";
let teamRequestSeq = 0;
let retryHandler = null;

function setStatus(message, onRetry = null) {
    retryHandler = onRetry;
    if (!message) {
        teamStatus.hidden = true;
        teamStatusText.textContent = "";
        teamRetry.hidden = true;
        return;
    }
    teamStatus.hidden = false;
    teamStatusText.textContent = message;
    teamRetry.hidden = !onRetry;
}

function setText(id, value) {
    const element = document.getElementById(id);
    if (element) {
        element.textContent = value ?? "–";
    }
}

function playerName(player) {
    return (
        player.known_as ||
        [player.first_name, player.last_name].filter(Boolean).join(" ") ||
        "Unknown player"
    );
}

function resetSummary() {
    [
        "team-position-table",
        "team-played",
        "team-wins",
        "team-drawn",
        "team-lost",
        "team-goals",
        "team-conceded",
        "team-difference",
        "team-points"
    ].forEach(id => setText(id, "–"));
    const diff = document.getElementById("team-difference");
    diff?.classList.remove("gd-positive", "gd-negative");
}

function renderTeam(team) {
    teamCrest.innerHTML = teamLogoHtml(team.team_name, "team-logo team-logo-xl");
    teamNameEl.textContent = team.team_name || "Unknown team";
    teamPositionEl.textContent = `${ordinal(team.position)} in the Premier League`;
    teamFormEl.innerHTML = formHtml(team.form);

    setText("team-position-table", ordinal(team.position));
    setText("team-played", team.played);
    setText("team-wins", team.won);
    setText("team-drawn", team.drawn);
    setText("team-lost", team.lost);
    setText("team-goals", team.goals_for);
    setText("team-conceded", team.goals_against);
    setText("team-difference", signed(team.goal_difference));
    setText("team-points", team.points);

    const diff = document.getElementById("team-difference");
    const gd = Number(team.goal_difference ?? 0);
    diff?.classList.toggle("gd-positive", gd > 0);
    diff?.classList.toggle("gd-negative", gd < 0);

    if (teamSeasonLabel) {
        teamSeasonLabel.textContent = "Premier League";
    }
    document.title = `${team.team_name} | Team Statistics | Premier League Analytics`;
}

function renderTeamError() {
    teamCrest.innerHTML = "";
    teamNameEl.textContent = "Team not found";
    teamPositionEl.textContent = "Choose another club from the team selector.";
    teamFormEl.innerHTML = '<span class="form-empty">–</span>';
    resetSummary();
    document.title = "Team Statistics | Premier League Analytics";
}

async function fetchJson(url) {
    const response = await fetch(url);
    if (!response.ok) {
        throw new Error(`Request failed (${response.status})`);
    }
    return response.json();
}

async function loadTeamFixtures(id, expectedSeq) {
    fixturesGrid.innerHTML = skeletonCards(3);
    fixturesStatus.textContent = "Loading…";

    try {
        const data = await fetchJson(`${API_BASE}/api/fixtures`);
        if (expectedSeq !== teamRequestSeq) {
            return;
        }

        const allFixtures = data.fixtures || [];
        const matchweeks = assignMatchweeks(allFixtures, teams.length);
        const fixtures = allFixtures
            .filter(match => match.home_team_id === id || match.away_team_id === id)
            .map(match => ({
                ...match,
                matchweek: matchweeks.get(match.fixture_id)
            }))
            .sort((a, b) => kickoffTime(b.kickoff_at) - kickoffTime(a.kickoff_at));

        fixturesStatus.textContent = `${fixtures.length} ${fixtures.length === 1 ? "match" : "matches"}`;

        if (!fixtures.length) {
            fixturesGrid.innerHTML = emptyStateHtml(
                "No fixtures available for this team.",
                "Run the fixtures pipeline to populate the schedule."
            );
            return;
        }

        fixturesGrid.innerHTML = fixtures
            .map(match => matchCardHtml(match, { perspectiveTeamId: id }))
            .join("");
    } catch (error) {
        if (expectedSeq !== teamRequestSeq) {
            return;
        }
        console.error("Team Fixtures Error:", error);
        fixturesStatus.textContent = "Unable to load fixtures";
        fixturesGrid.innerHTML = errorStateHtml(
            "Unable to load fixtures.",
            "Please check that the API is running and try again."
        );
        fixturesGrid.querySelector(".btn-retry")?.addEventListener("click", () => {
            if (expectedSeq === teamRequestSeq) {
                loadTeamFixtures(id, expectedSeq);
            }
        });
    }
}

async function loadSquad(id, expectedSeq) {
    squadBody.innerHTML = skeletonRows(8, SQUAD_COLUMNS);
    squadStatus.textContent = "Loading…";

    try {
        const data = await fetchJson(`${API_BASE}/api/teams/${encodeURIComponent(id)}/players`);
        if (expectedSeq !== teamRequestSeq) {
            return;
        }

        const players = data.players || [];
        squadStatus.textContent = `${players.length} players`;

        if (!players.length) {
            squadBody.innerHTML = `
                <tr>
                    <td colspan="${SQUAD_COLUMNS}" class="empty-cell">
                        <p class="empty-title">No squad data available.</p>
                        <p class="empty-text">Run the player statistics pipeline to populate the squad.</p>
                    </td>
                </tr>
            `;
            return;
        }

        squadBody.innerHTML = players.map(player => `
            <tr>
                <td class="col-player">
                    <a class="team-link" href="player.html?id=${encodeURIComponent(player.player_id)}">${escapeHtml(playerName(player))}</a>
                </td>
                <td class="col-num">${escapeHtml(player.appearances ?? 0)}</td>
                <td class="col-num">${escapeHtml(player.minutes ?? 0)}</td>
                <td class="col-num col-strong">${escapeHtml(player.goals ?? 0)}</td>
                <td class="col-num">${escapeHtml(player.assists ?? 0)}</td>
                <td class="col-num">${escapeHtml(player.goal_contributions ?? 0)}</td>
                <td class="col-num">${escapeHtml(formatNumber(player.xg))}</td>
            </tr>
        `).join("");
    } catch (error) {
        if (expectedSeq !== teamRequestSeq) {
            return;
        }
        console.error("Squad Error:", error);
        squadStatus.textContent = "Unable to load squad";
        squadBody.innerHTML = errorRow(SQUAD_COLUMNS, "Unable to load the squad.");
        squadBody.querySelector(".btn-retry")?.addEventListener("click", () => {
            if (expectedSeq === teamRequestSeq) {
                loadSquad(id, expectedSeq);
            }
        });
    }
}

async function loadTeam(id) {
    const seq = ++teamRequestSeq;
    setStatus("");

    teamCrest.innerHTML = '<span class="skeleton skeleton-crest-lg" aria-hidden="true"></span>';
    teamNameEl.textContent = "Loading team…";
    teamPositionEl.textContent = "Loading team information…";
    teamFormEl.innerHTML = '<span class="form-empty">–</span>';
    resetSummary();
    fixturesGrid.innerHTML = skeletonCards(3);
    fixturesStatus.textContent = "Loading…";
    squadBody.innerHTML = skeletonRows(8, SQUAD_COLUMNS);
    squadStatus.textContent = "Loading…";

    try {
        const team = await fetchJson(`${API_BASE}/api/teams/${encodeURIComponent(id)}`);
        if (seq !== teamRequestSeq) {
            return;
        }

        renderTeam(team);
        loadTeamFixtures(id, seq);
        loadSquad(id, seq);
    } catch (error) {
        if (seq !== teamRequestSeq) {
            return;
        }
        console.error("Team Details Error:", error);
        renderTeamError();
        fixturesGrid.innerHTML = emptyStateHtml(
            "Team not available.",
            "Choose another club from the team selector."
        );
        fixturesStatus.textContent = "";
        squadBody.innerHTML = `
            <tr>
                <td colspan="${SQUAD_COLUMNS}" class="empty-cell">No squad data available.</td>
            </tr>
        `;
        squadStatus.textContent = "";
        setStatus(
            "Unable to load team statistics. The team may not exist or the API may be unavailable.",
            () => loadTeam(id)
        );
    }
}

function populateTeamSelect() {
    const options = teams
        .map(team => `<option value="${escapeHtml(team.team_id)}">${escapeHtml(team.team_name)}</option>`)
        .join("");

    if (selectedTeamId && !teams.some(team => team.team_id === selectedTeamId)) {
        teamSelect.innerHTML = `<option value="${escapeHtml(selectedTeamId)}">Unknown team</option>${options}`;
        teamSelect.value = selectedTeamId;
        return;
    }

    teamSelect.innerHTML = options;
    teamSelect.value = selectedTeamId;
}

async function loadTeams() {
    teamSelect.disabled = true;
    teamSelect.innerHTML = '<option value="">Loading teams…</option>';
    setStatus("");

    try {
        const data = await fetchJson(`${API_BASE}/api/teams`);
        teams = data.teams || [];

        if (!teams.length) {
            throw new Error("No teams returned");
        }

        const requestedFromUrl = Boolean(new URLSearchParams(window.location.search).get("id"));
        if (!selectedTeamId) {
            selectedTeamId = teams[0].team_id;
        }

        populateTeamSelect();
        teamSelect.disabled = false;

        if (!requestedFromUrl) {
            history.replaceState(null, "", `team.html?id=${encodeURIComponent(selectedTeamId)}`);
        }

        loadTeam(selectedTeamId);
    } catch (error) {
        console.error("Teams Error:", error);
        teamSelect.innerHTML = '<option value="">Teams unavailable</option>';
        teamSelect.disabled = true;
        renderTeamError();
        fixturesGrid.innerHTML = emptyStateHtml(
            "Unable to load teams.",
            "Please check that the API is running and try again."
        );
        fixturesStatus.textContent = "";
        squadBody.innerHTML = `
            <tr>
                <td colspan="${SQUAD_COLUMNS}" class="empty-cell">Unable to load squad.</td>
            </tr>
        `;
        squadStatus.textContent = "";
        setStatus(
            "Unable to load teams. Please check that the API is running and try again.",
            loadTeams
        );
    }
}

teamSelect.addEventListener("change", () => {
    if (!teamSelect.value) {
        return;
    }
    selectedTeamId = teamSelect.value;
    history.replaceState(null, "", `team.html?id=${encodeURIComponent(selectedTeamId)}`);
    loadTeam(selectedTeamId);
});

teamRetry.addEventListener("click", () => {
    if (typeof retryHandler === "function") {
        retryHandler();
    }
});

loadTeams();
