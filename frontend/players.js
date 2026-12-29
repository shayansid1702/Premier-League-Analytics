/* ==========================================================================
   Players (players.html)
   Data: GET /api/players (server-side search, team filter, sort, paging),
         GET /api/teams for the club filter.
   Filters are mirrored in the URL (?search=&team=&sort=).
   ========================================================================== */

const PAGE_SIZE = 25;
const COLUMNS = 11;

const playersBody = document.getElementById("players-body");
const playersStatus = document.getElementById("players-status");
const loadMoreButton = document.getElementById("load-more");

const searchInput = document.getElementById("playerSearch");
const teamFilter = document.getElementById("teamFilter");
const sortSelect = document.getElementById("sortSelect");

const initialParams = new URLSearchParams(window.location.search);

let offset = 0;
let total = 0;
let loadingMore = false;
let requestSeq = 0;
let goalsChart = null;
let searchTimer = null;

PL.linkRows(playersBody);

/* ---------- Restore filters from the URL ---------- */
if (initialParams.get("search")) {
    searchInput.value = initialParams.get("search");
}

if (sortSelect.querySelector(`option[value="${CSS.escape(initialParams.get("sort") || "")}"]`)) {
    sortSelect.value = initialParams.get("sort");
}

function syncUrl() {
    const next = new URLSearchParams();
    const search = searchInput.value.trim();

    if (search) next.set("search", search);
    if (teamFilter.value) next.set("team", teamFilter.value);
    if (sortSelect.value !== "-goals") next.set("sort", sortSelect.value);

    history.replaceState(null, "", `${location.pathname}${next.toString() ? `?${next}` : ""}`);
}

function filterParams() {
    const params = new URLSearchParams();

    if (teamFilter.value) params.set("team_id", teamFilter.value);

    const search = searchInput.value.trim();
    if (search) params.set("search", search);

    return params;
}

function currentQuery(requestOffset = offset) {
    const params = filterParams();

    params.set("sort", sortSelect.value);
    params.set("limit", PAGE_SIZE);
    params.set("offset", requestOffset);

    return params.toString();
}

/* ---------- Rendering ---------- */
function playerRow(player, rank) {
    const href = `player.html?id=${encodeURIComponent(player.player_id)}`;
    const sortField = sortSelect.value.replace("-", "");
    const strong = field => (field === sortField ? "col-strong" : "");

    return `
        <tr class="is-link" data-href="${href}">
            <td class="text-start dim">${rank}</td>
            <td class="text-start">
                <a class="team-cell" href="${href}">
                    ${PL.crest(player.team_name, { size: "sm", shortName: player.team_short_name })}
                    <span>${PL.esc(PL.playerName(player))}</span>
                </a>
            </td>
            <td class="text-start col-optional dim">${PL.esc(player.team_name || "\u2013")}</td>
            <td>${PL.fmt(player.appearances)}</td>
            <td class="col-optional dim">${PL.fmt(player.minutes)}</td>
            <td class="${strong("goals") || "col-strong"}">${PL.fmt(player.goals)}</td>
            <td class="${strong("assists")}">${PL.fmt(player.assists)}</td>
            <td class="${strong("goal_contributions")}">${PL.fmt(player.goal_contributions)}</td>
            <td class="${strong("xg")}">${PL.fmt(player.xg, 2)}</td>
            <td class="col-optional ${strong("yellow_cards")}">${PL.fmt(player.yellow_cards)}</td>
            <td class="col-optional">${PL.fmt(player.red_cards)}</td>
        </tr>
    `;
}

/* ---------- Loaders ---------- */
async function loadTeams() {
    try {
        const data = await PL.api("/api/teams");
        const wanted = initialParams.get("team");

        teamFilter.insertAdjacentHTML("beforeend", (data.teams || [])
            .slice()
            .sort((a, b) => a.team_name.localeCompare(b.team_name))
            .map(team => `<option value="${PL.esc(team.team_id)}">${PL.esc(team.team_name)}</option>`)
            .join(""));

        if (wanted && teamFilter.querySelector(`option[value="${CSS.escape(wanted)}"]`)) {
            teamFilter.value = wanted;
        }
    } catch (error) {
        console.error("Teams Error:", error);
    }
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
        playersBody.innerHTML = PL.skeletonRows(COLUMNS, 8);
        syncUrl();
    } else {
        loadingMore = true;
    }

    playersStatus.textContent = "Loading\u2026";
    loadMoreButton.disabled = true;

    try {
        const data = await PL.api(`/api/players?${currentQuery(requestOffset)}`);

        // A newer filter/search change superseded this request.
        if (seq !== requestSeq) {
            return;
        }

        total = data.total;

        if (reset) {
            playersBody.innerHTML = "";
        }

        if (reset && !data.players.length) {
            playersStatus.textContent = "0 players";
            loadMoreButton.hidden = true;
            PL.renderState(playersBody, {
                kind: "empty",
                title: "No players match",
                message: "Try a different name or clear the club filter.",
                colspan: COLUMNS
            });
            renderGoalsChart([]);
            return;
        }

        const startRank = requestOffset + 1;
        const before = playersBody.children.length;

        playersBody.insertAdjacentHTML(
            "beforeend",
            data.players.map((player, index) => playerRow(player, startRank + index)).join("")
        );
        PL.reveal(Array.from(playersBody.children).slice(before));

        offset = requestOffset + data.players.length;

        playersStatus.textContent = `Showing ${offset} of ${total} players`;

        loadMoreButton.hidden = false;
        loadMoreButton.disabled = offset >= total;
        loadMoreButton.textContent = offset >= total ? "All players loaded" : "Load more players";

        if (reset) {
            loadGoalsChart(seq);
        }

    } catch (error) {
        if (seq === requestSeq) {
            console.error("Players Error:", error);
            playersStatus.textContent = "Unable to load players";

            if (reset) {
                PL.renderState(playersBody, {
                    kind: "error",
                    title: "Couldn't load players",
                    message: PL.errorMessage(error),
                    onRetry: () => loadPlayers({ reset: true }),
                    colspan: COLUMNS
                });
            } else {
                loadMoreButton.disabled = false;
                loadMoreButton.textContent = "Retry loading more";
            }
        }
    } finally {
        if (!reset) {
            loadingMore = false;
        }
    }
}

function renderGoalsChart(players) {
    const canvas = document.getElementById("playerGoalsChart");

    if (goalsChart) {
        goalsChart.destroy();
        goalsChart = null;
    }

    const box = canvas.parentElement;
    box.querySelector(".chart-empty")?.remove();
    canvas.hidden = !players.length;

    if (!players.length) {
        box.insertAdjacentHTML("beforeend", '<p class="chart-empty">No goals scored by players matching these filters yet.</p>');
        return;
    }

    goalsChart = new Chart(canvas, {
        type: "bar",
        data: {
            labels: players.map(player => PL.playerName(player)),
            datasets: [{
                label: "Goals",
                data: players.map(player => player.goals),
                backgroundColor: players.map((_, i) => (i === 0 ? PL.COLORS.accent : PL.COLORS.brand)),
                borderRadius: 6,
                maxBarThickness: 22
            }]
        },
        options: {
            indexAxis: "y",
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        afterLabel: item => players[item.dataIndex].team_name || ""
                    }
                }
            },
            scales: {
                x: { beginAtZero: true, ticks: { precision: 0 } },
                y: { grid: { display: false } }
            }
        }
    });

    PL.describeChart(
        canvas,
        `Top scorers: ${players.map(p => `${PL.playerName(p)} ${p.goals}`).join(", ")}.`
    );
}

async function loadGoalsChart(seq) {
    try {
        const params = filterParams();
        params.set("sort", "-goals");
        params.set("limit", 10);
        params.set("offset", 0);

        const data = await PL.api(`/api/players?${params}`);

        // Skip stale charts if filters changed while loading.
        if (seq !== requestSeq) {
            return;
        }

        renderGoalsChart(data.players.filter(player => player.goals > 0));
    } catch (error) {
        console.error("Chart Error:", error);
    }
}

function leaderHTML(player) {
    return `<a class="truncate link-inherit" href="player.html?id=${encodeURIComponent(player.player_id)}">${PL.esc(PL.playerName(player))}</a>`;
}

async function loadKpis() {
    const targets = [
        ["top-scorer", "goals", 0, "goals"],
        ["top-assists", "assists", 0, "assists"],
        ["top-xg", "xg", 2, "xG"]
    ];

    try {
        const [goalsData, assistsData, xgData] = await Promise.all([
            PL.api("/api/players?sort=-goals&limit=1&offset=0"),
            PL.api("/api/players?sort=-assists&limit=1&offset=0"),
            PL.api("/api/players?sort=-xg&limit=1&offset=0")
        ]);

        PL.countUp(document.getElementById("total-players"), goalsData.total);

        [goalsData, assistsData, xgData].forEach((data, index) => {
            const [id, field, decimals, unit] = targets[index];
            const player = data.players[0];

            document.getElementById(id).innerHTML = player ? leaderHTML(player) : "\u2013";
            document.getElementById(`${id}-sub`).innerHTML = player
                ? `<strong>${PL.fmt(player[field], decimals)}</strong> ${unit} &middot; ${PL.esc(player.team_name || "")}`
                : "No data yet";
        });

        PL.reveal(document.querySelectorAll("#kpi-grid > *"));

    } catch (error) {
        console.error("KPI Error:", error);
        ["total-players", ...targets.map(t => t[0])].forEach(id => {
            document.getElementById(id).textContent = "\u2013";
        });
    }
}

/* ---------- Events ---------- */
loadMoreButton.addEventListener("click", () => loadPlayers());

sortSelect.addEventListener("change", () => loadPlayers({ reset: true }));
teamFilter.addEventListener("change", () => loadPlayers({ reset: true }));

searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadPlayers({ reset: true }), 300);
});

loadKpis();
// Teams first so a ?team= filter in the URL is applied to the first request.
loadTeams().then(() => loadPlayers({ reset: true }));
