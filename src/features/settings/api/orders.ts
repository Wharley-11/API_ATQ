import type { Order } from "@/features/settings/types"

export const ORDERS: Order[] = [
  {
    id: "#4821",
    date: "20 ago, 2025",
    total: "R$ 868,90",
    status: "Em andamento",
    image:
      "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=240&h=240&fit=crop&auto=format",
    itemName: "Air Max Pulse",
  },
  {
    id: "#4756",
    date: "03 ago, 2025",
    total: "R$ 320,00",
    status: "Entregue",
    image:
      "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?w=240&h=240&fit=crop&auto=format",
    itemName: "Classic Tote",
  },
  {
    id: "#4612",
    date: "12 jul, 2025",
    total: "R$ 299,00",
    status: "Cancelado",
    image:
      "https://images.unsplash.com/photo-1582588678413-dbf45f4823e9?w=240&h=240&fit=crop&auto=format",
    itemName: "Canvas Slip",
  },
]
