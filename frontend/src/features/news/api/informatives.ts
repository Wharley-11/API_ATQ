import type { Informative } from "@/features/news/types"

export const INFORMATIVOS: Informative[] = [
  {
    id: 1,
    icon: "🚀",
    title: "Versão 2.4 disponível",
    body: "Novidades: Calendário interativo, feed Informativos, animação de coração e melhorias de performance geral do app.",
    date: "Hoje, 09:00",
    type: "update",
  },
  {
    id: 2,
    icon: "⚙️",
    title: "Ajuste no sistema de notificações",
    body: "As notificações push foram recalibradas. Verifique em Configurações > Notificações se suas preferências estão corretas.",
    date: "Ontem, 14:30",
    type: "system",
  },
  {
    id: 3,
    icon: "🔔",
    title: "Configurações pendentes",
    body: "Você ainda não definiu seus interesses na loja. Complete o perfil para receber recomendações personalizadas.",
    date: "22 ago, 10:15",
    type: "config",
  },
  {
    id: 4,
    icon: "🛡️",
    title: "Atualização de segurança aplicada",
    body: "Uma correção de segurança foi aplicada automaticamente. Nenhuma ação necessária da sua parte.",
    date: "21 ago, 08:00",
    type: "system",
  },
  {
    id: 5,
    icon: "📦",
    title: "Sua última compra foi enviada",
    body: "O pedido #4821 foi despachado e deve chegar em até 3 dias úteis. Acompanhe em Loja > Meus Pedidos.",
    date: "20 ago, 17:45",
    type: "info",
  },
  {
    id: 6,
    icon: "💳",
    title: "Método de pagamento expirando",
    body: "Seu cartão com final 4291 expira em 30 dias. Atualize em Configurações > Pagamentos para evitar interrupções.",
    date: "19 ago, 12:00",
    type: "config",
  },
]

export const INFO_TYPE_COLORS: Record<string, string> = {
  update: "#7c3aed",
  system: "#0891b2",
  config: "#d97706",
  info: "#16a34a",
}
