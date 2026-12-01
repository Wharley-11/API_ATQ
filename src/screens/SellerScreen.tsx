import { useMemo, useState } from "react"
import AppDialog from "@/components/AppDialog"
import IconButton from "@/components/IconButton"
import { SELLER_ORDERS, SELLER_PRODUCTS } from "@/features/store/api/seller"
import SellerProductForm from "@/features/store/components/SellerProductForm"
import type { SellerProduct } from "@/features/store/types"
import { BG, BORDER, CARD, SAFE_T } from "@/lib/theme"
import type { SellerTab, StorePage } from "@/types/navigation"

const PURPLE = "#7c3aed"
type ProductFilter = "Todos" | "Ativos" | "Inativos" | "Sem estoque"

export default function SellerScreen({
  activeTab,
  onTabChange,
  onSwitchToBuyer,
  onOpenBuyerPage,
}: {
  activeTab: SellerTab
  onTabChange: (tab: SellerTab) => void
  onSwitchToBuyer: () => void
  onOpenBuyerPage: (page: StorePage) => void
}) {
  const [products, setProducts] = useState(SELLER_PRODUCTS)
  const [editing, setEditing] = useState<SellerProduct | "new" | null>(null)
  const [deactivating, setDeactivating] = useState<SellerProduct | null>(null)

  const saveProduct = (data: Omit<SellerProduct, "id" | "status">) => {
    if (editing === "new") {
      setProducts((current) => [
        {
          ...data,
          id: Date.now(),
          status: "active",
        },
        ...current,
      ])
    } else if (editing) {
      setProducts((current) =>
        current.map((item) =>
          item.id === editing.id ? { ...item, ...data } : item,
        ),
      )
    }
    setEditing(null)
    onTabChange("products")
  }

  const toggleStatus = (product: SellerProduct) => {
    if (product.status === "active") {
      setDeactivating(product)
      return
    }
    setProducts((current) =>
      current.map((item) =>
        item.id === product.id ? { ...item, status: "active" } : item,
      ),
    )
  }

  const confirmDeactivation = () => {
    if (!deactivating) return
    setProducts((current) =>
      current.map((item) =>
        item.id === deactivating.id ? { ...item, status: "inactive" } : item,
      ),
    )
    setDeactivating(null)
  }

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        background: BG,
      }}
    >
      <SellerHeader
        onSwitchToBuyer={onSwitchToBuyer}
        onOpenBuyerPage={onOpenBuyerPage}
      />
      <main style={{ flex: 1, overflowY: "auto", paddingBottom: 120 }}>
        {activeTab === "summary" && (
          <Summary
            products={products}
            onGoToProducts={() => onTabChange("products")}
          />
        )}
        {activeTab === "products" && (
          <Products
            products={products}
            onNew={() => setEditing("new")}
            onEdit={setEditing}
            onToggleStatus={toggleStatus}
          />
        )}
        {activeTab === "orders" && <Orders />}
        {activeTab === "profile" && (
          <Profile onSwitchToBuyer={onSwitchToBuyer} />
        )}
      </main>

      {editing && (
        <SellerProductForm
          product={editing === "new" ? undefined : editing}
          onClose={() => setEditing(null)}
          onSave={saveProduct}
        />
      )}
      {deactivating && (
        <AppDialog
          title="Desativar produto?"
          description={`“${deactivating.name}” deixará de aparecer para compradores. Você poderá reativá-lo quando quiser.`}
          confirmLabel="Desativar"
          destructive
          onCancel={() => setDeactivating(null)}
          onConfirm={confirmDeactivation}
        />
      )}
    </div>
  )
}

function SellerHeader({
  onSwitchToBuyer,
  onOpenBuyerPage,
}: {
  onSwitchToBuyer: () => void
  onOpenBuyerPage: (page: StorePage) => void
}) {
  return (
    <header
      style={{
        padding: `calc(${SAFE_T} + 16px) 20px 16px`,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 12,
        flexShrink: 0,
        borderBottom: `1px solid ${BORDER}`,
      }}
    >
      <div style={{ minWidth: 0 }}>
        <h1
          style={{
            margin: 0,
            color: "#fff",
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: "-.02em",
          }}
        >
          Minha Loja
        </h1>
        <p
          style={{
            margin: "2px 0 0",
            color: "#64748b",
            fontSize: 12,
            whiteSpace: "nowrap",
          }}
        >
          Painel do vendedor
        </p>
      </div>
      <div style={{ display: "flex", gap: 7 }}>
        <button
          type="button"
          onClick={onSwitchToBuyer}
          style={{
            height: 40,
            padding: "0 12px",
            border: `1px solid ${PURPLE}`,
            borderRadius: 12,
            background: PURPLE,
            color: "#fff",
            fontFamily: "'Outfit',sans-serif",
            fontSize: 12,
            fontWeight: 700,
            cursor: "pointer",
          }}
        >
          Comprar
        </button>
        <IconButton onClick={() => onOpenBuyerPage("favorites")}>
          <HeartIcon />
        </IconButton>
        <IconButton onClick={() => onOpenBuyerPage("cart")}>
          <CartIcon />
        </IconButton>
      </div>
    </header>
  )
}

function Summary({
  products,
  onGoToProducts,
}: {
  products: SellerProduct[]
  onGoToProducts: () => void
}) {
  const active = products.filter(
    (product) => product.status === "active",
  ).length
  const low = products.filter((product) => product.stock <= 3).length
  return (
    <div style={{ padding: "22px 20px" }}>
      <PageTitle
        title="Resumo"
        subtitle="Acompanhe o desempenho da sua loja."
      />
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 11,
          marginTop: 20,
        }}
      >
        <MetricCard
          label="Produtos ativos"
          value={String(active)}
          accent="#a78bfa"
        />
        <MetricCard label="Vendas no mês" value="R$ 3.842" accent="#34d399" />
        <div style={{ gridColumn: "1 / -1" }}>
          <MetricCard
            label="Estoque baixo"
            value={String(low)}
            accent="#fb923c"
          />
        </div>
      </div>
      <section style={{ marginTop: 28 }}>
        <div style={{ display: "flex", justifyContent: "space-between" }}>
          <h2 style={sectionTitle}>Precisa de atenção</h2>
          <button type="button" onClick={onGoToProducts} style={linkButton}>
            Ver catálogo
          </button>
        </div>
        <div style={{ display: "grid", gap: 10, marginTop: 12 }}>
          {products
            .filter((product) => product.stock <= 3)
            .map((product) => (
              <div key={product.id} style={attentionCard}>
                <div
                  style={{
                    width: 40,
                    height: 40,
                    display: "grid",
                    placeItems: "center",
                    borderRadius: 12,
                    background:
                      product.stock === 0
                        ? "rgba(239,68,68,.12)"
                        : "rgba(251,146,60,.12)",
                    color: product.stock === 0 ? "#f87171" : "#fb923c",
                  }}
                >
                  !
                </div>
                <div style={{ flex: 1 }}>
                  <strong style={{ color: "#e2e8f0", fontSize: 13 }}>
                    {product.name}
                  </strong>
                  <p
                    style={{
                      margin: "3px 0 0",
                      color: "#64748b",
                      fontSize: 11,
                    }}
                  >
                    {product.stock === 0
                      ? "Produto sem estoque"
                      : `Apenas ${product.stock} unidades disponíveis`}
                  </p>
                </div>
              </div>
            ))}
        </div>
      </section>
    </div>
  )
}

function Products({
  products,
  onNew,
  onEdit,
  onToggleStatus,
}: {
  products: SellerProduct[]
  onNew: () => void
  onEdit: (product: SellerProduct) => void
  onToggleStatus: (product: SellerProduct) => void
}) {
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState<ProductFilter>("Todos")
  const filtered = useMemo(
    () =>
      products.filter((product) => {
        const matchesSearch = `${product.name} ${product.brand}`
          .toLocaleLowerCase("pt-BR")
          .includes(search.toLocaleLowerCase("pt-BR"))
        const matchesFilter =
          filter === "Todos" ||
          (filter === "Ativos" && product.status === "active") ||
          (filter === "Inativos" && product.status === "inactive") ||
          (filter === "Sem estoque" && product.stock === 0)
        return matchesSearch && matchesFilter
      }),
    [filter, products, search],
  )

  return (
    <div style={{ padding: "22px 20px" }}>
      <div style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
        <div style={{ flex: 1 }}>
          <PageTitle
            title="Catálogo do vendedor"
            subtitle={`${products.length} produtos cadastrados`}
          />
        </div>
        <button type="button" onClick={onNew} style={primaryButton}>
          <span style={{ fontSize: 19, lineHeight: 1 }}>+</span>
          Novo produto
        </button>
      </div>

      <div style={{ ...searchBox, marginTop: 20 }}>
        <SearchIcon />
        <input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Buscar no catálogo..."
          style={searchInput}
        />
      </div>
      <div
        style={{
          display: "flex",
          gap: 8,
          overflowX: "auto",
          margin: "12px 0 18px",
        }}
      >
        {([
          "Todos",
          "Ativos",
          "Inativos",
          "Sem estoque",
        ] as ProductFilter[]).map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setFilter(item)}
            style={{
              flexShrink: 0,
              padding: "8px 12px",
              border: `1px solid ${filter === item ? PURPLE : BORDER}`,
              borderRadius: 999,
              background:
                filter === item ? "rgba(124,58,237,.22)" : "transparent",
              color: filter === item ? "#c4b5fd" : "#64748b",
              fontFamily: "'Outfit',sans-serif",
              fontSize: 11,
              fontWeight: 650,
              cursor: "pointer",
            }}
          >
            {item}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div style={emptyState}>
          <div style={{ color: "#7c3aed" }}>
            <PackageIcon />
          </div>
          <h3 style={{ margin: "12px 0 4px", color: "#fff", fontSize: 16 }}>
            {products.length === 0
              ? "Cadastre seu primeiro produto"
              : "Nenhum produto encontrado"}
          </h3>
          <p style={{ margin: 0, color: "#64748b", fontSize: 12 }}>
            {products.length === 0
              ? "Comece a vender para toda a comunidade universitária."
              : "Tente ajustar a busca ou os filtros."}
          </p>
          {products.length === 0 && (
            <button
              type="button"
              onClick={onNew}
              style={{ ...primaryButton, marginTop: 16 }}
            >
              Novo produto
            </button>
          )}
        </div>
      ) : (
        <div style={{ display: "grid", gap: 12 }}>
          {filtered.map((product) => (
            <ProductRow
              key={product.id}
              product={product}
              onEdit={() => onEdit(product)}
              onToggleStatus={() => onToggleStatus(product)}
            />
          ))}
        </div>
      )}
    </div>
  )
}

function ProductRow({
  product,
  onEdit,
  onToggleStatus,
}: {
  product: SellerProduct
  onEdit: () => void
  onToggleStatus: () => void
}) {
  return (
    <article
      style={{
        padding: 12,
        border: `1px solid ${BORDER}`,
        borderRadius: 18,
        background: CARD,
      }}
    >
      <div style={{ display: "flex", gap: 12 }}>
        <img
          src={product.img}
          alt={product.name}
          style={{
            width: 76,
            height: 76,
            flexShrink: 0,
            borderRadius: 13,
            objectFit: "cover",
            background: "#111827",
          }}
        />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div
            style={{ display: "flex", justifyContent: "space-between", gap: 8 }}
          >
            <div style={{ minWidth: 0 }}>
              <h3
                style={{
                  margin: 0,
                  overflow: "hidden",
                  color: "#f8fafc",
                  fontSize: 14,
                  fontWeight: 700,
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
              >
                {product.name}
              </h3>
              <p style={{ margin: "3px 0 0", color: "#64748b", fontSize: 11 }}>
                {product.brand}
              </p>
            </div>
            <span
              style={{
                flexShrink: 0,
                alignSelf: "flex-start",
                padding: "4px 7px",
                borderRadius: 999,
                background:
                  product.status === "active"
                    ? "rgba(52,211,153,.12)"
                    : "rgba(100,116,139,.15)",
                color: product.status === "active" ? "#6ee7b7" : "#94a3b8",
                fontSize: 9,
                fontWeight: 700,
              }}
            >
              {product.status === "active" ? "Ativo" : "Inativo"}
            </span>
          </div>
          <strong
            style={{
              display: "block",
              marginTop: 8,
              color: "#fff",
              fontSize: 14,
            }}
          >
            R$ {product.price}
          </strong>
          <span
            style={{
              color:
                product.stock === 0
                  ? "#f87171"
                  : product.stock <= 3
                    ? "#fb923c"
                    : "#64748b",
              fontSize: 10,
              fontWeight: product.stock <= 3 ? 700 : 500,
            }}
          >
            {product.stock === 0
              ? "Sem estoque"
              : product.stock <= 3
                ? `Estoque baixo · ${product.stock} un.`
                : `${product.stock} unidades em estoque`}
          </span>
        </div>
      </div>
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 9,
          marginTop: 12,
        }}
      >
        <button type="button" onClick={onEdit} style={outlineButton}>
          Editar
        </button>
        <button
          type="button"
          onClick={onToggleStatus}
          style={{
            ...dangerButton,
            background:
              product.status === "active"
                ? "rgba(116,28,53,.65)"
                : "rgba(124,58,237,.2)",
            borderColor: product.status === "active" ? "#742039" : PURPLE,
            color: product.status === "active" ? "#fecdd3" : "#c4b5fd",
          }}
        >
          {product.status === "active" ? "Desativar" : "Reativar"}
        </button>
      </div>
    </article>
  )
}

function Orders() {
  return (
    <div style={{ padding: "22px 20px" }}>
      <PageTitle title="Pedidos" subtitle="Acompanhe e prepare suas vendas." />
      <div style={{ display: "grid", gap: 12, marginTop: 20 }}>
        {SELLER_ORDERS.map((order) => (
          <article key={order.number} style={orderCard}>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <strong style={{ color: "#fff", fontSize: 14 }}>
                {order.number}
              </strong>
              <StatusBadge status={order.status} />
            </div>
            <p style={{ margin: "12px 0 4px", color: "#cbd5e1", fontSize: 13 }}>
              {order.customer}
            </p>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span style={{ color: "#64748b", fontSize: 11 }}>
                {order.date}
              </span>
              <strong style={{ color: "#fff", fontSize: 13 }}>
                {order.value}
              </strong>
            </div>
          </article>
        ))}
      </div>
    </div>
  )
}

function Profile({ onSwitchToBuyer }: { onSwitchToBuyer: () => void }) {
  return (
    <div style={{ padding: "22px 20px" }}>
      <PageTitle
        title="Perfil da loja"
        subtitle="Informações públicas do seu negócio."
      />
      <section
        style={{
          ...orderCard,
          marginTop: 20,
          display: "flex",
          alignItems: "center",
          gap: 14,
        }}
      >
        <div
          style={{
            width: 58,
            height: 58,
            display: "grid",
            placeItems: "center",
            borderRadius: 17,
            background: "linear-gradient(135deg,#7c3aed,#4f46e5)",
            color: "#fff",
            fontSize: 22,
            fontWeight: 800,
          }}
        >
          A
        </div>
        <div>
          <h2 style={{ margin: 0, color: "#fff", fontSize: 17 }}>
            Alcateia Store
          </h2>
          <p style={{ margin: "4px 0 0", color: "#64748b", fontSize: 12 }}>
            Florianópolis, SC · Desde 2023
          </p>
        </div>
      </section>
      <div style={{ ...orderCard, marginTop: 12 }}>
        {[
          ["Responsável", "João da Silva"],
          ["E-mail", "loja@alcateia.app"],
          ["Avaliação", "4,9 de 5"],
          ["Vendas concluídas", "128"],
        ].map(([label, value], index) => (
          <div
            key={label}
            style={{
              display: "flex",
              justifyContent: "space-between",
              gap: 12,
              padding: "13px 0",
              borderBottom: index < 3 ? `1px solid ${BORDER}` : "none",
            }}
          >
            <span style={{ color: "#64748b", fontSize: 12 }}>{label}</span>
            <strong style={{ color: "#e2e8f0", fontSize: 12 }}>{value}</strong>
          </div>
        ))}
      </div>
      <button
        type="button"
        onClick={onSwitchToBuyer}
        style={{
          ...outlineButton,
          width: "100%",
          height: 50,
          marginTop: 18,
          borderColor: PURPLE,
          color: "#c4b5fd",
        }}
      >
        Voltar ao modo comprador
      </button>
    </div>
  )
}

interface PageTitleProps {
  title: string
  subtitle: string
}

function PageTitle({ title, subtitle }: PageTitleProps) {
  return (
    <>
      <h2
        style={{
          margin: 0,
          color: "#fff",
          fontSize: 20,
          fontWeight: 700,
          letterSpacing: "-.02em",
        }}
      >
        {title}
      </h2>
      <p style={{ margin: "4px 0 0", color: "#64748b", fontSize: 12 }}>
        {subtitle}
      </p>
    </>
  )
}

function MetricCard({
  label,
  value,
  accent,
}: {
  label: string
  value: string
  accent: string
}) {
  return (
    <div
      style={{
        minHeight: 112,
        padding: 16,
        border: `1px solid ${BORDER}`,
        borderRadius: 18,
        background: `linear-gradient(145deg,${CARD},${accent}12)`,
      }}
    >
      <span style={{ color: "#64748b", fontSize: 11 }}>{label}</span>
      <strong
        style={{
          display: "block",
          marginTop: 18,
          color: accent,
          fontSize: 25,
          fontWeight: 750,
        }}
      >
        {value}
      </strong>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const color =
    status === "Entregue"
      ? "#6ee7b7"
      : status === "A enviar"
        ? "#fbbf24"
        : "#93c5fd"
  return (
    <span
      style={{
        padding: "5px 8px",
        borderRadius: 999,
        background: `${color}18`,
        color,
        fontSize: 9,
        fontWeight: 700,
      }}
    >
      {status}
    </span>
  )
}

function SearchIcon() {
  return (
    <svg
      width="17"
      height="17"
      viewBox="0 0 24 24"
      fill="none"
      stroke="#64748b"
      strokeWidth="2"
    >
      <circle cx="11" cy="11" r="8" />
      <path d="m21 21-4.35-4.35" />
    </svg>
  )
}

function HeartIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
    >
      <path d="M20.84 4.61a5.5 5.5 0 00-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 00-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 000-7.78z" />
    </svg>
  )
}

function CartIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
    >
      <circle cx="9" cy="21" r="1" />
      <circle cx="20" cy="21" r="1" />
      <path d="M1 1h4l2.68 13.39a2 2 0 002 1.61h9.72a2 2 0 001.97-1.67L23 6H6" />
    </svg>
  )
}

function PackageIcon() {
  return (
    <svg
      width="38"
      height="38"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
    >
      <path d="m21 8-9 5-9-5 9-5z" />
      <path d="m3 8 9 5v9l-9-5zM21 8l-9 5v9l9-5z" />
    </svg>
  )
}

const primaryButton: React.CSSProperties = {
  minHeight: 40,
  padding: "0 13px",
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  gap: 5,
  border: 0,
  borderRadius: 12,
  background: PURPLE,
  color: "#fff",
  fontFamily: "'Outfit',sans-serif",
  fontSize: 11,
  fontWeight: 700,
  cursor: "pointer",
}

const outlineButton: React.CSSProperties = {
  minHeight: 38,
  border: `1px solid ${BORDER}`,
  borderRadius: 11,
  background: "transparent",
  color: "#cbd5e1",
  fontFamily: "'Outfit',sans-serif",
  fontSize: 11,
  fontWeight: 700,
  cursor: "pointer",
}

const dangerButton: React.CSSProperties = {
  ...outlineButton,
}

const sectionTitle: React.CSSProperties = {
  margin: 0,
  color: "#fff",
  fontSize: 16,
  fontWeight: 700,
}

const linkButton: React.CSSProperties = {
  padding: 0,
  border: 0,
  background: "transparent",
  color: "#a78bfa",
  fontFamily: "'Outfit',sans-serif",
  fontSize: 11,
  fontWeight: 650,
  cursor: "pointer",
}

const attentionCard: React.CSSProperties = {
  display: "flex",
  alignItems: "center",
  gap: 12,
  padding: 12,
  border: `1px solid ${BORDER}`,
  borderRadius: 15,
  background: CARD,
}

const orderCard: React.CSSProperties = {
  padding: 16,
  border: `1px solid ${BORDER}`,
  borderRadius: 17,
  background: CARD,
}

const searchBox: React.CSSProperties = {
  height: 46,
  display: "flex",
  alignItems: "center",
  gap: 9,
  padding: "0 14px",
  border: `1px solid ${BORDER}`,
  borderRadius: 14,
  background: CARD,
}

const searchInput: React.CSSProperties = {
  flex: 1,
  minWidth: 0,
  border: 0,
  outline: "none",
  background: "transparent",
  color: "#f8fafc",
  fontFamily: "'Outfit',sans-serif",
  fontSize: 13,
}

const emptyState: React.CSSProperties = {
  minHeight: 260,
  padding: 30,
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  justifyContent: "center",
  border: `1px dashed ${BORDER}`,
  borderRadius: 18,
  background: CARD,
  textAlign: "center",
}
