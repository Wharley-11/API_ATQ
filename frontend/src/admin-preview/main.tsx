import React from "react"

import ReactDOM from "react-dom/client"
import AdminPreviewApp from "./App"
import HealthHeartbeat from "../components/HealthHeartbeat"
import "./styles.css"

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <AdminPreviewApp />
    <HealthHeartbeat />
  </React.StrictMode>,
)
