/* ==========================================================================
   Dashboard (index.html)
   Data: GET /api/standings, GET /api/players?sort=-goals&limit=1,
         GET /api/fixtures (only for season label + fixture count)
   ========================================================================== */

let pointsChart = null;
let goalsChart = null;

const statusEl = document.getElementById("status");
const tableBody = document.getElementById("standings-body");

PL.linkRows(tableBody);

/* ---------- Table zones ---------- */
function zoneClass(position, totalTeams) {
    if (position <= 4) return "zone-ucl";
    if (position === 5) return "zone-uel";
    if (position > totalTeams - 3) return "zone-rel";
    return "";
}

/* ---------- KPI cards ---------- */
function renderKpis(teams) {
    const leader = teams[0];
    const second = teams[1];

    document.getElementById("kpi-leader").innerHTML = `
        ${PL.crest(leader.team_name, { size: "lg", shortName: leader.short_name, lazy: false })}
        <span class="truncate">${PL.esc(leader.team_name)}</span>
    `;

    const gap = second ? leader.points - second.points : null;
    document.getElementById("kpi-leader-sub").innerHTML =
        gap === null
            ? `${PL.fmt(leader.points)} points`
            : gap > 0
                ? `${PL.fmt(leader.points)} pts &middot; <strong>+${gap}</strong> clear of ${PL.esc(second.team_name)}`
                : `${PL.fmt(leader.points)} pts &middot; level with ${PL.esc(second.team_name)}`;

    const totalGoals = teams.reduce((sum, team) => sum + (team.goals_for || 0), 0);
    const totalPlayed = teams.reduce((sum, team) => sum + (team.played || 0), 0);
    const matchesPlayed = Math.round(totalPlayed / 2);

    PL.countUp(document.getElementById("kpi-goals"), totalGoals);
    document.getElementById("kpi-goals-sub").innerHTML = matchesPlayed
        ? `<strong>${PL.fmt(totalGoals / matchesPlayed, 2)}</strong> goals per match`
        : "No matches played yet";

    PL.countUp(document.getElementById("kpi-matches"), matchesPlayed);
    document.getElementById("kpi-matches-sub").textContent = `Across ${teams.length} clubs`;

    return { matchesPlayed };
}

/* ---------- Charts ---------- */
function renderCharts(teams) {
    const topFive = teams.slice(0, 5);
    const pointsCanvas = document.getElementById("pointsChart");

    if (pointsChart) pointsChart.destroy();

    pointsChart = new Chart(pointsCanvas, {
        type: "bar",
        data: {
            labels: topFive.map(team => team.short_name || team.team_name),
            datasets: [{
                label: "Points",
                data: topFive.map(team => team.points),
                // Leader is highlighted with the accent, the rest stay purple.
                backgroundColor: topFive.map((_, i) => (i === 0 ? PL.COLORS.accent : PL.COLORS.brand)),
                borderRadius: 8,
                maxBarThickness: 56
            }]
        },
        options: {
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        title: items => topFive[items[0].dataIndex].team_name
                    }
                }
            },
            scales: {
                x: { grid: { display: false } },
                y: { beginAtZero: true, ticks: { precision: 0 } }
            }
        }
    });

    PL.describeChart(
        pointsCanvas,
        `Points comparison: ${topFive.map(t => `${t.team_name} ${t.points}`).join(", ")}.`
    );

    const goalsCanvas = document.getElementById("goalsChart");

    if (goalsChart) goalsChart.destroy();

    goalsChart = new Chart(goalsCanvas, {
        type: "bar",
        data: {
            labels: teams.map(team => team.short_name || team.team_name),
            datasets: [
                {
                    label: "Scored",
                    data: teams.map(team => team.goals_for),
                    backgroundColor: PL.COLORS.brand,
                    borderRadius: 4,
                    maxBarThickness: 14
                },
                {
                    label: "Conceded",
                    data: teams.map(team => team.goals_against),
                    backgroundColor: PL.COLORS.loss,
                    borderRadius: 4,
                    maxBarThickness: 14
                }
            ]
        },
        options: {
            interaction: { mode: "index", intersect: false },
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        title: items => teams[items[0].dataIndex].team_name
                    }
                }
            },
            scales: {
                x: { grid: { display: false }, ticks: { autoSkip: false, maxRotation: 90, minRotation: 0, font: { size: 10 } } },
                y: { beginAtZero: true, ticks: { precision: 0 } }
            }
        }
    });

    const best = [...teams].sort((a, b) => b.goals_for - a.goals_for)[0];
    const meanest = [...teams].sort((a, b) => a.goals_against - b.goals_against)[0];

    PL.describeChart(
        goalsCanvas,
        `Goals scored and conceded for all ${teams.length} clubs. Most scored: ${best.team_name} with ${best.goals_for}. Fewest conceded: ${meanest.team_name} with ${meanest.goals_against}.`
    );
}

/* ---------- League table ---------- */
function renderTable(teams) {
    tableBody.innerHTML = teams.map(team => {
        const href = `team.html?id=${encodeURIComponent(team.team_id)}`;
        const gd = Number(team.goal_difference) || 0;
        const gdClass = gd > 0 ? "gd-pos" : gd < 0 ? "gd-neg" : "dim";

        return `
            <tr class="is-link ${zoneClass(team.position, teams.length)}" data-href="${href}">
                <td class="text-start pos-cell">${PL.fmt(team.position)}</td>
                <td class="text-start">
                    <a class="team-cell" href="${href}">
                        ${PL.crest(team.team_name, { shortName: team.short_name })}
                        <span>${PL.esc(team.team_name)}</span>
                    </a>
                </td>
                <td>${PL.fmt(team.played)}</td>
                <td>${PL.fmt(team.won)}</td>
                <td>${PL.fmt(team.drawn)}</td>
                <td>${PL.fmt(team.lost)}</td>
                <td class="col-optional dim">${PL.fmt(team.goals_for)}</td>
                <td class="col-optional dim">${PL.fmt(team.goals_against)}</td>
                <td class="${gdClass}">${gd > 0 ? "+" : ""}${PL.fmt(team.goal_difference)}</td>
                <td class="col-strong">${PL.fmt(team.points)}</td>
                <td class="text-start col-optional">${PL.formPills(team.form)}</td>
            </tr>
        `;
    }).join("");

    PL.reveal(tableBody.querySelectorAll("tr"));
}

/* ---------- Loaders ---------- */
async function loadStandings() {
    statusEl.textContent = "Loading standings\u2026";
    tableBody.innerHTML = PL.skeletonRows(11, 10);

    try {
        const result = await PL.api("/api/standings");
        const teams = [...(result.standings || [])].sort((a, b) => a.position - b.position);

        if (!teams.length) {
            statusEl.textContent = "No standings yet";
            PL.renderState(tableBody, {
                kind: "empty",
                title: "No standings yet",
                message: "Run the Airflow pipeline to load the latest table.",
                colspan: 11
            });
            return;
        }

        renderKpis(teams);
        renderCharts(teams);
        renderTable(teams);
        PL.reveal(document.querySelectorAll("#kpi-grid > *"));

        statusEl.textContent = `${result.count} clubs \u00b7 sorted by position`;

    } catch (error) {
        console.error("Dashboard Error:", error);
        statusEl.textContent = "Unable to load standings";

        ["kpi-leader", "kpi-goals", "kpi-matches"].forEach(id => {
            document.getElementById(id).textContent = "\u2013";
        });

        PL.renderState(tableBody, {
            kind: "error",
            title: "Couldn't load the league table",
            message: PL.errorMessage(error),
            onRetry: loadStandings,
            colspan: 11
        });
    }
}

async function loadTopScorer() {
    const valueEl = document.getElementById("kpi-scorer");
    const subEl = document.getElementById("kpi-scorer-sub");

    try {
        const data = await PL.api("/api/players?sort=-goals&limit=1&offset=0");
        const player = data.players && data.players[0];

        if (!player) {
            valueEl.textContent = "\u2013";
            subEl.textContent = "No player stats yet";
            return;
        }

        valueEl.innerHTML = `
            <a class="truncate link-inherit" href="player.html?id=${encodeURIComponent(player.player_id)}">${PL.esc(PL.playerName(player))}</a>
        `;
        subEl.innerHTML = `<strong>${PL.fmt(player.goals)}</strong> goals &middot; ${PL.esc(player.team_name || "")}`;

    } catch (error) {
        console.error("Top scorer Error:", error);
        valueEl.textContent = "\u2013";
        subEl.textContent = "Player data unavailable";
    }
}

// Optional context: season label and total fixtures. Fails silently.
async function loadSeasonInfo() {
    try {
        const data = await PL.api("/api/fixtures");
        const fixtures = data.fixtures || [];
        const season = fixtures.find(match => match.season)?.season;

        if (season) {
            document.getElementById("season-pills").insertAdjacentHTML(
                "afterbegin",
                `<span class="pill pill-outline">Season ${PL.esc(season)}</span>`
            );
        }

        if (fixtures.length) {
            const finished = fixtures.filter(match => match.status === "final").length;
            document.getElementById("kpi-matches-sub").textContent =
                `${fixtures.length - finished} of ${fixtures.length} fixtures still to play`;
        }
    } catch (error) {
        console.warn("Season info unavailable:", error);
    }
}

loadStandings().then(loadSeasonInfo);
loadTopScorer();
