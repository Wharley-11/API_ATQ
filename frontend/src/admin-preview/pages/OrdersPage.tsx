import { useCallback, useEffect, useState } from "react"

import type { FormEvent } from "react"

import { apiRequest, getOrder, getOrderTracking, getOrders } from "../api"

import type { Order, OrderTracking } from "../types"

const money = (value: string | number) =>
  new Intl.NumberFormat("pt-BR", {
    style: "currency",

    currency: "BRL",
  }).format(Number(value))

const ORDER_STATES = [
  "pending_payment",

  "paid",

  "processing",

  "shipped",

  "delivered",

  "cancelled",

  "returned",
]

export default function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([])

  const [sellerOrders, setSellerOrders] = useState<Order[]>([])

  const [selected, setSelected] = useState<Order | null>(null)

  const [tracking, setTracking] = useState<OrderTracking | null>(null)

  const [returnKind, setReturnKind] = useState<"troca" | "devolucao">(
    "devolucao",
  )

  const [returnReason, setReturnReason] = useState("")

  const [nextStatus, setNextStatus] = useState("processing")

  const [trackingCode, setTrackingCode] = useState("")

  const [notice, setNotice] = useState("")

  const [error, setError] = useState("")

  const [busy, setBusy] = useState(false)

  const reload = useCallback(async () => {
    setError("")

    try {
      const [ownOrders, ownSellerOrders] = await Promise.all([
        getOrders(),

        apiRequest<Order[]>("/seller/orders"),
      ])

      setOrders(ownOrders)

      setSellerOrders(ownSellerOrders)
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível carregar os pedidos.",
      )
    }
  }, [])

  useEffect(() => {
    void reload()
  }, [reload])

  async function showDetails(id: string) {
    setBusy(true)

    setError("")

    try {
      const [order, orderTracking] = await Promise.all([
        getOrder(id),

        getOrderTracking(id),
      ])

      setSelected(order)

      setTracking(orderTracking)
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : "Pedido indisponível.",
      )
    } finally {
      setBusy(false)
    }
  }

  async function refreshPayment() {
    if (!selected) return

    setBusy(true)

    setError("")

    try {
      const payment = await apiRequest<Record<string, unknown>>(
        `/order/${encodeURIComponent(selected.id)}/payment`,
      )

      setNotice(
        `Pagamento atualizado: ${String(payment.payment_status ?? "indisponível")}`,
      )

      await reload()
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível consultar o pagamento.",
      )
    } finally {
      setBusy(false)
    }
  }

  async function submitReturn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!selected) return

    setBusy(true)

    setError("")

    setNotice("")

    try {
      const result = await apiRequest<{ ticket_id: string }>(
        `/orders/${encodeURIComponent(selected.id)}/return`,

        {
          method: "POST",

          body: JSON.stringify({ kind: returnKind, reason: returnReason }),
        },
      )

      setNotice(`Solicitação registrada. Protocolo: ${result.ticket_id}`)

      setReturnReason("")
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível abrir a solicitação.",
      )
    } finally {
      setBusy(false)
    }
  }

  async function updateSellerOrder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!selected) return

    setBusy(true)

    setError("")

    setNotice("")

    try {
      await apiRequest(`/order/${encodeURIComponent(selected.id)}/status`, {
        method: "PATCH",

        body: JSON.stringify({
          status: nextStatus,

          tracking_code: trackingCode || null,
        }),
      })

      setNotice("Status do pedido atualizado.")

      await reload()

      await showDetails(selected.id)
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível atualizar o pedido.",
      )
    } finally {
      setBusy(false)
    }
  }

  async function updateListedSellerOrder(
    event: FormEvent<HTMLFormElement>,

    orderId: string,
  ) {
    event.preventDefault()

    setBusy(true)

    setError("")

    setNotice("")

    try {
      await apiRequest(`/order/${encodeURIComponent(orderId)}/status`, {
        method: "PATCH",

        body: JSON.stringify({
          status: nextStatus,

          tracking_code: trackingCode || null,
        }),
      })

      setNotice("Status do pedido atualizado.")

      await reload()
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível atualizar o pedido.",
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="preview-stack">
      <div className="preview-panel">
        <h2>Meus pedidos</h2>
        <p className="muted">Histórico e detalhes consultados pela API.</p>
        {error && <p className="preview-notice error">{error}</p>}
        {notice && <p className="preview-notice">{notice}</p>}
        {orders.length === 0 ? (
          <p className="muted">Nenhum pedido associado a esta conta.</p>
        ) : (
          orders.map((order) => (
            <div className="preview-row" key={order.id}>
              <span>
                <strong>{order.id}</strong>
                <span className="muted">
                  {" "}
                  · {new Date(order.created_at).toLocaleString("pt-BR")} ·{" "}
                  {money(order.total)} · {order.status}
                </span>
              </span>
              <button
                className="button-secondary"
                disabled={busy}
                onClick={() => void showDetails(order.id)}
                type="button"
              >
                Detalhes
              </button>
            </div>
          ))
        )}
      </div>

      {selected && (
        <div className="preview-panel preview-stack">
          <h2>Pedido {selected.id}</h2>
          <p>
            Estado: <span className="preview-pill">{selected.status}</span>
            {" · "}Total: {money(selected.total)}
            {" · "}CEP: {selected.destination_cep || "—"}
          </p>
          <div className="preview-stack">
            {selected.items.map((item, index) => (
              <div
                className="preview-row"
                key={`${item.product_id ?? "item"}-${index}`}
              >
                <span>
                  {item.product_name} × {item.quantity}
                </span>
                <strong>{money(item.unit_price)}</strong>
              </div>
            ))}
          </div>
          {tracking && (
            <div>
              <h3>Acompanhamento</h3>
              <p>
                {tracking.current_status}
                {tracking.tracking_code ? ` · ${tracking.tracking_code}` : ""}
              </p>
              {tracking.history.map((item, index) => (
                <p className="muted" key={`${item.created_at}-${index}`}>
                  {new Date(item.created_at).toLocaleString("pt-BR")} ·{" "}
                  {item.status}
                  {item.note ? ` · ${item.note}` : ""}
                </p>
              ))}
            </div>
          )}
          <div className="preview-actions">
            <button
              className="button-secondary"
              disabled={busy}
              onClick={() => void refreshPayment()}
              type="button"
            >
              Consultar pagamento
            </button>
          </div>
          <form className="preview-form" onSubmit={submitReturn}>
            <h3>Solicitar troca ou devolução</h3>
            <label>
              Tipo
              <select
                onChange={(event) =>
                  setReturnKind(event.target.value as "troca" | "devolucao")
                }
                value={returnKind}
              >
                <option value="devolucao">Devolução</option>
                <option value="troca">Troca</option>
              </select>
            </label>
            <label>
              Motivo (mínimo 10 caracteres)
              <textarea
                minLength={10}
                onChange={(event) => setReturnReason(event.target.value)}
                required
                value={returnReason}
              />
            </label>
            <button className="button-secondary" disabled={busy} type="submit">
              Enviar solicitação
            </button>
          </form>
          <form className="preview-form" onSubmit={updateSellerOrder}>
            <h3>Atualização de vendedor/admin</h3>
            <label>
              Status
              <select
                onChange={(event) => setNextStatus(event.target.value)}
                value={nextStatus}
              >
                {ORDER_STATES.map((state) => (
                  <option key={state} value={state}>
                    {state}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Código de rastreio
              <input
                onChange={(event) => setTrackingCode(event.target.value)}
                value={trackingCode}
              />
            </label>
            <button className="button-secondary" disabled={busy} type="submit">
              Atualizar status
            </button>
          </form>
        </div>
      )}

      <div className="preview-panel">
        <h2>Pedidos de vendedor</h2>
        {sellerOrders.length === 0 ? (
          <p className="muted">
            Nenhum pedido de venda encontrado para esta conta.
          </p>
        ) : (
          sellerOrders.map((order) => (
            <form
              className="preview-row"
              key={order.id}
              onSubmit={(event) =>
                void updateListedSellerOrder(event, order.id)
              }
            >
              <span>
                <strong>{order.id}</strong>
                <span className="muted"> · {order.status}</span>
              </span>
              <div className="preview-actions">
                <select
                  aria-label="Novo status do pedido"
                  onChange={(event) => setNextStatus(event.target.value)}
                  value={nextStatus}
                >
                  {ORDER_STATES.map((state) => (
                    <option key={state} value={state}>
                      {state}
                    </option>
                  ))}
                </select>
                <input
                  aria-label="Código de rastreio"
                  onChange={(event) => setTrackingCode(event.target.value)}
                  placeholder="Rastreio"
                  value={trackingCode}
                />
                <button
                  className="button-secondary"
                  disabled={busy}
                  type="submit"
                >
                  Atualizar
                </button>
              </div>
            </form>
          ))
        )}
      </div>
    </section>
  )
}
