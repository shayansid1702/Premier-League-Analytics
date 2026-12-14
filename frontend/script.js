
const API_BASE = window.API_BASE_URL ?? "http://127.0.0.1:8000";
const API_URL = `${API_BASE}/api/standings`;

let pointsChart = null;
let goalsChart = null;

async function loadDashboard() {

    const status = document.getElementById("status");
    const tableBody = document.getElementById("standings-body");

    try {

        // Fetch data from FastAPI
        const response = await fetch(API_URL);

        if (!response.ok) {
            throw new Error("Unable to retrieve standings");
        }

        const result = await response.json();
        const teams = result.standings;

        if (!teams.length) {
            throw new Error("No standings data available");
        }

        // -------------------------
        // 1. KPI CARDS
        // -------------------------

        const leader = [...teams].sort(
            (a, b) => b.points - a.points
        )[0];

        const highestGoals = [...teams].sort(
            (a, b) => b.goals_for - a.goals_for
        )[0];

        document.getElementById("total-teams").textContent =
            teams.length;

        document.getElementById("league-leader").textContent =
            leader.team_name;

        document.getElementById("highest-points").textContent =
            leader.points;

        document.getElementById("most-goals").textContent =
            `${highestGoals.team_name} (${highestGoals.goals_for})`;


        // -------------------------
        // 2. POINTS CHART
        // -------------------------

        const topPoints = [...teams]
            .sort((a, b) => b.points - a.points)
            .slice(0, 5);

        if (pointsChart) {
            pointsChart.destroy();
        }

        pointsChart = new Chart(
            document.getElementById("pointsChart"),
            {
                type: "bar",

                data: {
                    labels: topPoints.map(team => team.team_name),

                    datasets: [{
                        label: "Points",
                        data: topPoints.map(team => team.points),
                        backgroundColor: "#37003c",
                        borderRadius: 6
                    }]
                },

                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            display: false
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true
                        }
                    }
                }
            }
        );


        // -------------------------
        // 3. GOALS CHART
        // -------------------------

        const topGoals = [...teams]
            .sort((a, b) => b.goals_for - a.goals_for)
            .slice(0, 5);

        if (goalsChart) {
            goalsChart.destroy();
        }

        goalsChart = new Chart(
            document.getElementById("goalsChart"),
            {
                type: "bar",

                data: {
                    labels: topGoals.map(team => team.team_name),

                    datasets: [{
                        label: "Goals Scored",
                        data: topGoals.map(team => team.goals_for),
                        backgroundColor: "#00ff87",
                        borderRadius: 6
                    }]
                },

                options: {
                    indexAxis: "y",
                    responsive: true,
                    plugins: {
                        legend: {
                            display: false
                        }
                    },
                    scales: {
                        x: {
                            beginAtZero: true
                        }
                    }
                }
            }
        );


        // -------------------------
        // 4. STANDINGS TABLE
        // -------------------------

// -------------------------
// 4. STANDINGS TABLE
// -------------------------

tableBody.innerHTML = teams.map(team => {

    // Safely get the team logo
    const logoUrl =
        typeof teamLogos !== "undefined"
            ? teamLogos[team.team_name]
            : "";

    // Safely generate form badges
    const formHTML = (team.form || "")
        .split("-")
        .filter(result => result)
        .map(result => `
            <span class="form-badge form-${result}">
                ${result}
            </span>
        `)
        .join("");

    return `
        <tr>
            <td>${team.position}</td>

            <td>
                <a href="team.html?id=${encodeURIComponent(team.team_id)}"
                   class="team-link">

                    ${logoUrl ? `
                        <img
                            src="${logoUrl}"
                            alt="${team.team_name}"
                            class="team-logo"
                        >
                    ` : ""}

                    ${team.team_name}
                </a>
            </td>

            <td>${team.played}</td>
            <td>${team.won}</td>
            <td>${team.drawn}</td>
            <td>${team.lost}</td>
            <td>${team.goals_for}</td>
            <td>${team.goals_against}</td>
            <td>${team.goal_difference}</td>
            <td><strong>${team.points}</strong></td>
            <td>${formHTML}</td>
        </tr>
    `;
}).join("");

        status.textContent = `${result.count} teams loaded`;

    } catch (error) {

        console.error("Dashboard Error:", error);

        status.textContent = "Unable to load dashboard";

    }
}

// Load dashboard
loadDashboard();
