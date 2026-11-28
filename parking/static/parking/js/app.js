/* Minimal JavaScript helpers for Smart Parking Manager */

document.addEventListener("DOMContentLoaded", function () {
    // 1. "Use Current Time" button on the Vehicle Exit form (formatted in Asia/Kolkata IST)
    const currentTimeBtn = document.getElementById("set-current-time-btn");
    const exitTimeInput = document.getElementById("id_exit_time");

    if (currentTimeBtn && exitTimeInput) {
        currentTimeBtn.addEventListener("click", function () {
            const now = new Date();
            const parts = new Intl.DateTimeFormat("en-GB", {
                timeZone: "Asia/Kolkata",
                year: "numeric",
                month: "2-digit",
                day: "2-digit",
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
                hourCycle: "h23",
            }).formatToParts(now);

            const values = {};
            parts.forEach(function (part) {
                values[part.type] = part.value;
            });

            exitTimeInput.value =
                values.year +
                "-" +
                values.month +
                "-" +
                values.day +
                "T" +
                values.hour +
                ":" +
                values.minute +
                ":" +
                values.second;
        });
    }

    // 2. Client-side filter buttons for the All Parking Slots table
    const filterButtons = document.querySelectorAll(".filter-btn[data-filter]");
    const slotRows = document.querySelectorAll("#slots-table tbody tr[data-status]");

    if (filterButtons.length && slotRows.length) {
        filterButtons.forEach(function (button) {
            button.addEventListener("click", function () {
                const targetFilter = button.getAttribute("data-filter");

                filterButtons.forEach(function (btn) {
                    btn.classList.remove("active");
                });
                button.classList.add("active");

                slotRows.forEach(function (row) {
                    const rowStatus = row.getAttribute("data-status");
                    if (targetFilter === "all" || rowStatus === targetFilter) {
                        row.style.display = "";
                    } else {
                        row.style.display = "none";
                    }
                });
            });
        });
    }
});
