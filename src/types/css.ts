import type { CSSProperties } from "react"

export type CSSVariables = CSSProperties & Record<`--${string}`, string | number>
