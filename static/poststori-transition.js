const transition = document.querySelector("[data-poststori-transition]");
const languagePicker = document.querySelector("[data-poststori-language]");
const activityKey = "poststori:last-active";
const now = Date.now();
const stage = transition?.dataset.poststoriTransition;
const url = new URL(window.location.href);
const justChoseLanguage = url.searchParams.get("welcome") === "1";
let welcomeDue = true;

try {
    const lastActive = Number(window.sessionStorage.getItem(activityKey));
    welcomeDue = !lastActive || now - lastActive > 10 * 60 * 1000;
} catch {
    // The welcome still works when the browser blocks session storage.
}

const askForLanguage = languagePicker && !justChoseLanguage
    && (welcomeDue || languagePicker.dataset.languageSaved === "no");
if (!askForLanguage) {
    try {
        window.sessionStorage.setItem(activityKey, String(now));
    } catch {
        // The welcome still works when the browser blocks session storage.
    }
}
if (justChoseLanguage) {
    url.searchParams.delete("welcome");
    window.history.replaceState(window.history.state, "", url);
}

if (askForLanguage && typeof languagePicker.showModal === "function") {
    languagePicker.addEventListener("cancel", (event) => event.preventDefault());
    languagePicker.showModal();
} else if (transition && typeof transition.showModal === "function"
    && (stage === "results" || justChoseLanguage)) {
    const bar = transition.querySelector(".poststori-progress span");
    const duration = [4000, 4500, 5000][Math.floor(Math.random() * 3)];
    const bursts = 3 + Math.floor(Math.random() * 3);
    const available = [1, 2, 3, 4, 5, 6, 7, 8, 9];
    const steps = Array.from({ length: bursts }, () =>
        available.splice(Math.floor(Math.random() * available.length), 1)[0]);
    const times = Array.from({ length: bursts }, () => 180 + Math.random() * (duration - 520));
    times.sort((a, b) => a - b);
    steps.sort((a, b) => a - b).forEach((step, index) => {
        window.setTimeout(() => { bar.style.width = `${step * 10}%`; }, times[index]);
    });

    transition.addEventListener("cancel", (event) => event.preventDefault());
    transition.showModal();
    window.setTimeout(() => { bar.style.width = "100%"; }, duration - 140);
    window.setTimeout(() => {
        transition.close();
        const heading = transition.dataset.poststoriTransition === "results" ? ".results h1" : ".setup h1";
        document.querySelector(heading)?.focus();
    }, duration);
}
