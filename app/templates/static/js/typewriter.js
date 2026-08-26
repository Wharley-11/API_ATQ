// typewriter.js
// Vanilla port of the Typewriter effect (types/deletes through a list of
// words, looping). Cursor blink is a CSS animation (see style.css:
// @keyframes atq-cursor-blink) instead of framer-motion.
//
// Usage:
//   import { initTypewriter } from "./typewriter.js";
//   initTypewriter(document.getElementById("feature-typer"), {
//     prefix: "Focado em: ",
//     texts: ["Automação", "Comunicação", "Novidades", "Produtos"],
//     typedColor: "#6d5efc",
//   });

export function initTypewriter(el, options = {}) {
    const {
        texts = [],
        prefix = "",
        typeDelayMs = 70,
        holdMs = 1500,
        deleteDelayMs = 100,
        showCursor = true,
        cursorChar = "_",
        color = "#FFFFFF",
        typedColor = "#FFFFFF",
        cursorColor = "",
        font = {},
    } = options;

    const list = (texts || []).filter((t) => typeof t === "string" && t.length);

    el.innerHTML = "";
    el.style.width = "100%";
    el.style.height = "100%";
    el.style.display = "flex";
    el.style.alignItems = "center";

    const line = document.createElement("div");
    line.style.display = "inline";
    line.style.whiteSpace = "pre-wrap";
    line.style.letterSpacing = font.letterSpacing || "-0.025em";
    line.style.color = color;
    Object.entries(font).forEach(([k, v]) => {
        line.style[k] = v;
    });
    el.appendChild(line);

    if (prefix) {
        const prefixSpan = document.createElement("span");
        prefixSpan.textContent = prefix;
        line.appendChild(prefixSpan);
    }

    const typed = document.createElement("span");
    typed.style.color = typedColor;
    line.appendChild(typed);

    if (showCursor) {
        const cursor = document.createElement("span");
        cursor.textContent = cursorChar;
        cursor.style.color = cursorColor || typedColor;
        cursor.style.marginLeft = "0.25rem";
        cursor.style.animation = "atq-cursor-blink 0.9s steps(1, end) infinite";
        line.appendChild(cursor);
    }

    if (!list.length) return { destroy() {} };

    let textIndex = 0;
    let charIndex = 0;
    let deleting = false;
    let timeoutId = null;
    let stopped = false;

    function tick() {
        if (stopped) return;
        const current = list[textIndex];

        if (!deleting) {
            if (charIndex < current.length) {
                typed.textContent += current[charIndex];
                charIndex += 1;
                timeoutId = setTimeout(tick, typeDelayMs);
            } else if (list.length > 1) {
                timeoutId = setTimeout(() => {
                    deleting = true;
                    tick();
                }, holdMs);
            }
            // Single word, fully typed → stay put (matches source behavior).
        } else {
            if (typed.textContent.length > 0) {
                typed.textContent = typed.textContent.slice(0, -1);
                timeoutId = setTimeout(tick, deleteDelayMs);
            } else {
                deleting = false;
                textIndex = (textIndex + 1) % list.length;
                charIndex = 0;
                timeoutId = setTimeout(tick, holdMs);
            }
        }
    }

    tick();

    return {
        destroy() {
            stopped = true;
            if (timeoutId) clearTimeout(timeoutId);
        },
    };
}
