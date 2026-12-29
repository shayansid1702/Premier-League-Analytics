const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const {
    escapeHtml,
    teamLogoHtml,
    formHtml,
    ordinal,
    signed,
    formatNumber,
    skeletonRows,
    errorRow,
    fixtureRowHtml
} = window.PL;

// Get the selected team's ID from the URL.
const params = new URLSearchParams(window.location.search);
const teamId = params.get("id");

const FIXTURE_COLUMNS = 5;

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

function kickoffTime(value) {
    const date = new Date(String(value || "").replace(" ", "T"));
    return Number.isNaN(date.getTime()) ? 0 : date.getTime();
}

async function loadTeamFixtures(id) {
    const fixturesBody = document.getElementById("team-fixtures-body");
    const fixturesStatus = document.getElementById("team-fixtures-status");

    fixturesBody.innerHTML = skeletonRows(8, FIXTURE_COLUMNS);
    fixturesStatus.textContent = "Loading…";

    try {
        const response = await fetch(`${API_BASE}/api/fixtures`);

        if (!response.ok) {
            throw new Error(`Unable to fetch fixtures (${response.status})`);
        }

        const data = await response.json();

        const fixtures = (data.fixtures || [])
            .filter(match => match.home_team_id === id || match.away_team_id === id)
            .sort((a, b) => kickoffTime(b.kickoff_at) - kickoffTime(a.kickoff_at));

        fixturesStatus.textContent = `${fixtures.length} ${fixtures.length === 1 ? "match" : "matches"}`;

        if (!fixtures.length) {
            fixturesBody.innerHTML = `
                <tr>
                    <td colspan="${FIXTURE_COLUMNS}" class="empty-cell">
                        <p class="empty-title">No fixtures available for this team.</p>
                        <p class="empty-text">Run the fixtures pipeline to populate the schedule.</p>
                    </td>
                </tr>
            `;
            return;
        }

        fixturesBody.innerHTML = fixtures
            .map(match => fixtureRowHtml(match, { perspectiveTeamId: id }))
            .join("");
    } catch (error) {
        console.error("Team Fixtures Error:", error);
        fixturesStatus.textContent = "Unable to load fixtures";
        fixturesBody.innerHTML = errorRow(FIXTURE_COLUMNS, "Unable to load fixtures.");
        fixturesBody.querySelector(".btn-retry")?.addEventListener("click", () => {
            loadTeamFixtures(id);
        });
    }
}

async function loadSquad(id) {
    const squadBody = document.getElementById("squad-body");
    const squadStatus = document.getElementById("squad-status");

    squadBody.innerHTML = skeletonRows(8, 7);
    squadStatus.textContent = "Loading…";

    try {
        const response = await fetch(
            `${API_BASE}/api/teams/${encodeURIComponent(id)}/players`
        );

        if (!response.ok) {
            throw new Error(`Unable to fetch squad (${response.status})`);
        }

        const data = await response.json();
        const players = data.players || [];

        squadStatus.textContent = `${players.length} players`;

        if (!players.length) {
            squadBody.innerHTML = `
                <tr>
                    <td colspan="7" class="empty-cell">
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
        console.error("Squad Error:", error);
        squadStatus.textContent = "Unable to load squad";
        squadBody.innerHTML = errorRow(7, "Unable to load the squad.");
        squadBody.querySelector(".btn-retry")?.addEventListener("click", () => loadSquad(id));
    }
}

function clearTeamContent() {
    const fixturesBody = document.getElementById("team-fixtures-body");
    const squadBody = document.getElementById("squad-body");

    fixturesBody.innerHTML = "";
    squadBody.innerHTML = "";
    document.getElementById("team-fixtures-status").textContent = "";
    document.getElementById("squad-status").textContent = "";
}

async function loadTeamDetails() {
    const status = document.getElementById("team-status");
    const teamNameEl = document.getElementById("team-name");
    const teamPositionEl = document.getElementById("team-position");
    const teamFormEl = document.getElementById("team-form");

    if (!teamId) {
        teamNameEl.textContent = "Team not found";
        teamPositionEl.textContent = "No team selected. Return to the League Table and choose a club.";
        teamFormEl.innerHTML = '<span class="form-empty">–</span>';
        clearTeamContent();
        return;
    }

    try {
        status.hidden = true;

        const response = await fetch(
            `${API_BASE}/api/teams/${encodeURIComponent(teamId)}`
        );

        if (!response.ok) {
            throw new Error(`Unable to fetch team statistics (${response.status})`);
        }

        const team = await response.json();

        teamNameEl.innerHTML = `
            ${teamLogoHtml(team.team_name, "team-logo team-logo-xl")}
            <span>${escapeHtml(team.team_name)}</span>
        `;

        teamPositionEl.textContent = `${ordinal(team.position)} in the Premier League`;
        teamFormEl.innerHTML = formHtml(team.form);

        setText("team-position-table", ordinal(team.position));
        setText("team-points", team.points);
        setText("team-played", team.played);
        setText("team-wins", team.won);
        setText("team-drawn", team.drawn);
        setText("team-lost", team.lost);
        setText("team-goals", team.goals_for);
        setText("team-conceded", team.goals_against);
        setText("team-difference", signed(team.goal_difference));
        setText("team-win-percentage", `${formatNumber(team.win_percentage)}%`);
        setText("team-goals-per-match", formatNumber(team.goals_per_match));

        document.title = `${team.team_name} | Premier League Analytics`;

        loadTeamFixtures(teamId);
        loadSquad(teamId);
    } catch (error) {
        console.error("Team Details Error:", error);
        teamNameEl.textContent = "Team not found";
        teamPositionEl.textContent = "";
        teamFormEl.innerHTML = '<span class="form-empty">–</span>';
        clearTeamContent();
        status.hidden = false;
        status.textContent = "Unable to load team statistics. The team may not exist or the API may be unavailable.";
    }
}

loadTeamDetails();
