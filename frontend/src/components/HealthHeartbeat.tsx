import { useEffect } from "react"

const HEALTH_CHECK_INTERVAL_MS = 5 * 60 * 1000

export default function HealthHeartbeat() {
  useEffect(() => {
    let active = true
    let requestInFlight = false
    let activeController: AbortController | null = null

    async function checkHealth() {
      if (requestInFlight) return
      requestInFlight = true
      const controller = new AbortController()
      activeController = controller
      const timeoutId = window.setTimeout(() => controller.abort(), 10_000)

      try {
        const response = await fetch("/api/health", {
          method: "GET",
          cache: "no-store",
          credentials: "same-origin",
          signal: controller.signal,
        })

        if (!response.ok && active) {
          console.warn(`Health check returned HTTP ${response.status}.`)
        }
      } catch {
        if (active) console.warn("Health check request failed.")
      } finally {
        window.clearTimeout(timeoutId)
        if (activeController === controller) activeController = null
        requestInFlight = false
      }
    }

    void checkHealth()
    const intervalId = window.setInterval(
      () => void checkHealth(),
      HEALTH_CHECK_INTERVAL_MS,
    )

    return () => {
      active = false
      window.clearInterval(intervalId)
      activeController?.abort()
    }
  }, [])

  return null
}
