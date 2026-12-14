const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const PAGE_SIZE = 25;

const playersBody = document.getElementById("players-body");
const playersStatus = document.getElementById("players-status");
const loadMoreButton = document.getElementById("load-more");

const searchInput = document.getElementById("playerSearch");
const teamFilter = document.getElementById("teamFilter");
const sortSelect = document.getElementById("sortSelect");

let offset = 0;
let total = 0;
let loadingMore = false;
let requestSeq = 0;
let goalsChart = null;
let searchTimer = null;

function formatNumber(value, decimals = 2) {
    if (value === null || value === undefined || value === "") {
        return "-";
    }

    return Number(value).toFixed(decimals);
}

async function loadTeams() {

    try {
        const response = await fetch(`${API_BASE}/api/teams`);

        if (!response.ok) {
            throw new Error("Failed to fetch teams");
        }

        const data = await response.json();

        const options = data.teams
            .map(team => `
                <option value="${team.team_id}">
                    ${team.team_name}
                </option>
            `)
            .join("");

        teamFilter.insertAdjacentHTML("beforeend", options);

    } catch (error) {
        console.error("Teams Error:", error);
    }
}

function currentQuery(requestOffset = offset) {

    const params = new URLSearchParams();

    params.set("sort", sortSelect.value);
    params.set("limit", PAGE_SIZE);
    params.set("offset", requestOffset);

    if (teamFilter.value) {
        params.set("team_id", teamFilter.value);
    }

    const search = searchInput.value.trim();

    if (search) {
        params.set("search", search);
    }

    return params.toString();
}

function playerRow(player, rank) {

    const logo =
        typeof teamLogos !== "undefined"
            ? (teamLogos[player.team_name] || "")
            : "";

    const name =
        player.known_as ||
        [player.first_name, player.last_name].filter(Boolean).join(" ");

    return `
        <tr>
            <td class="rank">${rank}</td>

            <td>
                <a href="player.html?id=${encodeURIComponent(player.player_id)}"
                   class="team-link">
                    ${name}
                </a>
            </td>

            <td>
                ${logo ? `<img src="${logo}" alt="" class="team-logo team-logo-sm">` : ""}
                ${player.team_name || "-"}
            </td>

            <td>${player.appearances}</td>
            <td>${player.minutes}</td>
            <td><strong>${player.goals}</strong></td>
            <td>${player.assists}</td>
            <td>${player.goal_contributions}</td>
            <td>${formatNumber(player.xg)}</td>
            <td>${player.yellow_cards}</td>
            <td>${player.red_cards}</td>
        </tr>
    `;
}

async function loadPlayers({ reset = false } = {}) {

    // "Load more" cannot run twice at once, but filter changes always win.
    if (!reset && loadingMore) {
        return;
    }

    const seq = ++requestSeq;
    const requestOffset = reset ? 0 : offset;

    if (reset) {
        offset = 0;
        loadingMore = false;
        playersBody.innerHTML = "";
    } else {
        loadingMore = true;
    }

    playersStatus.textContent = "Loading...";
    loadMoreButton.disabled = true;

    try {
        const response = await fetch(
            `${API_BASE}/api/players?${currentQuery(requestOffset)}`
        );

        if (!response.ok) {
            throw new Error("Unable to retrieve players");
        }

        const data = await response.json();

        // A newer filter/search change superseded this request.
        if (seq !== requestSeq) {
            return;
        }

        total = data.total;

        const startRank = requestOffset + 1;

        playersBody.insertAdjacentHTML(
            "beforeend",
            data.players.map((player, index) => playerRow(player, startRank + index)).join("")
        );

        offset = requestOffset + data.players.length;

        playersStatus.textContent = `Showing ${offset} of ${total} players`;

        loadMoreButton.disabled = offset >= total;
        loadMoreButton.textContent =
            offset >= total ? "All players loaded" : "Load more players";

        if (reset) {
            loadGoalsChart();
        }

    } catch (error) {
        if (seq === requestSeq) {
            console.error("Players Error:", error);
            playersStatus.textContent = "Unable to load players";
        }
    } finally {
        if (!reset) {
            loadingMore = false;
        }
    }
}

async function loadGoalsChart() {

    try {
        const params = new URLSearchParams({
            sort: "-goals",
            limit: 10,
            offset: 0
        });

        if (teamFilter.value) {
            params.set("team_id", teamFilter.value);
        }

        const search = searchInput.value.trim();

        if (search) {
            params.set("search", search);
        }

        const response = await fetch(`${API_BASE}/api/players?${params}`);

        if (!response.ok) {
            return;
        }

        const data = await response.json();
        const players = data.players;

        if (goalsChart) {
            goalsChart.destroy();
        }

        goalsChart = new Chart(
            document.getElementById("playerGoalsChart"),
            {
                type: "bar",

                data: {
                    labels: players.map(player => player.known_as),

                    datasets: [{
                        label: "Goals",
                        data: players.map(player => player.goals),
                        backgroundColor: "#00ff87",
                        borderRadius: 6
                    }]
                },

                options: {
                    indexAxis: "y",
                    responsive: true,
                    plugins: {
                        legend: {
                            display: false
                        }
                    },
                    scales: {
                        x: {
                            beginAtZero: true
                        }
                    }
                }
            }
        );

    } catch (error) {
        console.error("Chart Error:", error);
    }
}

async function loadKpis() {

    try {
        const [goals, assists, xg] = await Promise.all([
            fetch(`${API_BASE}/api/players?sort=-goals&limit=1&offset=0`),
            fetch(`${API_BASE}/api/players?sort=-assists&limit=1&offset=0`),
            fetch(`${API_BASE}/api/players?sort=-xg&limit=1&offset=0`)
        ]);

        const goalsData = await goals.json();
        const assistsData = await assists.json();
        const xgData = await xg.json();

        const topScorer = goalsData.players[0];
        const topAssists = assistsData.players[0];
        const topXg = xgData.players[0];

        document.getElementById("total-players").textContent = goalsData.total;

        document.getElementById("top-scorer").textContent =
            topScorer ? `${topScorer.known_as} (${topScorer.goals})` : "--";

        document.getElementById("top-assists").textContent =
            topAssists ? `${topAssists.known_as} (${topAssists.assists})` : "--";

        document.getElementById("top-xg").textContent =
            topXg ? `${topXg.known_as} (${formatNumber(topXg.xg)})` : "--";

    } catch (error) {
        console.error("KPI Error:", error);
    }
}

loadMoreButton.addEventListener("click", () => loadPlayers());

sortSelect.addEventListener("change", () => loadPlayers({ reset: true }));
teamFilter.addEventListener("change", () => loadPlayers({ reset: true }));

searchInput.addEventListener("input", () => {

    clearTimeout(searchTimer);

    searchTimer = setTimeout(
        () => loadPlayers({ reset: true }),
        300
    );
});

loadTeams();
loadKpis();
loadPlayers({ reset: true });
