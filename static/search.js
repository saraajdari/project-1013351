// Find the search box and all shift rows
const search = document.querySelector("#search");
const rows = document.querySelectorAll(".shift-row");

// Run this every time the text in the box changes
search.addEventListener("input", function () {
    const text = search.value.toLowerCase();

    for (const row of rows) {
        // Hide the row if it doesn't contain the typed text
        row.hidden = !row.textContent.toLowerCase().includes(text);
    }
});