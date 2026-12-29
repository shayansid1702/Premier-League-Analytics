/* ==========================================================================
   Fixtures (fixtures.html)
   Data: GET /api/fixtures (newest first), GET /api/teams
   Filters are mirrored in the URL (?team=...&status=...) so views can be shared.
   ========================================================================== */

const BATCH_SIZE = 40;

const listEl = document.getElementById("fixtures-list");
const countEl = document.getElementById("fixture-count");
const teamFilter = document.getElementById("teamFilter");
const statusButtons = document.querySelectorAll("#statusFilter button");
const showMoreButton = document.getElementById("show-more");

const params = new URLSearchParams(window.location.search);

let allFixtures = [];
let visibleMatches = [];
let rendered = 0;
let statusValue = ["upcoming", "final"].includes(params.get("status")) ? params.get("status") : "";

/* ---------- Status helpers ---------- */
const LIVE_STATUSES = ["live", "in_progress", "inplay", "in_play", "1h", "2h", "ht", "halftime"];

function matchState(match) {
    const status = String(match.status || "").toLowerCase();

    if (status === "final") return "final";
    if (LIVE_STATUSES.includes(status)) return "live";
    return "upcoming";
}

function formatDateHeading(isoDate) {
    if (!isoDate) return "Date to be confirmed";

    const date = new Date(`${isoDate}T00:00:00`);

    return date.toLocaleDateString("en-GB", {
        weekday: "long",
        day: "numeric",
        month: "long",
        year: "numeric"
    });
}

/* ---------- Rendering ---------- */
function teamSide(name, side, outcome) {
    const outcomeClass = outcome === "win" ? "is-winner" : outcome === "loss" ? "is-loser" : "";

    return `
        <div class="match-team ${side} ${outcomeClass}">
            ${PL.crest(name)}
            <span>${PL.esc(name || "TBC")}</span>
        </div>
    `;
}

function matchCard(match) {
    const state = matchState(match);
    const hasScore = match.home_score !== null && match.home_score !== undefined;
    let homeOutcome = "";
    let awayOutcome = "";

    if (state === "final" && hasScore) {
        if (match.home_score > match.away_score) {
            homeOutcome = "win";
            awayOutcome = "loss";
        } else if (match.home_score < match.away_score) {
            homeOutcome = "loss";
            awayOutcome = "win";
        }
    }

    const time = match.match_time ? match.match_time.slice(0, 5) : "TBC";

    const center = state === "upcoming"
        ? `<span class="kickoff">${PL.esc(time)}</span><span class="status-tag">Kick-off</span>`
        : `<span class="score" aria-label="${PL.fmt(match.home_score)} to ${PL.fmt(match.away_score)}">${PL.fmt(match.home_score)} &ndash; ${PL.fmt(match.away_score)}</span>
           <span class="status-tag ${state === "live" ? "is-live" : ""}">${state === "live" ? "Live" : "Full time"}</span>`;

    return `
        <li class="card-x match">
            ${teamSide(match.home_team, "home", homeOutcome)}
            <div class="match-center">${center}</div>
            ${teamSide(match.away_team, "away", awayOutcome)}
        </li>
    `;
}

function groupByDate(matches) {
    const groups = new Map();

    matches.forEach(match => {
        const key = match.match_date || "";
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(match);
    });

    return groups;
}

// Append the next batch of matches, merging into the last date group if needed.
function renderNextBatch() {
    const batch = visibleMatches.slice(rendered, rendered + BATCH_SIZE);
    const groups = groupByDate(batch);

    groups.forEach((matches, date) => {
        let list = listEl.querySelector(`[data-date="${CSS.escape(date)}"] .match-list`);

        if (!list) {
            listEl.insertAdjacentHTML("beforeend", `
                <section class="date-group" data-date="${PL.esc(date)}">
                    <h2 class="date-heading">${PL.esc(formatDateHeading(date))}</h2>
                    <ul class="match-list list-unstyled m-0"></ul>
                </section>
            `);
            list = listEl.lastElementChild.querySelector(".match-list");
        }

        const before = list.children.length;
        list.insertAdjacentHTML("beforeend", matches.map(matchCard).join(""));
        PL.reveal(Array.from(list.children).slice(before));
    });

    rendered += batch.length;

    const remaining = visibleMatches.length - rendered;
    showMoreButton.hidden = remaining <= 0;
    showMoreButton.textContent = `Show more matches (${remaining} left)`;
}

function applyFilters() {
    const teamId = teamFilter.value;

    visibleMatches = allFixtures.filter(match => {
        const matchesTeam = !teamId || match.home_team_id === teamId || match.away_team_id === teamId;
        const state = matchState(match);
        const matchesStatus =
            !statusValue ||
            (statusValue === "final" && state === "final") ||
            (statusValue === "upcoming" && state !== "final");

        return matchesTeam && matchesStatus;
    });

    // Upcoming reads soonest first; results read most recent first.
    // For "All", show live + upcoming first, then results.
    const byKickoff = (a, b) => String(a.kickoff_at).localeCompare(String(b.kickoff_at));
    const upcoming = visibleMatches.filter(m => matchState(m) !== "final").sort(byKickoff);
    const results = visibleMatches.filter(m => matchState(m) === "final").sort((a, b) => byKickoff(b, a));
    visibleMatches = [...upcoming, ...results];

    // Keep the URL shareable without adding history entries.
    const next = new URLSearchParams();
    if (teamId) next.set("team", teamId);
    if (statusValue) next.set("status", statusValue);
    history.replaceState(null, "", `${location.pathname}${next.toString() ? `?${next}` : ""}`);

    listEl.innerHTML = "";
    rendered = 0;

    const label = statusValue === "final" ? "results" : statusValue === "upcoming" ? "upcoming matches" : "matches";
    countEl.textContent = `${visibleMatches.length} ${label}`;

    if (!visibleMatches.length) {
        showMoreButton.hidden = true;
        PL.renderState(listEl, {
            kind: "empty",
            title: "No matches found",
            message: "Try another club or switch the filter to All."
        });
        return;
    }

    renderNextBatch();
}

function renderSkeleton() {
    const card = `
        <li class="card-x match" aria-hidden="true">
            <span class="skeleton skeleton-text"></span>
            <span class="skeleton skeleton-title" style="width: 4rem"></span>
            <span class="skeleton skeleton-text"></span>
        </li>`;

    listEl.innerHTML = `
        <section class="date-group">
            <span class="skeleton skeleton-text mb-3" style="width: 12rem"></span>
            <ul class="match-list list-unstyled m-0">${card.repeat(6)}</ul>
        </section>`;
}

/* ---------- Loaders ---------- */
async function loadTeams() {
    try {
        const data = await PL.api("/api/teams");
        const wanted = params.get("team");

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

async function loadFixtures() {
    renderSkeleton();
    countEl.textContent = "Loading fixtures\u2026";
    showMoreButton.hidden = true;

    try {
        const data = await PL.api("/api/fixtures");
        allFixtures = data.fixtures || [];
        applyFilters();
    } catch (error) {
        console.error("Fixtures Error:", error);
        countEl.textContent = "Unable to load fixtures";
        PL.renderState(listEl, {
            kind: "error",
            title: "Couldn't load fixtures",
            message: PL.errorMessage(error),
            onRetry: loadFixtures
        });
    }
}

/* ---------- Events ---------- */
function syncStatusButtons() {
    statusButtons.forEach(button => {
        button.setAttribute("aria-pressed", String(button.dataset.status === statusValue));
    });
}

statusButtons.forEach(button => {
    button.addEventListener("click", () => {
        statusValue = button.dataset.status;
        syncStatusButtons();
        if (allFixtures.length) applyFilters();
    });
});

teamFilter.addEventListener("change", () => {
    if (allFixtures.length) applyFilters();
});

showMoreButton.addEventListener("click", renderNextBatch);

syncStatusButtons();

// Teams first so a ?team= filter in the URL is applied on first render.
loadTeams().then(loadFixtures);
