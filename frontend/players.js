const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const PAGE_SIZE = 25;
const COLUMN_COUNT = 4;

const STAT_LABELS = {
    goals: "Goals",
    assists: "Assists",
    yellow_cards: "Yellow cards",
    red_cards: "Red cards"
};

const { escapeHtml, teamLogoHtml, skeletonRows, errorRow } = window.PL;

const playersBody = document.getElementById("players-body");
const playersStatus = document.getElementById("players-status");
const loadMoreButton = document.getElementById("load-more");

const searchInput = document.getElementById("playerSearch");
const teamFilter = document.getElementById("teamFilter");
const statTabs = [...document.querySelectorAll(".stat-tab")];
const statHeader = document.getElementById("stat-header");
const sortDirButton = document.getElementById("sortDir");
const sortDirLabel = document.getElementById("sortDirLabel");
const sortArrow = sortDirButton.querySelector(".sort-arrow");

let activeStat = "goals";
let offset = 0;
let total = 0;
let loadingMore = false;
let requestSeq = 0;
let searchTimer = null;
let sortDescending = true;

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

function buildQuery(requestOffset) {
    const params = new URLSearchParams();

    params.set("sort", `${sortDescending ? "-" : ""}${activeStat}`);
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

function displayName(player) {
    return (
        player.known_as ||
        [player.first_name, player.last_name].filter(Boolean).join(" ") ||
        "Unknown player"
    );
}

function updateSortDirectionUi() {
    sortArrow.textContent = sortDescending ? "↓" : "↑";
    sortDirLabel.textContent = sortDescending ? "High to low" : "Low to high";
    sortDirButton.setAttribute(
        "aria-label",
        `Sort direction: ${sortDescending ? "high to low" : "low to high"}. Click to change.`
    );
}

function renderStatCell(player) {
    const value = player[activeStat] ?? 0;

    if (activeStat === "yellow_cards" || activeStat === "red_cards") {
        const count = Number(value);
        const activeClass = activeStat === "yellow_cards" ? "card-pill-yellow" : "card-pill-red";

        return `<span class="card-pill ${count > 0 ? activeClass : "card-pill-zero"}">${escapeHtml(count)}</span>`;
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

    return `
        <tr>
            <td class="col-rank">${rank}</td>
            <td class="col-player">
                <a class="team-link" href="player.html?id=${encodeURIComponent(player.player_id)}">${escapeHtml(name)}</a>
            </td>
            <td class="col-team">${teamCell}</td>
            <td class="col-num col-strong">${renderStatCell(player)}</td>
        </tr>
    `;
}

async function loadPlayers({ reset = false } = {}) {
    // "Load more" cannot run twice at once, but filter changes always win.
    if (!reset && (loadingMore || offset >= total)) {
        return;
    }

    const seq = ++requestSeq;
    const requestOffset = reset ? 0 : offset;

    if (reset) {
        offset = 0;
        loadingMore = false;
        playersBody.innerHTML = skeletonRows(8, COLUMN_COUNT);
    }

    loadingMore = true;
    playersStatus.textContent = reset ? "Loading players…" : "Loading more players…";
    loadMoreButton.disabled = true;
    loadMoreButton.textContent = "Loading…";

    try {
        const response = await fetch(
            `${API_BASE}/api/players?${buildQuery(requestOffset)}`
        );

        if (!response.ok) {
            throw new Error(`Unable to retrieve players (${response.status})`);
        }

        const data = await response.json();

        // A newer filter/search change superseded this request.
        if (seq !== requestSeq) {
            return;
        }

        total = Number(data.total) || 0;
        const players = data.players || [];
        const rowsHtml = players
            .map((player, index) => renderPlayerRow(player, requestOffset + index + 1))
            .join("");

        if (reset) {
            playersBody.innerHTML = rowsHtml || `
                <tr>
                    <td colspan="${COLUMN_COUNT}" class="empty-cell">
                        <p class="empty-title">No players found.</p>
                        <p class="empty-text">Try a different search or team filter.</p>
                    </td>
                </tr>
            `;
        } else if (rowsHtml) {
            playersBody.insertAdjacentHTML("beforeend", rowsHtml);
        }

        offset = requestOffset + players.length;

        const atEnd = offset >= total;

        playersStatus.textContent = total === 0
            ? "0 players"
            : `Showing ${offset} of ${total} players`;

        loadMoreButton.hidden = total === 0;
        loadMoreButton.disabled = atEnd;
        loadMoreButton.textContent = atEnd ? "All players loaded" : "Load more players";
    } catch (error) {
        if (seq !== requestSeq) {
            return;
        }

        console.error("Players Error:", error);

        if (reset) {
            playersBody.innerHTML = errorRow(COLUMN_COUNT, "Unable to load players.");
            playersBody.querySelector(".btn-retry")?.addEventListener("click", () => {
                loadPlayers({ reset: true });
            });
            playersStatus.textContent = "Error";
            loadMoreButton.disabled = true;
        } else {
            playersStatus.textContent = "Unable to load more players. Please try again.";
            loadMoreButton.disabled = false;
            loadMoreButton.textContent = "Load more players";
        }
    } finally {
        if (seq === requestSeq) {
            loadingMore = false;
        }
    }
}

loadMoreButton.addEventListener("click", () => loadPlayers());

statTabs.forEach(tab => {
    tab.addEventListener("click", () => {
        const nextStat = tab.dataset.stat;

        if (!nextStat || nextStat === activeStat) {
            return;
        }

        activeStat = nextStat;

        statTabs.forEach(item => {
            const isActive = item === tab;
            item.classList.toggle("is-active", isActive);
            item.setAttribute("aria-pressed", String(isActive));
        });

        statHeader.textContent = STAT_LABELS[activeStat] || activeStat;
        loadPlayers({ reset: true });
    });
});

teamFilter.addEventListener("change", () => loadPlayers({ reset: true }));

sortDirButton.addEventListener("click", () => {
    sortDescending = !sortDescending;
    updateSortDirectionUi();
    loadPlayers({ reset: true });
});

searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadPlayers({ reset: true }), 250);
});

updateSortDirectionUi();
loadTeams();
loadPlayers({ reset: true });
