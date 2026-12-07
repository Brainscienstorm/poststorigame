const computerStep = document.getElementById("computer-step");
const selectedChoice = document.querySelector(".dialog .cpu-selected");

if (selectedChoice) {
    selectedChoice.scrollIntoView({ block: "nearest" });
}

window.setTimeout(() => computerStep.requestSubmit(), Number(computerStep.dataset.delay));
