import React from "react"
import ReactDOM from "react-dom/client"
import App from "@/App"
import HealthHeartbeat from "@/components/HealthHeartbeat"
import "@/index.css"

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
    <HealthHeartbeat />
  </React.StrictMode>,
)
