const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";

const { escapeHtml, teamLogoHtml } = window.PL;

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

function formatKickoff(value) {
    const date = new Date(String(value || "").replace(" ", "T"));

    if (Number.isNaN(date.getTime())) {
        return { date: String(value || "Date TBC"), time: "" };
    }

    return {
        date: date.toLocaleDateString("en-GB", {
            day: "numeric",
            month: "short",
            year: "numeric"
        }),
        time: date.toLocaleTimeString("en-GB", {
            hour: "2-digit",
            minute: "2-digit"
        })
    };
}

function renderTeam(teamName, teamId) {
    const logo = teamLogoHtml(teamName, "team-logo team-logo-md", true);
    const name = teamId
        ? `<a class="match-team-name" href="team.html?id=${encodeURIComponent(teamId)}">${escapeHtml(teamName)}</a>`
        : `<span class="match-team-name">${escapeHtml(teamName)}</span>`;

    return `
        <div class="match-team">
            ${logo}
            ${name}
        </div>
    `;
}

function renderMatchCard(match) {
    const isFinished = match.status === "final";
    const { date, time } = formatKickoff(match.kickoff_at);
    const statusLabel = isFinished
        ? "FT"
        : String(match.status || "Upcoming").replace(/^\w/, letter => letter.toUpperCase());

    const score = isFinished
        ? `
            <span>${escapeHtml(match.home_score ?? 0)}</span>
            <span class="sep" aria-hidden="true">–</span>
            <span>${escapeHtml(match.away_score ?? 0)}</span>
        `
        : '<span class="vs">vs</span>';

    const resultText = isFinished && match.match_result
        ? (match.match_result === "Draw" ? "Draw" : `${match.match_result} win`)
        : "";

    return `
        <article class="match-card">
            <div class="match-card-top">
                <span class="match-date">${escapeHtml(date)}${time ? ` · ${escapeHtml(time)}` : ""}</span>
                <span class="match-status ${isFinished ? "" : "is-upcoming"}">${escapeHtml(statusLabel)}</span>
            </div>

            <div class="match-card-body">
                ${renderTeam(match.home_team, match.home_team_id)}
                <div class="match-score" aria-label="${isFinished ? `Final score ${escapeHtml(match.home_score ?? 0)} to ${escapeHtml(match.away_score ?? 0)}` : "Kickoff"}">
                    ${score}
                </div>
                ${renderTeam(match.away_team, match.away_team_id)}
            </div>

            ${resultText ? `<p class="match-card-foot">${escapeHtml(resultText)}</p>` : ""}
        </article>
    `;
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
        fixturesContainer.innerHTML = `
            <div class="grid-message">
                <p class="empty-title">No fixtures match the selected filters.</p>
                <p class="empty-text">Try choosing a different team or match status.</p>
            </div>
        `;
        return;
    }

    fixturesContainer.innerHTML = fixtures.map(renderMatchCard).join("");
}

async function loadFixtures() {
    fixturesContainer.innerHTML = `
        <div class="grid-message">
            <p class="loading-text">Loading fixtures…</p>
        </div>
    `;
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
        fixturesContainer.innerHTML = `
            <div class="grid-message">
                <p class="empty-title">Unable to load fixtures.</p>
                <p class="empty-text">Please check that the API is running and try again.</p>
                <button class="btn-retry" type="button" id="fixtures-retry">Try again</button>
            </div>
        `;
        document.getElementById("fixtures-retry")?.addEventListener("click", loadFixtures);
    }
}

statusFilter.addEventListener("change", applyFilters);
teamFilter.addEventListener("change", applyFilters);

loadTeams();
loadFixtures();
