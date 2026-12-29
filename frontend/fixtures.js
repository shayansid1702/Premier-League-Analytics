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
        .sort((a, b) => kickoffTime(b.kickoff_at) - kickoffTime(a.kickoff_at));

    displayFixtures(fixtures);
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

    fixturesGrid.innerHTML = fixtures.map(match => matchCardHtml(match)).join("");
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
