const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

// Get the selected team's ID from the URL
const params = new URLSearchParams(window.location.search);
const teamId = params.get("id");

function teamLogoUrl(teamName) {
    return typeof teamLogos !== "undefined" ? (teamLogos[teamName] || "") : "";
}

function formatNumber(value, decimals = 2) {
    if (value === null || value === undefined || value === "") {
        return "-";
    }

    return Number(value).toFixed(decimals);
}

async function loadSquad(id) {

    const squadBody = document.getElementById("squad-body");
    const squadStatus = document.getElementById("squad-status");

    try {
        const response = await fetch(
            `${API_BASE}/api/teams/${encodeURIComponent(id)}/players`
        );

        if (!response.ok) {
            throw new Error("Unable to fetch squad");
        }

        const data = await response.json();

        squadStatus.textContent = `${data.count} players`;

        if (!data.players.length) {
            squadBody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-muted">No squad data available.</td>
                </tr>
            `;
            return;
        }

        squadBody.innerHTML = data.players.map(player => `
            <tr>
                <td>
                    <a href="player.html?id=${encodeURIComponent(player.player_id)}"
                       class="team-link">
                        ${player.known_as || `${player.first_name} ${player.last_name}`}
                    </a>
                </td>
                <td>${player.appearances}</td>
                <td>${player.minutes}</td>
                <td>${player.goals}</td>
                <td>${player.assists}</td>
                <td>${player.goal_contributions}</td>
                <td>${formatNumber(player.xg)}</td>
            </tr>
        `).join("");

    } catch (error) {
        console.error("Squad Error:", error);
        squadStatus.textContent = "Unable to load squad";
    }
}

async function loadTeamDetails() {

    const status = document.getElementById("team-status");

    if (!teamId) {
        status.textContent = "No team selected. Please return to the dashboard.";
        document.getElementById("team-name").textContent = "Team Not Found";
        return;
    }

    try {
        status.textContent = "Loading team statistics...";

        const response = await fetch(
            `${API_BASE}/api/teams/${encodeURIComponent(teamId)}`
        );

        if (!response.ok) {
            throw new Error("Unable to fetch team statistics.");
        }

        const team = await response.json();

        const logo = teamLogoUrl(team.team_name);

        document.getElementById("team-name").innerHTML = `
            ${logo ? `<img src="${logo}" alt="${team.team_name}" class="team-logo team-logo-lg">` : ""}
            ${team.team_name}
        `;

        document.getElementById("team-position").textContent =
            `League Position: ${team.position}`;

        document.getElementById("team-points").textContent = team.points;
        document.getElementById("team-wins").textContent = team.won;
        document.getElementById("team-goals").textContent = team.goals_for;
        document.getElementById("team-win-percentage").textContent =
            `${team.win_percentage}%`;

        document.getElementById("team-played").textContent = team.played;
        document.getElementById("team-drawn").textContent = team.drawn;
        document.getElementById("team-lost").textContent = team.lost;
        document.getElementById("team-conceded").textContent =
            team.goals_against;
        document.getElementById("team-difference").textContent =
            team.goal_difference;
        document.getElementById("team-goals-per-match").textContent =
            team.goals_per_match;
        document.getElementById("team-form").textContent =
            team.form || "No form available";

        status.textContent = "Team statistics loaded successfully.";

        loadSquad(teamId);

    } catch (error) {
        console.error("Team Details Error:", error);
        status.textContent = "Unable to load team statistics.";
    }
}

loadTeamDetails();
