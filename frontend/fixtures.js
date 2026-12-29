const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const {
    escapeHtml,
    kickoffTime,
    matchCardHtml,
    assignMatchweeks,
    skeletonCards,
    emptyStateHtml,
    errorStateHtml
} = window.PL;

const fixturesGrid = document.getElementById("fixtures-grid");
const fixturesStatus = document.getElementById("fixtures-status");
const matchweekFilter = document.getElementById("matchweekFilter");
const teamFilter = document.getElementById("teamFilter");
const statusFilter = document.getElementById("statusFilter");

let allFixtures = [];
let requestSeq = 0;
let hasAnchoredToUpcoming = false;

async function fetchJson(url) {
    const response = await fetch(url);
    if (!response.ok) {
        throw new Error(`Request failed (${response.status})`);
    }
    return response.json();
}

function populateSelect(select, optionsHtml) {
    select.querySelectorAll("option:not(:first-child)").forEach(option => option.remove());
    if (optionsHtml) {
        select.insertAdjacentHTML("beforeend", optionsHtml);
    }
}

function buildTeamOptions(teams, fixtures) {
    if (teams.length) {
        return teams
            .map(team => `<option value="${escapeHtml(team.team_id)}">${escapeHtml(team.team_name)}</option>`)
            .join("");
    }

    const fallback = new Map();
    fixtures.forEach(match => {
        if (match.home_team_id && match.home_team) {
            fallback.set(match.home_team_id, match.home_team);
        }
        if (match.away_team_id && match.away_team) {
            fallback.set(match.away_team_id, match.away_team);
        }
    });

    return [...fallback.entries()]
        .sort((a, b) => a[1].localeCompare(b[1]))
        .map(([id, name]) => `<option value="${escapeHtml(id)}">${escapeHtml(name)}</option>`)
        .join("");
}

function populateMatchweekOptions(fixtures) {
    const matchweeks = [...new Set(fixtures.map(match => match.matchweek).filter(Boolean))]
        .sort((a, b) => a - b);

    populateSelect(
        matchweekFilter,
        matchweeks.map(week => `<option value="${week}">Matchweek ${week}</option>`).join("")
    );
}

function clearFilters() {
    matchweekFilter.value = "all";
    teamFilter.value = "all";
    statusFilter.value = "all";
    applyFilters();
}

function applyFilters() {
    const selectedMatchweek = matchweekFilter.value;
    const selectedTeam = teamFilter.value;
    const selectedStatus = statusFilter.value;

    const fixtures = allFixtures
        .filter(match => {
            if (selectedMatchweek !== "all" && String(match.matchweek) !== selectedMatchweek) {
                return false;
            }
            if (selectedTeam !== "all" && match.home_team_id !== selectedTeam && match.away_team_id !== selectedTeam) {
                return false;
            }

            const status = String(match.status || "").toLowerCase();
            if (selectedStatus === "upcoming" && status === "final") {
                return false;
            }
            if (selectedStatus !== "all" && selectedStatus !== "upcoming" && status !== selectedStatus) {
                return false;
            }
            return true;
        })
        .sort((a, b) => {
            const diff = kickoffTime(a.kickoff_at) - kickoffTime(b.kickoff_at);
            return diff || String(a.fixture_id || "").localeCompare(String(b.fixture_id || ""));
        });

    displayFixtures(fixtures);
}

function isFinal(match) {
    return String(match.status || "").toLowerCase() === "final";
}

function sectionHeaderHtml(title, subtitle, count, tone, id = "") {
    const idAttr = id ? ` id="${escapeHtml(id)}"` : "";
    return `
        <div class="fixture-section-head is-${escapeHtml(tone)}"${idAttr}>
            <div class="fixture-section-main">
                <h2 class="fixture-section-title">${escapeHtml(title)}</h2>
                <span class="fixture-section-count">${count} ${count === 1 ? "match" : "matches"}</span>
            </div>
            <p class="fixture-section-sub">${escapeHtml(subtitle)}</p>
        </div>
    `;
}

function anchorToUpcoming() {
    if (hasAnchoredToUpcoming) {
        return;
    }

    const anchor = document.getElementById("upcoming-fixtures");
    if (!anchor) {
        // No scheduled fixtures in view; keep the normal top-of-page position.
        return;
    }

    hasAnchoredToUpcoming = true;

    const topbar = document.querySelector(".topbar");
    const offset = (topbar?.getBoundingClientRect().height || 0) + 16;
    const targetTop = Math.max(0, anchor.getBoundingClientRect().top + window.scrollY - offset);

    // Instantly anchor the viewport on the current/upcoming section without
    // fighting the page's smooth-scroll preference.
    const root = document.documentElement;
    const previousBehavior = root.style.scrollBehavior;
    root.style.scrollBehavior = "auto";
    window.scrollTo(0, targetTop);
    root.style.scrollBehavior = previousBehavior;
}

function displayFixtures(fixtures) {
    fixturesStatus.textContent = `${fixtures.length} ${fixtures.length === 1 ? "match" : "matches"}`;

    if (!fixtures.length) {
        fixturesGrid.innerHTML = emptyStateHtml(
            "No fixtures match the selected filters.",
            "Try a different matchweek, team or match status.",
            '<button class="btn-secondary" type="button" data-action="clear-filters">Clear filters</button>'
        );
        fixturesGrid.querySelector('[data-action="clear-filters"]')?.addEventListener("click", clearFilters);
        return;
    }

    const previousResults = fixtures.filter(isFinal);
    const upcomingFixtures = fixtures.filter(match => !isFinal(match));

    let html = "";

    if (previousResults.length) {
        html += sectionHeaderHtml(
            "Previous results",
            "Scroll up for earlier results; the latest results sit just above the current fixtures.",
            previousResults.length,
            "previous"
        );
        html += previousResults.map(match => matchCardHtml(match)).join("");
    }

    if (upcomingFixtures.length) {
        html += sectionHeaderHtml(
            "Current & upcoming fixtures",
            "Scroll down for the next fixtures in the schedule.",
            upcomingFixtures.length,
            "upcoming",
            "upcoming-fixtures"
        );
        html += upcomingFixtures.map(match => matchCardHtml(match)).join("");
    }

    fixturesGrid.innerHTML = html;

    if (!hasAnchoredToUpcoming) {
        requestAnimationFrame(anchorToUpcoming);
    }
}

async function loadFixtures() {
    const seq = ++requestSeq;
    fixturesGrid.innerHTML = skeletonCards(6);
    fixturesStatus.textContent = "Loading fixtures…";

    try {
        const fixturePromise = fetchJson(`${API_BASE}/api/fixtures`);
        const teamPromise = fetchJson(`${API_BASE}/api/teams`).catch(error => {
            console.error("Teams Filter Error:", error);
            return { teams: [] };
        });

        const [fixtureData, teamData] = await Promise.all([fixturePromise, teamPromise]);

        if (seq !== requestSeq) {
            return;
        }

        const fixtures = fixtureData.fixtures || [];
        const teams = teamData.teams || [];

        populateSelect(teamFilter, buildTeamOptions(teams, fixtures));

        const matchweeks = assignMatchweeks(fixtures, teams.length);
        allFixtures = fixtures.map(match => ({
            ...match,
            matchweek: matchweeks.get(match.fixture_id)
        }));

        populateMatchweekOptions(allFixtures);
        applyFilters();
    } catch (error) {
        if (seq !== requestSeq) {
            return;
        }
        console.error("Fixtures Error:", error);
        fixturesStatus.textContent = "Unable to load fixtures";
        fixturesGrid.innerHTML = errorStateHtml(
            "Unable to load fixtures.",
            "Please check that the API is running and try again."
        );
        fixturesGrid.querySelector(".btn-retry")?.addEventListener("click", loadFixtures);
    }
}

matchweekFilter.addEventListener("change", applyFilters);
teamFilter.addEventListener("change", applyFilters);
statusFilter.addEventListener("change", applyFilters);

loadFixtures();
