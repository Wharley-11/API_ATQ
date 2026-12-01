import SlidingPillMenu from "@/components/SlidingPillMenu"
import { TOP_MENU } from "@/features/news/api/navigation"
import CalendarTab from "@/features/news/components/CalendarTab"
import InformativosTab from "@/features/news/components/InformativosTab"
import NewsFeed from "@/features/news/components/NewsFeed"
import useHomeNavigation from "@/features/news/hooks/useHomeNavigation"
import { BG, GLOW, SAFE_T } from "@/lib/theme"
import appLogo from "@/logo_branco.png"

/* ─── HOME ──────────────────────────────────────────────── */
export default function HomeScreen() {
  const { topMenu, jumpTo, showPost, selectMenu, clearJump } =
    useHomeNavigation()

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        background: BG,
        display: "flex",
        flexDirection: "column",
      }}
    >
      <div
        style={{
          paddingTop: `calc(${SAFE_T} + 16px)`,
          paddingLeft: 20,
          paddingRight: 20,
          paddingBottom: 12,
          display: "flex",
          alignItems: "center",
          gap: 12,
          flexShrink: 0,
        }}
      >
        <div
          style={{
            width: 36,
            height: 36,
            background: "#233F61",
            borderRadius: 11,
            boxShadow: `${GLOW} 0 0 18px 6px`,
            flexShrink: 0,
          }}
        >
          <img
            src={appLogo}
            alt="Símbolo da Alcateia"
            style={{
              width: "100%",
              height: "100%",
              objectFit: "contain",
              borderRadius: 11,
            }}
          />
        </div>
        <SlidingPillMenu
          items={TOP_MENU}
          active={topMenu}
          onSelect={(k) => {
            selectMenu(k)
          }}
        />
      </div>
      <div style={{ flex: 1, overflowY: "auto" }}>
        {topMenu === "news" && (
          <NewsFeed jumpTo={jumpTo} onJumpDone={clearJump} />
        )}
        {topMenu === "calendar" && <CalendarTab onLegendClick={showPost} />}
        {topMenu === "info" && <InformativosTab />}
      </div>
    </div>
  )
}
