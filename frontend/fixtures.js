const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const fixturesContainer = document.getElementById("fixturesContainer");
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

        const options = data.teams
            .map(team => `
                <option value="${team.team_id}">
                    ${team.team_name}
                </option>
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

    fixturesStatus.textContent = `${fixtures.length} matches`;

    if (fixtures.length === 0) {
        fixturesContainer.innerHTML = `
            <div class="col-12">
                <div class="alert alert-info">
                    No fixtures match the selected filters.
                </div>
            </div>
        `;
        return;
    }

    fixturesContainer.innerHTML = fixtures.map(match => {

        const homeLogo = teamLogos[match.home_team] || "";
        const awayLogo = teamLogos[match.away_team] || "";

        const matchDate = new Date(match.kickoff_at);

        const formattedDate = matchDate.toLocaleDateString("en-IN", {
            day: "numeric",
            month: "short",
            year: "numeric"
        });

        const formattedTime = matchDate.toLocaleTimeString("en-IN", {
            hour: "2-digit",
            minute: "2-digit"
        });

        const isFinished = match.status === "final";

        return `
            <div class="col-md-6 col-lg-4">
                <div class="card shadow-sm h-100">
                    <div class="card-body">

                        <div class="text-muted small mb-3">
                            ${formattedDate} | ${formattedTime}
                        </div>

                        <div class="d-flex justify-content-between align-items-center">

                            <div class="text-center flex-fill">
                                ${homeLogo ? `<img src="${homeLogo}" width="45" height="45" class="mb-2" alt="">` : ""}
                                <div class="fw-bold">${match.home_team}</div>
                            </div>

                            <div class="text-center px-3">
                                <h4 class="fw-bold">
                                    ${isFinished
                                        ? `${match.home_score} - ${match.away_score}`
                                        : "VS"}
                                </h4>
                            </div>

                            <div class="text-center flex-fill">
                                ${awayLogo ? `<img src="${awayLogo}" width="45" height="45" class="mb-2" alt="">` : ""}
                                <div class="fw-bold">${match.away_team}</div>
                            </div>

                        </div>

                        <div class="text-center mt-3">
                            <span class="badge ${isFinished ? "bg-success" : "bg-primary"}">
                                ${match.status}
                            </span>

                            ${isFinished && match.match_result
                                ? `<span class="badge bg-light text-dark border ms-1">
                                       ${match.match_result}
                                   </span>`
                                : ""}
                        </div>

                    </div>
                </div>
            </div>
        `;
    }).join("");
}

async function loadFixtures() {
    try {
        const response = await fetch(`${API_BASE}/api/fixtures`);

        if (!response.ok) {
            throw new Error("Failed to fetch fixtures");
        }

        const data = await response.json();

        allFixtures = data.fixtures;

        applyFilters();

    } catch (error) {
        console.error("Error:", error);

        fixturesStatus.textContent = "Unable to load fixtures";

        fixturesContainer.innerHTML = `
            <div class="col-12">
                <div class="alert alert-danger">
                    Unable to load fixtures. Please check the API server.
                </div>
            </div>
        `;
    }
}

statusFilter.addEventListener("change", applyFilters);
teamFilter.addEventListener("change", applyFilters);

loadTeams();
loadFixtures();
