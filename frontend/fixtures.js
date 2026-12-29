const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const { escapeHtml, fixtureRowHtml, skeletonRows, errorRow } = window.PL;

const fixturesBody = document.getElementById("fixtures-body");
const statusFilter = document.getElementById("statusFilter");
const teamFilter = document.getElementById("teamFilter");
const fixturesStatus = document.getElementById("fixtures-status");

const COLUMN_COUNT = 5;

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

function applyFilters() {
    const selectedStatus = statusFilter.value;
    const selectedTeam = teamFilter.value;

    let fixtures = allFixtures;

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
        fixturesBody.innerHTML = `
            <tr>
                <td colspan="${COLUMN_COUNT}" class="empty-cell">
                    <p class="empty-title">No fixtures match the selected filters.</p>
                    <p class="empty-text">Try choosing a different team or match status.</p>
                </td>
            </tr>
        `;
        return;
    }

    fixturesBody.innerHTML = fixtures.map(match => fixtureRowHtml(match)).join("");
}

async function loadFixtures() {
    fixturesBody.innerHTML = skeletonRows(10, COLUMN_COUNT);
    fixturesStatus.textContent = "Loading…";

    try {
        const response = await fetch(`${API_BASE}/api/fixtures`);

        if (!response.ok) {
            throw new Error(`Failed to fetch fixtures (${response.status})`);
        }

        const data = await response.json();

        allFixtures = data.fixtures || [];

        applyFilters();
    } catch (error) {
        console.error("Fixtures Error:", error);
        fixturesStatus.textContent = "Unable to load fixtures";
        fixturesBody.innerHTML = errorRow(COLUMN_COUNT, "Unable to load fixtures.");
        fixturesBody.querySelector(".btn-retry")?.addEventListener("click", loadFixtures);
    }
}

statusFilter.addEventListener("change", applyFilters);
teamFilter.addEventListener("change", applyFilters);

loadTeams();
loadFixtures();
