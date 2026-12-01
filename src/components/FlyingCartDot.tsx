import type { FlyAnimation } from "@/features/store/types"
import type { CSSVariables } from "@/types/css"
export default function FlyingCartDot({
  animation,
}: {
  animation: FlyAnimation | null
}) {
  if (!animation) return null
  const style: CSSVariables = {
    position: "fixed",
    pointerEvents: "none",
    zIndex: 9999,
    left: animation.startX,
    top: animation.startY,
    width: 10,
    height: 10,
    borderRadius: "50%",
    background: "#fff",
    transform: "translate(-50%,-50%)",
    animation: "flyBag 0.58s cubic-bezier(0.4,0,0.6,1) both",
    "--dx": `${animation.endX - animation.startX}px`,
    "--dy": `${animation.endY - animation.startY}px`,
  }
  return <div key={animation.key} style={style} />
}
