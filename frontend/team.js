const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const { escapeHtml, teamLogoHtml, formHtml, ordinal, signed, formatNumber, errorRow } = window.PL;

// Get the selected team's ID from the URL.
const params = new URLSearchParams(window.location.search);
const teamId = params.get("id");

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

async function loadSquad(id) {
    const squadBody = document.getElementById("squad-body");
    const squadStatus = document.getElementById("squad-status");

    squadBody.innerHTML = `
        <tr>
            <td colspan="7" class="empty-cell">Loading squad…</td>
        </tr>
    `;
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

async function loadTeamDetails() {
    const status = document.getElementById("team-status");
    const teamNameEl = document.getElementById("team-name");
    const teamPositionEl = document.getElementById("team-position");
    const teamFormEl = document.getElementById("team-form");
    const squadBody = document.getElementById("squad-body");

    if (!teamId) {
        teamNameEl.textContent = "Team not found";
        teamPositionEl.textContent = "No team selected. Return to the Teams page to choose a club.";
        squadBody.innerHTML = "";
        document.getElementById("squad-status").textContent = "";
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

        loadSquad(teamId);
    } catch (error) {
        console.error("Team Details Error:", error);
        teamNameEl.textContent = "Team not found";
        teamPositionEl.textContent = "";
        teamFormEl.innerHTML = '<span class="form-empty">–</span>';
        squadBody.innerHTML = "";
        document.getElementById("squad-status").textContent = "";
        status.hidden = false;
        status.textContent = "Unable to load team statistics. The team may not exist or the API may be unavailable.";
    }
}

loadTeamDetails();
