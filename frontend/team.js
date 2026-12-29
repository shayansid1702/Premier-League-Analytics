/* ==========================================================================
   Team detail (team.html?id=<team_id>)
   Data: GET /api/teams/{id}, GET /api/teams/{id}/players
   The squad table sorts client-side (the whole squad is already loaded).
   ========================================================================== */

const teamId = new URLSearchParams(window.location.search).get("id");

const contentEl = document.getElementById("team-content");
const squadHead = document.getElementById("squad-head");
const squadBody = document.getElementById("squad-body");
const squadStatus = document.getElementById("squad-status");

const SQUAD_COLUMNS = [
    { key: "name", label: "Player", align: "start" },
    { key: "appearances", label: "Apps", title: "Appearances" },
    { key: "minutes", label: "Mins", title: "Minutes", optional: true },
    { key: "goals", label: "G", title: "Goals" },
    { key: "assists", label: "A", title: "Assists" },
    { key: "xg", label: "xG", title: "Expected goals", decimals: 2 },
    { key: "xa", label: "xA", title: "Expected assists", decimals: 2, optional: true },
    { key: "yellow_cards", label: "YC", title: "Yellow cards", optional: true },
    { key: "red_cards", label: "RC", title: "Red cards", optional: true }
];

let squad = [];
let sortKey = "goals";
let sortDir = -1;

PL.linkRows(squadBody);

/* ---------- Club summary ---------- */
function renderTeam(team) {
    document.title = `${team.team_name} | Premier League Analytics`;

    document.getElementById("team-crest").innerHTML =
        PL.crest(team.team_name, { size: "xl", label: `${team.team_name} crest`, shortName: team.short_name, lazy: false });
    document.getElementById("team-name").textContent = team.team_name;
    document.getElementById("team-meta").innerHTML = `
        ${team.short_name ? `<span class="pill">${PL.esc(team.short_name)}</span>` : ""}
        <span>Form ${PL.formPills(team.form, 6)}</span>
    `;

    document.getElementById("hero-stats").hidden = false;
    document.getElementById("team-position").textContent = team.position ? `${team.position}` : "\u2013";
    PL.countUp(document.getElementById("team-points"), team.points);

    const played = Number(team.played) || 0;
    const gd = Number(team.goal_difference) || 0;
    const concededPerMatch = played ? team.goals_against / played : null;

    contentEl.innerHTML = `
        <div class="grid grid-kpi" id="kpi-grid">
            <article class="card-x kpi">
                <span class="kpi-label">${PL.icon("trophy")} Win rate</span>
                <span class="kpi-value" id="kpi-win">0%</span>
                <span class="kpi-sub">${PL.fmt(team.won)} wins from ${PL.fmt(played)}</span>
            </article>
            <article class="card-x kpi">
                <span class="kpi-label">${PL.icon("goal")} Goals per match</span>
                <span class="kpi-value" id="kpi-gpm">0</span>
                <span class="kpi-sub">${PL.fmt(team.goals_for)} scored in total</span>
            </article>
            <article class="card-x kpi">
                <span class="kpi-label">${PL.icon("shield")} Conceded per match</span>
                <span class="kpi-value">${concededPerMatch === null ? "\u2013" : PL.fmt(concededPerMatch, 2)}</span>
                <span class="kpi-sub">${PL.fmt(team.goals_against)} conceded in total</span>
            </article>
            <article class="card-x kpi">
                <span class="kpi-label">${PL.icon("activity")} Goal difference</span>
                <span class="kpi-value ${gd > 0 ? "gd-pos" : gd < 0 ? "gd-neg" : ""}">${gd > 0 ? "+" : ""}${PL.fmt(gd)}</span>
                <span class="kpi-sub">${PL.fmt(team.goals_for)} for &middot; ${PL.fmt(team.goals_against)} against</span>
            </article>
        </div>

        <div class="card-x record-strip mt-4" aria-label="Season record">
            <div><span class="eyebrow">Played</span><span class="kpi-value">${PL.fmt(played)}</span></div>
            <div><span class="eyebrow">Won</span><span class="kpi-value gd-pos">${PL.fmt(team.won)}</span></div>
            <div><span class="eyebrow">Drawn</span><span class="kpi-value">${PL.fmt(team.drawn)}</span></div>
            <div><span class="eyebrow">Lost</span><span class="kpi-value gd-neg">${PL.fmt(team.lost)}</span></div>
        </div>
    `;

    PL.countUp(document.getElementById("kpi-win"), team.win_percentage ?? 0, 1, "%");
    PL.countUp(document.getElementById("kpi-gpm"), team.goals_per_match ?? 0, 2);
    PL.reveal(contentEl.querySelectorAll("#kpi-grid > *"));
}

function renderTeamError(error) {
    document.getElementById("team-crest").innerHTML = PL.crest("", { size: "xl" });
    document.getElementById("team-name").textContent = "Club unavailable";
    document.getElementById("team-meta").textContent = "";

    PL.renderState(contentEl, {
        kind: "error",
        title: error && error.status === 404 ? "Club not found" : "Couldn't load this club",
        message: PL.errorMessage(error),
        onRetry: error && error.status === 404 ? null : loadTeam
    });
    contentEl.firstElementChild.classList.add("card-x");
}

/* ---------- Squad table ---------- */
function renderSquadHead() {
    squadHead.innerHTML = `<tr>${SQUAD_COLUMNS.map(col => {
        const active = col.key === sortKey;
        const ariaSort = active ? (sortDir === 1 ? "ascending" : "descending") : "none";
        const label = col.title ? `<abbr title="${col.title}">${col.label}</abbr>` : col.label;

        return `
            <th scope="col" class="${col.align === "start" ? "text-start" : ""} ${col.optional ? "col-optional" : ""}" aria-sort="${ariaSort}">
                <button type="button" class="sort-btn" data-key="${col.key}" data-active="${active}">
                    ${label}${active ? (sortDir === 1 ? " \u2191" : " \u2193") : ""}
                </button>
            </th>`;
    }).join("")}</tr>`;
}

function sortValue(player, key) {
    return key === "name" ? PL.playerName(player).toLowerCase() : Number(player[key]) || 0;
}

function renderSquad() {
    renderSquadHead();

    const sorted = [...squad].sort((a, b) => {
        const av = sortValue(a, sortKey);
        const bv = sortValue(b, sortKey);
        if (av < bv) return -1 * sortDir;
        if (av > bv) return 1 * sortDir;
        return 0;
    });

    squadBody.innerHTML = sorted.map(player => {
        const href = `player.html?id=${encodeURIComponent(player.player_id)}`;

        return `
            <tr class="is-link" data-href="${href}">
                ${SQUAD_COLUMNS.map(col => {
                    if (col.key === "name") {
                        return `<td class="text-start"><a class="team-cell" href="${href}">${PL.esc(PL.playerName(player))}</a></td>`;
                    }
                    const strong = col.key === sortKey ? "col-strong" : "";
                    return `<td class="${strong} ${col.optional ? "col-optional" : ""}">${PL.fmt(player[col.key], col.decimals || 0)}</td>`;
                }).join("")}
            </tr>`;
    }).join("");
}

squadHead.addEventListener("click", event => {
    const button = event.target.closest(".sort-btn");
    if (!button) return;

    const key = button.dataset.key;

    if (key === sortKey) {
        sortDir *= -1;
    } else {
        sortKey = key;
        sortDir = key === "name" ? 1 : -1;
    }

    renderSquad();
    squadHead.querySelector(`[data-key="${key}"]`).focus();
});

/* ---------- Loaders ---------- */
async function loadTeam() {
    try {
        renderTeam(await PL.api(`/api/teams/${encodeURIComponent(teamId)}`));
    } catch (error) {
        console.error("Team Error:", error);
        renderTeamError(error);
    }
}

async function loadSquad() {
    renderSquadHead();
    squadBody.innerHTML = PL.skeletonRows(SQUAD_COLUMNS.length, 8);
    squadStatus.textContent = "Loading squad\u2026";

    try {
        const data = await PL.api(`/api/teams/${encodeURIComponent(teamId)}/players`);
        squad = data.players || [];

        if (!squad.length) {
            squadStatus.textContent = "No players yet";
            PL.renderState(squadBody, {
                kind: "empty",
                title: "No squad data",
                message: "Player stats appear once the pipeline has loaded them.",
                colspan: SQUAD_COLUMNS.length
            });
            return;
        }

        squadStatus.textContent = `${squad.length} players \u00b7 select a column to sort`;
        renderSquad();
        PL.reveal(squadBody.querySelectorAll("tr"));
    } catch (error) {
        console.error("Squad Error:", error);
        squadStatus.textContent = "Unable to load squad";
        PL.renderState(squadBody, {
            kind: "error",
            title: "Couldn't load the squad",
            message: PL.errorMessage(error),
            onRetry: loadSquad,
            colspan: SQUAD_COLUMNS.length
        });
    }
}

if (teamId) {
    loadTeam();
    loadSquad();
} else {
    renderTeamError({ status: 404 });
    squadStatus.textContent = "";
}
