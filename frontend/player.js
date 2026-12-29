const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const { escapeHtml, teamLogoHtml, formatNumber } = window.PL;

const params = new URLSearchParams(window.location.search);
const playerId = params.get("id");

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
            <th scope="row">${escapeHtml(label)}</th>
            <td>${escapeHtml(value ?? "–")}</td>
        </tr>
    `;
}

async function loadPlayer() {
    const status = document.getElementById("player-status");
    const statsBody = document.getElementById("player-stats-body");
    const nameEl = document.getElementById("player-name");
    const crestEl = document.getElementById("player-crest");

    if (!playerId) {
        nameEl.textContent = "Player not found";
        crestEl.innerHTML = "";
        statsBody.innerHTML = `
            <tr>
                <td class="empty-cell">No statistics available.</td>
            </tr>
        `;
        status.hidden = false;
        status.textContent = "No player selected. Return to the Player Statistics page to choose a player.";
        return;
    }

    try {
        status.hidden = true;

        const response = await fetch(
            `${API_BASE}/api/players/${encodeURIComponent(playerId)}`
        );

        if (!response.ok) {
            throw new Error(`Unable to fetch player statistics (${response.status})`);
        }

        const player = await response.json();

        crestEl.innerHTML = teamLogoHtml(player.team_name, "team-logo team-logo-xl");
        nameEl.textContent = displayName(player);

        const teamLink = document.getElementById("player-team");
        teamLink.textContent = player.team_name || "Unknown team";
        if (player.team_id) {
            teamLink.href = `team.html?id=${encodeURIComponent(player.team_id)}`;
        }

        document.getElementById("player-season").textContent = player.season || "–";
        document.title = `${displayName(player)} | Premier League Analytics`;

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
            statRow("Clearances, Blocks & Interceptions", player.clearances_blocks_interceptions),
            statRow("Penalties Saved", player.penalties_saved),
            statRow("Penalties Missed", player.penalties_missed),
            statRow("Own Goals", player.own_goals)
        ].join("");
    } catch (error) {
        console.error("Player Details Error:", error);
        nameEl.textContent = "Player not found";
        crestEl.innerHTML = "";
        statsBody.innerHTML = `
            <tr>
                <td class="empty-cell">No statistics available.</td>
            </tr>
        `;
        status.hidden = false;
        status.textContent = "Unable to load player statistics. The player may not exist or the API may be unavailable.";
    }
}

loadPlayer();
