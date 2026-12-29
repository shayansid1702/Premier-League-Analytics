const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const { escapeHtml, matchCardHtml, skeletonCardHtml } = window.PL;

const fixturesGrid = document.getElementById("fixtures-grid");
const gwFilter = document.getElementById("gwFilter");
const statusFilter = document.getElementById("statusFilter");
const teamFilter = document.getElementById("teamFilter");
const fixturesStatus = document.getElementById("fixtures-status");

let allFixtures = [];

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

function buildMatchweekOptions(fixtures) {
    const weeks = [...new Set(
        fixtures
            .map(match => match.matchweek)
            .filter(week => week !== null && week !== undefined && week !== "")
    )].sort((a, b) => Number(a) - Number(b));

    const options = weeks
        .map(week => `<option value="${escapeHtml(week)}">Matchweek ${escapeHtml(week)}</option>`)
        .join("");

    gwFilter.insertAdjacentHTML("beforeend", options);
}

function applyFilters() {
    const selectedGw = gwFilter.value;
    const selectedStatus = statusFilter.value;
    const selectedTeam = teamFilter.value;

    let fixtures = allFixtures;

    if (selectedGw !== "all") {
        fixtures = fixtures.filter(match => String(match.matchweek) === selectedGw);
    }

    if (selectedStatus === "upcoming") {
        fixtures = fixtures.filter(match => match.status !== "final");
    } else if (selectedStatus !== "all") {
        fixtures = fixtures.filter(match => match.status === selectedStatus);
    }

    if (selectedTeam !== "all") {
        fixtures = fixtures.filter(
            match =>
                match.home_team_id === selectedTeam ||
                match.away_team_id === selectedTeam
        );
    }

    displayFixtures(fixtures);
}

function displayFixtures(fixtures) {
    fixturesStatus.textContent = `${fixtures.length} ${fixtures.length === 1 ? "match" : "matches"}`;

    if (!fixtures.length) {
        fixturesGrid.innerHTML = `
            <div class="empty-cell" style="grid-column: 1 / -1;">
                <p class="empty-title">No fixtures match the selected filters.</p>
                <p class="empty-text">Try a different matchweek, team or match status.</p>
            </div>
        `;
        return;
    }

    fixturesGrid.innerHTML = fixtures.map(match => matchCardHtml(match)).join("");
}

async function loadFixtures() {
    fixturesGrid.innerHTML = Array.from({ length: 8 }, () => skeletonCardHtml()).join("");
    fixturesStatus.textContent = "Loading…";

    try {
        const response = await fetch(`${API_BASE}/api/fixtures`);

        if (!response.ok) {
            throw new Error(`Failed to fetch fixtures (${response.status})`);
        }

        const data = await response.json();

        allFixtures = data.fixtures || [];

        buildMatchweekOptions(allFixtures);
        applyFilters();
    } catch (error) {
        console.error("Fixtures Error:", error);
        fixturesStatus.textContent = "Unable to load fixtures";
        fixturesGrid.innerHTML = `
            <div class="empty-cell" style="grid-column: 1 / -1;">
                <p class="empty-title">Unable to load fixtures.</p>
                <p class="empty-text">Please check that the API is running and try again.</p>
                <button class="btn-retry" type="button">Try again</button>
            </div>
        `;
        fixturesGrid.querySelector(".btn-retry")?.addEventListener("click", loadFixtures);
    }
}

gwFilter.addEventListener("change", applyFilters);
statusFilter.addEventListener("change", applyFilters);
teamFilter.addEventListener("change", applyFilters);

loadTeams();
loadFixtures();
