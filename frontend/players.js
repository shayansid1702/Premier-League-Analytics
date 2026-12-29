const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const PAGE_SIZE = 25;
const COLUMN_COUNT = 7;

const SORTABLE_STATS = new Set(["goals", "assists", "yellow_cards", "red_cards"]);

const { escapeHtml, teamLogoHtml, skeletonRows, errorRow } = window.PL;

const playersBody = document.getElementById("players-body");
const playersStatus = document.getElementById("players-status");
const playersPagination = document.getElementById("players-pagination");
const prevButton = document.getElementById("prev-page");
const nextButton = document.getElementById("next-page");

const searchInput = document.getElementById("playerSearch");
const teamFilter = document.getElementById("teamFilter");
const sortableHeaders = [...document.querySelectorAll("th.sortable")];

let activeStat = "goals";
let sortDescending = true;
let page = 0;
let total = 0;
let requestSeq = 0;
let searchTimer = null;

async function loadTeams() {
    try {
        const response = await fetch(`${API_BASE}/api/teams`);

        if (!response.ok) {
            throw new Error("Failed to fetch teams");
        }

        const data = await response.json();

        const options = (data.teams || [])
            .map(team => `
                <option value="${escapeHtml(team.team_id)}">${escapeHtml(team.team_name)}</option>
            `)
            .join("");

        teamFilter.insertAdjacentHTML("beforeend", options);
    } catch (error) {
        console.error("Teams Error:", error);
    }
}

function buildQuery(requestPage) {
    const params = new URLSearchParams();

    params.set("sort", `${sortDescending ? "-" : ""}${activeStat}`);
    params.set("limit", PAGE_SIZE);
    params.set("offset", requestPage * PAGE_SIZE);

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

function updateSortUi() {
    sortableHeaders.forEach(header => {
        const field = header.dataset.sort;
        const isActive = field === activeStat;
        const arrow = header.querySelector(".sort-arrow");

        header.setAttribute(
            "aria-sort",
            isActive ? (sortDescending ? "descending" : "ascending") : "none"
        );

        if (arrow) {
            arrow.textContent = isActive ? (sortDescending ? "↓" : "↑") : "";
        }
    });
}

function cardPill(kind, value) {
    const count = Number(value) || 0;
    const activeClass = kind === "yellow" ? "card-pill-yellow" : "card-pill-red";

    return `<span class="card-pill ${count > 0 ? activeClass : "card-pill-zero"}">${count}</span>`;
}

function renderStatCell(player, field) {
    const value = player[field] ?? 0;

    if (field === "yellow_cards") {
        return cardPill("yellow", value);
    }
    if (field === "red_cards") {
        return cardPill("red", value);
    }

    return escapeHtml(value);
}

function renderPlayerRow(player, rank) {
    const name = displayName(player);
    const teamName = player.team_name || "–";

    const teamInner = `
        ${teamLogoHtml(teamName, "team-logo team-logo-sm", true)}
        <span>${escapeHtml(teamName)}</span>
    `;

    const teamCell = player.team_id
        ? `<a class="team-inline-link" href="team.html?id=${encodeURIComponent(player.team_id)}">${teamInner}</a>`
        : `<span class="team-inline">${teamInner}</span>`;

    const statCells = ["goals", "assists", "yellow_cards", "red_cards"]
        .map(field => `<td class="col-num col-strong">${renderStatCell(player, field)}</td>`)
        .join("");

    return `
        <tr>
            <td class="col-rank">${rank}</td>
            <td class="col-player">
                <a class="team-link" href="player.html?id=${encodeURIComponent(player.player_id)}">${escapeHtml(name)}</a>
            </td>
            <td class="col-team">${teamCell}</td>
            ${statCells}
        </tr>
    `;
}

// Client-side name sort is applied inside a server-sorted page only when the
// user picks the Player column; otherwise the API sorts by the chosen stat.
async function loadPlayers({ reset = false } = {}) {
    const seq = ++requestSeq;
    const requestPage = reset ? 0 : page;

    if (reset) {
        page = 0;
        playersBody.innerHTML = skeletonRows(8, COLUMN_COUNT);
    }

    playersStatus.textContent = "Loading players…";
    prevButton.disabled = true;
    nextButton.disabled = true;

    try {
        const response = await fetch(
            `${API_BASE}/api/players?${buildQuery(requestPage)}`
        );

        if (!response.ok) {
            throw new Error(`Unable to retrieve players (${response.status})`);
        }

        const data = await response.json();

        if (seq !== requestSeq) {
            return;
        }

        total = Number(data.total) || 0;
        let players = data.players || [];

        // Name sorting happens client-side within the current page because
        // the API only sorts by numeric stat fields.
        if (activeStat === "name") {
            players = [...players].sort((a, b) => {
                const nameA = displayName(a).toLowerCase();
                const nameB = displayName(b).toLowerCase();
                return sortDescending
                    ? nameB.localeCompare(nameA)
                    : nameA.localeCompare(nameB);
            });
        }

        const rowsHtml = players
            .map((player, index) => renderPlayerRow(player, requestPage * PAGE_SIZE + index + 1))
            .join("");

        playersBody.innerHTML = rowsHtml || `
            <tr>
                <td colspan="${COLUMN_COUNT}" class="empty-cell">
                    <p class="empty-title">No players found.</p>
                    <p class="empty-text">Try a different search or team filter.</p>
                </td>
            </tr>
        `;

        page = requestPage;

        const maxPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);

        playersStatus.textContent = total === 0
            ? "0 players"
            : `${total} players`;

        playersPagination.textContent = total === 0
            ? ""
            : `Page ${page + 1} of ${maxPage + 1}`;

        prevButton.disabled = page === 0;
        nextButton.disabled = page >= maxPage;
    } catch (error) {
        if (seq !== requestSeq) {
            return;
        }

        console.error("Players Error:", error);
        playersBody.innerHTML = errorRow(COLUMN_COUNT, "Unable to load players.");
        playersBody.querySelector(".btn-retry")?.addEventListener("click", () => {
            loadPlayers({ reset: true });
        });
        playersStatus.textContent = "Error";
        playersPagination.textContent = "";
        prevButton.disabled = true;
        nextButton.disabled = true;
    }
}

prevButton.addEventListener("click", () => {
    if (page > 0) {
        page -= 1;
        loadPlayers();
    }
});

nextButton.addEventListener("click", () => {
    if (page < Math.floor((total - 1) / PAGE_SIZE)) {
        page += 1;
        loadPlayers();
    }
});

sortableHeaders.forEach(header => {
    header.addEventListener("click", () => {
        const field = header.dataset.sort;

        if (!field) {
            return;
        }

        if (field === activeStat) {
            sortDescending = !sortDescending;
        } else {
            activeStat = field;
            sortDescending = field !== "name";
        }

        updateSortUi();
        loadPlayers({ reset: true });
    });
});

teamFilter.addEventListener("change", () => loadPlayers({ reset: true }));

searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadPlayers({ reset: true }), 250);
});

updateSortUi();
loadTeams();
loadPlayers({ reset: true });
