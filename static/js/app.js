document.addEventListener("DOMContentLoaded", function () {
    // Auto-dismiss flash messages
    document.querySelectorAll(".flash").forEach(function (el) {
        setTimeout(function () {
            el.style.transition = "opacity 0.3s, transform 0.3s";
            el.style.opacity = "0";
            el.style.transform = "translateY(-8px)";
            setTimeout(function () { el.remove(); }, 300);
        }, 4000);
    });

    // Color picker preview
    var colorInput = document.getElementById("color");
    var colorPreview = document.getElementById("color-preview");
    if (colorInput && colorPreview) {
        colorInput.addEventListener("input", function () {
            colorPreview.style.background = colorInput.value;
        });
    }

    // Kanban drag and drop
    initBoard();
});

function initBoard() {
    var cards = document.querySelectorAll(".board-card[draggable]");
    var columns = document.querySelectorAll(".board-cards");

    if (cards.length === 0) return;

    cards.forEach(function (card) {
        card.addEventListener("dragstart", function (e) {
            card.classList.add("dragging");
            e.dataTransfer.setData("text/plain", card.dataset.taskId);
            e.dataTransfer.effectAllowed = "move";
        });

        card.addEventListener("dragend", function () {
            card.classList.remove("dragging");
            columns.forEach(function (col) { col.classList.remove("drag-over"); });
        });
    });

    columns.forEach(function (column) {
        column.addEventListener("dragover", function (e) {
            e.preventDefault();
            e.dataTransfer.dropEffect = "move";
            column.classList.add("drag-over");
        });

        column.addEventListener("dragleave", function (e) {
            if (!column.contains(e.relatedTarget)) {
                column.classList.remove("drag-over");
            }
        });

        column.addEventListener("drop", function (e) {
            e.preventDefault();
            column.classList.remove("drag-over");

            var taskId = e.dataTransfer.getData("text/plain");
            var newStatus = column.dataset.status;
            var card = document.querySelector('.board-card[data-task-id="' + taskId + '"]');

            if (!card) return;

            var currentColumn = card.parentElement;
            if (currentColumn.dataset.status === newStatus) return;

            column.appendChild(card);
            updateColumnCounts();

            var formData = new FormData();
            formData.append("status", newStatus);

            fetch("/tasks/" + taskId + "/status", {
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" },
                body: formData
            }).then(function (response) {
                if (!response.ok) {
                    currentColumn.appendChild(card);
                    updateColumnCounts();
                }
            }).catch(function () {
                currentColumn.appendChild(card);
                updateColumnCounts();
            });
        });
    });
}

function updateColumnCounts() {
    document.querySelectorAll(".board-column").forEach(function (col) {
        var count = col.querySelectorAll(".board-card").length;
        var badge = col.querySelector(".board-count");
        if (badge) badge.textContent = count;
    });
}
