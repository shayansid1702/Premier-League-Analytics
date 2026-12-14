const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const params = new URLSearchParams(window.location.search);
const playerId = params.get("id");

function formatNumber(value, decimals = 2) {
    if (value === null || value === undefined || value === "") {
        return "-";
    }

    return Number(value).toFixed(decimals);
}

function displayName(player) {
    return (
        player.known_as ||
        [player.first_name, player.last_name].filter(Boolean).join(" ") ||
        "Unknown player"
    );
}

function statRow(label, value) {
    return `
        <tr>
            <th>${label}</th>
            <td>${value}</td>
        </tr>
    `;
}

async function loadPlayer() {

    const status = document.getElementById("player-status");
    const statsBody = document.getElementById("player-stats-body");

    if (!playerId) {
        status.textContent = "No player selected. Please return to the players page.";
        document.getElementById("player-name").textContent = "Player Not Found";
        return;
    }

    try {
        status.textContent = "Loading player statistics...";

        const response = await fetch(
            `${API_BASE}/api/players/${encodeURIComponent(playerId)}`
        );

        if (!response.ok) {
            throw new Error("Unable to fetch player statistics.");
        }

        const player = await response.json();

        const logo =
            typeof teamLogos !== "undefined"
                ? (teamLogos[player.team_name] || "")
                : "";

        document.getElementById("player-name").innerHTML = `
            ${logo ? `<img src="${logo}" alt="" class="team-logo team-logo-lg">` : ""}
            ${displayName(player)}
        `;

        const teamLink = document.getElementById("player-team");
        teamLink.textContent = player.team_name || "Unknown team";

        if (player.team_id) {
            teamLink.href = `team.html?id=${encodeURIComponent(player.team_id)}`;
        }

        document.getElementById("player-season").textContent =
            player.season || "-";

        document.getElementById("player-goals").textContent = player.goals;
        document.getElementById("player-assists").textContent = player.assists;
        document.getElementById("player-xg").textContent = formatNumber(player.xg);
        document.getElementById("player-minutes").textContent = player.minutes;

        statsBody.innerHTML = [
            statRow("Appearances", player.appearances),
            statRow("Starts", player.starts),
            statRow("Minutes", player.minutes),
            statRow("Goals", player.goals),
            statRow("Assists", player.assists),
            statRow("Goal Contributions", player.goal_contributions),
            statRow("Goals per 90", formatNumber(player.goals_per_90)),
            statRow("Assists per 90", formatNumber(player.assists_per_90)),
            statRow("Expected Goals (xG)", formatNumber(player.xg)),
            statRow("Expected Assists (xA)", formatNumber(player.xa)),
            statRow("Expected Goals Conceded (xGC)", formatNumber(player.xgc)),
            statRow("xG per 90", formatNumber(player.xg_per_90)),
            statRow("xA per 90", formatNumber(player.xa_per_90)),
            statRow("Yellow Cards", player.yellow_cards),
            statRow("Red Cards", player.red_cards),
            statRow("Saves", player.saves),
            statRow("Goals Conceded on Pitch", player.goals_conceded_on_pitch),
            statRow("Tackles", player.tackles),
            statRow("Recoveries", player.recoveries),
            statRow(
                "Clearances, Blocks & Interceptions",
                player.clearances_blocks_interceptions
            ),
            statRow("Penalties Saved", player.penalties_saved),
            statRow("Penalties Missed", player.penalties_missed),
            statRow("Own Goals", player.own_goals)
        ].join("");

        status.textContent = "Player statistics loaded successfully.";

    } catch (error) {
        console.error("Player Details Error:", error);
        status.textContent = "Unable to load player statistics.";
        statsBody.innerHTML = `
            <tr>
                <td class="text-muted">No statistics available.</td>
            </tr>
        `;
    }
}

loadPlayer();
