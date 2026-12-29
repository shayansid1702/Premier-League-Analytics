/* ==========================================================================
   Player detail (player.html?id=<player_id>)
   Data: GET /api/players/{id}
         GET /api/players?sort=-<field>&limit=1 for league-best comparison
         bars (loaded after the profile, never blocks it).
   ========================================================================== */

const playerId = new URLSearchParams(window.location.search).get("id");
const contentEl = document.getElementById("player-content");

/* Stat groups. `sort` marks fields the API can rank, so a
   "vs league best" bar can be drawn for them. */
const GROUPS = [
    {
        title: "Attacking",
        stats: [
            { key: "goals", label: "Goals", sort: true },
            { key: "xg", label: "Expected goals (xG)", decimals: 2, sort: true },
            { key: "goal_contributions", label: "Goals + assists", sort: true },
            { key: "penalties_missed", label: "Penalties missed" }
        ]
    },
    {
        title: "Creativity",
        stats: [
            { key: "assists", label: "Assists", sort: true },
            { key: "xa", label: "Expected assists (xA)", decimals: 2, sort: true }
        ]
    },
    {
        title: "Defending",
        stats: [
            { key: "tackles", label: "Tackles", sort: true },
            { key: "recoveries", label: "Recoveries", sort: true },
            { key: "clearances_blocks_interceptions", label: "Clearances, blocks & interceptions", sort: true },
            { key: "goals_conceded_on_pitch", label: "Goals conceded on pitch" },
            { key: "own_goals", label: "Own goals" }
        ]
    },
    {
        title: "Goalkeeping",
        stats: [
            { key: "saves", label: "Saves", sort: true },
            { key: "penalties_saved", label: "Penalties saved" },
            { key: "xgc", label: "Expected goals conceded (xGC)", decimals: 2 }
        ]
    },
    {
        title: "Per 90 minutes",
        stats: [
            { key: "goals_per_90", label: "Goals", decimals: 2, sort: true },
            { key: "assists_per_90", label: "Assists", decimals: 2, sort: true },
            { key: "xg_per_90", label: "xG", decimals: 2 },
            { key: "xa_per_90", label: "xA", decimals: 2 },
            { key: "tackles_per_90", label: "Tackles", decimals: 2 },
            { key: "saves_per_90", label: "Saves", decimals: 2 }
        ]
    },
    {
        title: "Discipline",
        stats: [
            { key: "yellow_cards", label: "Yellow cards", sort: true },
            { key: "red_cards", label: "Red cards", sort: true }
        ]
    }
];

function statRow(stat, player) {
    return `
        <div class="stat-row" data-stat="${stat.key}">
            <span>${PL.esc(stat.label)}</span>
            <span class="value">${PL.fmt(player[stat.key], stat.decimals || 0)}</span>
            ${stat.sort ? '<div class="stat-bar" aria-hidden="true"><span></span></div>' : ""}
        </div>
    `;
}

function isGoalkeeper(player) {
    return (player.saves || 0) > 0 || (player.penalties_saved || 0) > 0;
}

function render(player) {
    const name = PL.playerName(player);
    const fullName = [player.first_name, player.last_name].filter(Boolean).join(" ");
    const teamHref = `team.html?id=${encodeURIComponent(player.team_id)}`;

    document.title = `${name} | Premier League Analytics`;

    document.getElementById("player-crest").innerHTML =
        PL.crest(player.team_name, { size: "xl", label: `${player.team_name} crest`, shortName: player.team_short_name, lazy: false });

    document.getElementById("player-name").textContent = name;

    document.getElementById("player-meta").innerHTML = `
        <a href="${teamHref}">${PL.esc(player.team_name || "Unknown club")}</a>
        ${fullName && fullName !== name ? `<span>${PL.esc(fullName)}</span>` : ""}
        ${player.season ? `<span class="pill">Season ${PL.esc(player.season)}</span>` : ""}
    `;

    document.getElementById("hero-stats").hidden = false;
    PL.countUp(document.getElementById("hero-goals"), player.goals);
    PL.countUp(document.getElementById("hero-assists"), player.assists);
    PL.countUp(document.getElementById("hero-xg"), player.xg, 2);

    const minutesPerGoal = player.goals ? Math.round(player.minutes / player.goals) : null;

    // Outfield players don't need an empty goalkeeping block.
    const groups = GROUPS.filter(group => group.title !== "Goalkeeping" || isGoalkeeper(player));

    contentEl.innerHTML = `
        <div class="grid grid-kpi" id="kpi-grid">
            <article class="card-x kpi">
                <span class="kpi-label">${PL.icon("calendar")} Appearances</span>
                <span class="kpi-value">${PL.fmt(player.appearances)}</span>
                <span class="kpi-sub">${PL.fmt(player.starts)} starts</span>
            </article>
            <article class="card-x kpi">
                <span class="kpi-label">${PL.icon("clock")} Minutes</span>
                <span class="kpi-value">${PL.fmt(player.minutes)}</span>
                <span class="kpi-sub">${player.appearances ? `${PL.fmt(player.minutes / player.appearances)} per appearance` : "&nbsp;"}</span>
            </article>
            <article class="card-x kpi">
                <span class="kpi-label">${PL.icon("goal")} Minutes per goal</span>
                <span class="kpi-value">${minutesPerGoal ? PL.fmt(minutesPerGoal) : "\u2013"}</span>
                <span class="kpi-sub">${PL.fmt(player.goals_per_90, 2)} goals per 90</span>
            </article>
            <article class="card-x kpi">
                <span class="kpi-label">${PL.icon("shield")} Discipline</span>
                <span class="kpi-value">${PL.fmt(player.yellow_cards)}<span class="muted" style="font-size: var(--fs-md)">YC</span> ${PL.fmt(player.red_cards)}<span class="muted" style="font-size: var(--fs-md)">RC</span></span>
                <span class="kpi-sub">Yellow and red cards</span>
            </article>
        </div>

        <div class="section-head mt-5">
            <h2>Season breakdown</h2>
            <span class="muted small">Bars compare against the league best for each stat</span>
        </div>

        <div class="grid grid-2" id="stat-groups">
            ${groups.map(group => `
                <section class="card-x card-pad stat-group" aria-label="${PL.esc(group.title)}">
                    <h3>${PL.esc(group.title)}</h3>
                    ${group.stats.map(stat => statRow(stat, player)).join("")}
                </section>
            `).join("")}
        </div>
    `;

    PL.reveal(contentEl.querySelectorAll("#kpi-grid > *, #stat-groups > *"));
    loadLeagueBest(player, groups);
}

// Fill comparison bars using the top player for each rankable stat.
async function loadLeagueBest(player, groups) {
    const keys = groups.flatMap(group => group.stats.filter(stat => stat.sort).map(stat => stat.key));

    const results = await Promise.allSettled(
        keys.map(key => PL.api(`/api/players?sort=-${key}&limit=1&offset=0`))
    );

    results.forEach((result, index) => {
        const key = keys[index];
        const row = contentEl.querySelector(`[data-stat="${key}"]`);
        const bar = row && row.querySelector(".stat-bar");

        if (!bar) return;

        if (result.status !== "fulfilled" || !result.value.players[0]) {
            bar.remove();
            return;
        }

        const best = Number(result.value.players[0][key]) || 0;
        const value = Number(player[key]) || 0;
        const percent = best > 0 ? Math.min(100, (value / best) * 100) : 0;

        bar.classList.toggle("is-top", best > 0 && value >= best);
        bar.setAttribute("title", `League best: ${PL.fmt(best, key.includes("per_90") || key.startsWith("x") ? 2 : 0)}`);
        requestAnimationFrame(() => {
            bar.firstElementChild.style.width = `${percent}%`;
        });
    });
}

function renderError(error) {
    document.getElementById("player-crest").innerHTML = PL.crest("", { size: "xl" });
    document.getElementById("player-name").textContent = "Player unavailable";
    document.getElementById("player-meta").textContent = "";

    PL.renderState(contentEl, {
        kind: "error",
        title: error && error.status === 404 ? "Player not found" : "Couldn't load this player",
        message: PL.errorMessage(error),
        onRetry: error && error.status === 404 ? null : loadPlayer
    });
    contentEl.firstElementChild.classList.add("card-x");
}

async function loadPlayer() {
    if (!playerId) {
        renderError({ status: 404 });
        return;
    }

    try {
        render(await PL.api(`/api/players/${encodeURIComponent(playerId)}`));
    } catch (error) {
        console.error("Player Error:", error);
        renderError(error);
    }
}

loadPlayer();
