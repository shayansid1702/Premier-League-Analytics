const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const PAGE_SIZE = 20;
const COLUMN_COUNT = 8;
const CLIENT_SORT_FIELDS = new Set(["player", "team_name"]);

const {
    escapeHtml,
    teamLogoHtml,
    skeletonRows,
    errorRow,
    paginationHtml
} = window.PL;

const playersBody = document.getElementById("players-body");
const playersStatus = document.getElementById("players-status");
const paginationEl = document.getElementById("pagination");
const playersPanel = document.querySelector(".panel");

const searchInput = document.getElementById("playerSearch");
const teamFilter = document.getElementById("teamFilter");
const sortButtons = [...document.querySelectorAll(".sort-btn")];

let sortField = "goals";
let sortDesc = true;
let currentPage = 1;
let totalPlayers = 0;
let requestSeq = 0;
let searchTimer = null;
let topScorerRanks = new Map();

async function loadTeams() {
    try {
        const response = await fetch(`${API_BASE}/api/teams`);
        if (!response.ok) {
            throw new Error(`Unable to load teams (${response.status})`);
        }
        const data = await response.json();
        const options = (data.teams || [])
            .map(team => `<option value="${escapeHtml(team.team_id)}">${escapeHtml(team.team_name)}</option>`)
            .join("");
        teamFilter.insertAdjacentHTML("beforeend", options);
    } catch (error) {
        console.error("Teams Filter Error:", error);
    }
}

async function loadTopScorers() {
    try {
        const response = await fetch(`${API_BASE}/api/players?sort=-goals&limit=3&offset=0`);
        if (!response.ok) {
            return;
        }
        const data = await response.json();
        topScorerRanks = new Map(
            (data.players || []).map((player, index) => [player.player_id, index + 1])
        );
    } catch (error) {
        console.error("Top Scorers Error:", error);
    }
}

function buildQuery() {
    const params = new URLSearchParams();
    params.set("sort", `${sortDesc ? "-" : ""}${sortField}`);
    params.set("limit", PAGE_SIZE);
    params.set("offset", (currentPage - 1) * PAGE_SIZE);

    if (teamFilter.value) {
        params.set("team_id", teamFilter.value);
    }

    const search = searchInput.value.trim();
    if (search) {
        params.set("search", search);
    }

    return params.toString();
}

function displayName(player) {
    return (
        player.known_as ||
        [player.first_name, player.last_name].filter(Boolean).join(" ") ||
        "Unknown player"
    );
}

function comparePlayers(a, b, field) {
    if (field === "player") {
        return displayName(a).localeCompare(displayName(b), "en", { sensitivity: "base" });
    }
    const teamDiff = String(a.team_name || "").localeCompare(String(b.team_name || ""), "en", { sensitivity: "base" });
    if (teamDiff !== 0) {
        return teamDiff;
    }
    return displayName(a).localeCompare(displayName(b), "en", { sensitivity: "base" });
}

// The API sorts stat columns server-side. For player and team name sorting we
// pull the filtered result set across pages (max 200 per request) and sort
// client-side so pagination still reflects the full result set.
async function fetchAllFilteredPlayers() {
    const createParams = offset => {
        const params = new URLSearchParams();
        params.set("sort", "-goals");
        params.set("limit", "200");
        params.set("offset", String(offset));

        if (teamFilter.value) {
            params.set("team_id", teamFilter.value);
        }
        const search = searchInput.value.trim();
        if (search) {
            params.set("search", search);
        }
        return params;
    };

    const fetchPage = async offset => {
        const response = await fetch(`${API_BASE}/api/players?${createParams(offset)}`);
        if (!response.ok) {
            throw new Error(`Unable to retrieve players (${response.status})`);
        }
        return response.json();
    };

    const first = await fetchPage(0);
    const total = Number(first.total) || 0;
    const players = [...(first.players || [])];

    if (players.length < total) {
        const offsets = [];
        for (let offset = players.length; offset < total; offset += 200) {
            offsets.push(offset);
        }
        const pages = await Promise.all(offsets.map(fetchPage));
        pages.forEach(page => players.push(...(page.players || [])));
    }

    return { total, players };
}

function updateSortUi() {
    sortButtons.forEach(button => {
        const isActive = button.dataset.sort === sortField;
        const label = button.dataset.label || button.dataset.sort;
        const icon = button.querySelector(".sort-icon");
        const th = button.closest("th");

        button.classList.toggle("is-active", isActive);
        if (icon) {
            icon.textContent = isActive ? (sortDesc ? "↓" : "↑") : "↕";
        }
        if (th) {
            th.setAttribute("aria-sort", isActive ? (sortDesc ? "descending" : "ascending") : "none");
        }
        button.setAttribute(
            "aria-label",
            isActive
                ? `Sort by ${label}, currently ${sortDesc ? "high to low" : "low to high"}`
                : `Sort by ${label}`
        );
    });
}

function renderStatCell(player, field) {
    const value = player[field] ?? 0;

    if (field === "yellow_cards" || field === "red_cards") {
        const count = Number(value) || 0;
        const colorClass = field === "yellow_cards" ? "card-pill-yellow" : "card-pill-red";
        return `<span class="card-pill ${colorClass}">${escapeHtml(count)}</span>`;
    }

    return `<strong class="stat-strong">${escapeHtml(value)}</strong>`;
}

function renderTeamLogoCell(player, teamName) {
    const logo = teamLogoHtml(teamName, "team-logo team-logo-sm", true);

    if (player.team_id) {
        return `
            <a
                class="logo-link"
                href="team.html?id=${encodeURIComponent(player.team_id)}"
                aria-label="${escapeHtml(teamName)} team page"
            >${logo}</a>
        `;
    }

    return logo;
}

function renderPlayerRow(player, rank) {
    const name = displayName(player);
    const teamName = player.team_name || "Unknown team";
    const goalRank = topScorerRanks.get(player.player_id);
    const topScorerClass = goalRank ? ` top-goal-scorer top-goal-scorer-${goalRank}` : "";

    const teamCell = player.team_id
        ? `<a class="team-inline-link" href="team.html?id=${encodeURIComponent(player.team_id)}"><span>${escapeHtml(teamName)}</span></a>`
        : `<span class="team-inline"><span>${escapeHtml(teamName)}</span></span>`;

    return `
        <tr class="player-row${topScorerClass}" data-player-id="${escapeHtml(player.player_id)}">
            <td class="col-rank">
                <span class="rank-pill">${escapeHtml(rank)}</span>
            </td>
            <td class="col-player">
                <a class="team-link" href="player.html?id=${encodeURIComponent(player.player_id)}">${escapeHtml(name)}</a>
            </td>
            <td class="col-logo">${renderTeamLogoCell(player, teamName)}</td>
            <td class="col-team">${teamCell}</td>
            <td class="col-num">${renderStatCell(player, "goals")}</td>
            <td class="col-num">${renderStatCell(player, "assists")}</td>
            <td class="col-num">${renderStatCell(player, "yellow_cards")}</td>
            <td class="col-num">${renderStatCell(player, "red_cards")}</td>
        </tr>
    `;
}

async function loadPlayers() {
    const seq = ++requestSeq;

    playersBody.innerHTML = skeletonRows(8, COLUMN_COUNT);
    playersStatus.textContent = "Loading players...";
    paginationEl.innerHTML = "";

    try {
        let players;
        let total;

        if (CLIENT_SORT_FIELDS.has(sortField)) {
            const data = await fetchAllFilteredPlayers();
            if (seq !== requestSeq) {
                return;
            }

            const sorted = [...data.players].sort((a, b) => {
                const diff = comparePlayers(a, b, sortField);
                return sortDesc ? -diff : diff;
            });
            total = sorted.length;

            const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
            if (currentPage > totalPages) {
                currentPage = totalPages;
            }
            const startIndex = (currentPage - 1) * PAGE_SIZE;
            players = sorted.slice(startIndex, startIndex + PAGE_SIZE);
        } else {
            const response = await fetch(`${API_BASE}/api/players?${buildQuery()}`);
            if (!response.ok) {
                throw new Error(`Unable to retrieve players (${response.status})`);
            }

            const data = await response.json();
            if (seq !== requestSeq) {
                return;
            }

            total = Number(data.total) || 0;
            players = data.players || [];
            const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

            if (currentPage > totalPages) {
                currentPage = totalPages;
                loadPlayers();
                return;
            }
        }

        totalPlayers = total;
        const totalPages = Math.max(1, Math.ceil(totalPlayers / PAGE_SIZE));

        if (!players.length) {
            playersBody.innerHTML = `
                <tr>
                    <td colspan="${COLUMN_COUNT}" class="empty-cell">
                        <p class="empty-title">No players found.</p>
                        <p class="empty-text">Try a different search or team filter.</p>
                    </td>
                </tr>
            `;
            playersStatus.textContent = "0 players";
            paginationEl.innerHTML = "";
            return;
        }

        const startRank = (currentPage - 1) * PAGE_SIZE + 1;
        playersBody.innerHTML = players
            .map((player, index) => renderPlayerRow(player, startRank + index))
            .join("");

        const start = (currentPage - 1) * PAGE_SIZE + 1;
        const end = Math.min(currentPage * PAGE_SIZE, totalPlayers);
        playersStatus.textContent = `Showing ${start}-${end} of ${totalPlayers} ${totalPlayers === 1 ? "player" : "players"}`;
        paginationEl.innerHTML = paginationHtml(currentPage, totalPages);
    } catch (error) {
        if (seq !== requestSeq) {
            return;
        }
        console.error("Players Error:", error);
        playersBody.innerHTML = errorRow(COLUMN_COUNT, "Unable to load players.");
        playersBody.querySelector(".btn-retry")?.addEventListener("click", loadPlayers);
        playersStatus.textContent = "Error";
        paginationEl.innerHTML = "";
    }
}

sortButtons.forEach(button => {
    button.addEventListener("click", () => {
        const nextField = button.dataset.sort;
        if (!nextField) {
            return;
        }

        if (nextField === sortField) {
            sortDesc = !sortDesc;
        } else {
            sortField = nextField;
            // Names read best A-Z first; stats read best highest-first.
            sortDesc = !CLIENT_SORT_FIELDS.has(nextField);
        }

        currentPage = 1;
        updateSortUi();
        loadPlayers();
    });
});

teamFilter.addEventListener("change", () => {
    currentPage = 1;
    loadPlayers();
});

searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
        currentPage = 1;
        loadPlayers();
    }, 250);
});

paginationEl.addEventListener("click", event => {
    const button = event.target.closest(".page-btn");
    if (!button || button.disabled) {
        return;
    }

    const nextPage = Number(button.dataset.page);
    const totalPages = Math.max(1, Math.ceil(totalPlayers / PAGE_SIZE));
    if (!Number.isFinite(nextPage) || nextPage < 1 || nextPage > totalPages || nextPage === currentPage) {
        return;
    }

    currentPage = nextPage;
    loadPlayers();

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    playersPanel?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
});

async function init() {
    updateSortUi();
    await Promise.all([loadTeams(), loadTopScorers()]);
    await loadPlayers();
}

init();
