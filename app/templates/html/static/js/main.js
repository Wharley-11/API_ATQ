// main.js
import { initTextMorph } from "./text-morph.js";
import { initTypewriter } from "./typewriter.js";
import { initMeshText } from "./mesh-text.js";

const theme = {
    ink: "#f4f4f5",
    muted: "#8b8b93",
    accent: "#6d5efc",
    accent2: "#f2b545",
};

const FEATURE_WORDS = ["Automação", "Comunicação", "Novidades", "Produtos"];

document.addEventListener("DOMContentLoaded", () => {
    // ── Hero title: "ATQ" ↔ "API" ──────────────────────────────────────
    initTextMorph(document.getElementById("hero-title"), {
        words: "ATQ\nAPI",
        color: theme.ink,
        duration: 0.9,
        delay: 1.4,
        ease: "cubic-bezier(0.785, 0.135, 0.15, 0.86)", // circInOut
        font: {
            fontFamily: "Inter",
            fontWeight: "900",
            fontSize: "clamp(3.5rem, 13vw, 10rem)",
            lineHeight: "1em",
            letterSpacing: "-0.03em",
            textAlign: "center",
        },
    });

    // ── Feature typewriter ──────────────────────────────────────────────
    initTypewriter(document.getElementById("feature-typer"), {
        prefix: "Focado em: ",
        texts: FEATURE_WORDS,
        color: theme.muted,
        typedColor: theme.accent,
        cursorColor: theme.accent,
        typeDelayMs: 70,
        holdMs: 1500,
        deleteDelayMs: 100,
        font: {
            fontFamily: "Inter",
            fontWeight: "600",
            fontSize: "clamp(1.05rem, 2.4vw, 1.4rem)",
            lineHeight: "1.4em",
            letterSpacing: "-0.01em",
        },
    });

    // ── Footer signature: MeshText applied only to "Alcateia." ─────────
    // The canvas draws a single line with no word-wrap, so the effect is
    // reserved for the product name; the lead-in sentence stays static
    // text (see index.html). Font size is picked per breakpoint so the
    // one word stays comfortably sized at every viewport width.
    const signatureEl = document.getElementById("alcateia-signature");
    const BREAKPOINTS = [
        ["(min-width: 1024px)", 128],
        ["(min-width: 640px)", 92],
    ];
    const FALLBACK_SIZE = 60;

    function resolveSize() {
        for (const [query, size] of BREAKPOINTS) {
            if (window.matchMedia(query).matches) return size;
        }
        return FALLBACK_SIZE;
    }

    let meshHandle = initMeshText(signatureEl, {
        text: "Alcateia.",
        color: theme.ink,
        colorSplit: true,
        customColors: [theme.accent, theme.accent2],
        force: 16,
        font: {
            fontFamily: "Inter",
            variant: "Black",
            fontWeight: 900,
            fontSize: resolveSize(),
            lineHeight: "1em",
        },
    });

    // Rebuild (cheap: one WebGL init) only when crossing a breakpoint,
    // not on every resize pixel.
    let lastSize = resolveSize();
    const mqls = BREAKPOINTS.map(([q]) => window.matchMedia(q));
    const onBreakpointChange = () => {
        const size = resolveSize();
        if (size === lastSize) return;
        lastSize = size;
        meshHandle.destroy();
        meshHandle = initMeshText(signatureEl, {
            text: "Alcateia.",
            color: theme.ink,
            colorSplit: true,
            customColors: [theme.accent, theme.accent2],
            force: 16,
            font: {
                fontFamily: "Inter",
                variant: "Black",
                fontWeight: 900,
                fontSize: size,
                lineHeight: "1em",
            },
        });
    };
    mqls.forEach((mql) => mql.addEventListener("change", onBreakpointChange));
});
