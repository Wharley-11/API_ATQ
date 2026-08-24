// text-morph.js
// Vanilla port of the TextMorph effect (SVG threshold filter + CSS
// keyframes morphing between words). No dependencies.
//
// Usage:
//   import { initTextMorph } from "./text-morph.js";
//   initTextMorph(document.getElementById("hero-title"), {
//     words: "ATQ\nAPI",
//     color: "#f4f4f5",
//     duration: 0.9,
//     delay: 1.4,
//     ease: "cubic-bezier(0.785,0.135,0.15,0.86)", // circInOut equivalent
//     font: { fontFamily: "Inter", fontWeight: 900, fontSize: "clamp(3.5rem,13vw,10rem)" },
//   });

export function initTextMorph(el, options = {}) {
    const {
        words = "TEXT\nMORPH",
        color = "#FFFFFF",
        font = {},
        duration = 1,
        delay = 1,
        ease = "ease-in-out",
    } = options;

    const wordList = String(words)
        .split(/\r?\n|,/)
        .map((w) => w.trim())
        .filter(Boolean);

    const id = "tm-" + Math.random().toString(36).slice(2, 9);
    const filterId = `${id}-thr`;
    const animName = `${id}-rot`;

    const morph = Math.max(0.1, duration);
    const hold = Math.max(0, delay);
    const slot = morph + hold;
    const count = Math.max(1, wordList.length);
    const cycle = slot * count;
    const pct = (s) => Math.min(100, (s / cycle) * 100).toFixed(4);
    const mIn = pct(morph);
    const mHold = pct(morph + hold);
    const mOut = pct(2 * morph + hold);

    el.innerHTML = "";
    el.style.position = "relative";
    el.style.width = "100%";
    el.style.height = "100%";
    el.style.display = "flex";
    el.style.justifyContent = "center";
    el.style.alignItems = "center";
    el.style.overflow = "hidden";
    el.style.userSelect = "none";

    const styleTag = document.createElement("style");
    styleTag.textContent = `
@keyframes ${animName} {
  0% { opacity: 0; filter: blur(20px); transform: translate(-50%, -50%) scale(0.8); }
  ${mIn}% { opacity: 1; filter: blur(0px); transform: translate(-50%, -50%) scale(1); }
  ${mHold}% { opacity: 1; filter: blur(0px); transform: translate(-50%, -50%) scale(1); }
  ${mOut}%, 100% { opacity: 0; filter: blur(20px); transform: translate(-50%, -50%) scale(1.2); }
}`;
    el.appendChild(styleTag);

    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("aria-hidden", "true");
    svg.style.position = "absolute";
    svg.style.width = "0";
    svg.style.height = "0";
    svg.style.pointerEvents = "none";
    svg.innerHTML = `
      <defs>
        <filter id="${filterId}">
          <feColorMatrix in="SourceGraphic" type="matrix" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 25 -9" result="goo"/>
          <feComposite in="SourceGraphic" in2="goo" operator="atop"/>
        </filter>
      </defs>`;
    el.appendChild(svg);

    const wrap = document.createElement("div");
    wrap.style.position = "relative";
    wrap.style.filter = `url(#${filterId})`;
    wrap.style.width = "100%";
    wrap.style.height = "100%";
    wrap.style.display = "flex";
    wrap.style.justifyContent = "center";
    wrap.style.alignItems = "center";
    wrap.style.textAlign = font.textAlign || "center";
    Object.entries(font).forEach(([k, v]) => {
        if (k === "textAlign") return;
        wrap.style[k] = v;
    });
    el.appendChild(wrap);

    const inner = document.createElement("div");
    inner.style.position = "relative";
    inner.style.display = "inline-flex";
    inner.style.justifyContent = "center";
    inner.style.alignItems = "center";
    inner.style.lineHeight = "1.2";
    inner.style.minHeight = "1.2em";
    wrap.appendChild(inner);

    const longest = wordList.reduce(
        (acc, w) => (w.length > acc.length ? w : acc),
        ""
    );
    const anchor = document.createElement("span");
    anchor.style.visibility = "hidden";
    anchor.style.whiteSpace = "nowrap";
    anchor.style.display = "inline-block";
    anchor.textContent = longest || " ";
    inner.appendChild(anchor);

    wordList.forEach((word, i) => {
        const span = document.createElement("span");
        span.textContent = word;
        span.style.position = "absolute";
        span.style.top = "50%";
        span.style.left = "50%";
        span.style.transform = "translate(-50%, -50%)";
        span.style.opacity = "0";
        span.style.color = color;
        span.style.whiteSpace = "nowrap";
        span.style.animation = `${animName} ${cycle}s ${(slot * i).toFixed(3)}s infinite ${ease}`;
        span.style.willChange = "opacity, filter, transform";
        inner.appendChild(span);
    });
}
