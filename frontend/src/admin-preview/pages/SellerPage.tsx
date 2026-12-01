import { useCallback, useEffect, useMemo, useState } from "react"
import type { FormEvent } from "react"

import AppDialog from "@/components/AppDialog"
import type { SellerTab } from "@/types/navigation"

import { apiRequest } from "../api"
import type { PreviewUser, Product } from "../types"
import OrdersPage from "./OrdersPage"
import ProfilePage from "./ProfilePage"

type ProductFilter = "all" | "active" | "inactive" | "out-of-stock"

type ProductDraft = {
  name: string
  brand: string
  description: string
  price: string
  stock: string
  badge: string
  image_url: string
  weight_kg: string
  height_cm: string
  width_cm: string
  length_cm: string
}

const EMPTY_DRAFT: ProductDraft = {
  name: "",
  brand: "",
  description: "",
  price: "",
  stock: "0",
  badge: "",
  image_url: "",
  weight_kg: "0.5",
  height_cm: "10",
  width_cm: "20",
  length_cm: "30",
}

const FILTERS: Array<{ value: ProductFilter; label: string }> = [
  { value: "all", label: "Todos" },
  { value: "active", label: "Ativos" },
  { value: "inactive", label: "Inativos" },
  { value: "out-of-stock", label: "Sem estoque" },
]

const money = (value: string | number) =>
  new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  }).format(Number(value))

function messageFromError(reason: unknown) {
  return reason instanceof Error
    ? reason.message
    : "Não foi possível concluir a operação."
}

export default function SellerPage({
  activeTab,
  onTabChange,
  onSwitchToBuyer,
  user,
  onProfileChange,
}: {
  activeTab: SellerTab
  onTabChange: (tab: SellerTab) => void
  onSwitchToBuyer: () => void
  user: PreviewUser
  onProfileChange: (user: PreviewUser) => void
}) {
  const [products, setProducts] = useState<Product[]>([])
  const [loading, setLoading] = useState(true)
  const [productsLoadFailed, setProductsLoadFailed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState<ProductFilter>("all")
  const [editing, setEditing] = useState<Product | null>(null)
  const [editorOpen, setEditorOpen] = useState(false)
  const [draft, setDraft] = useState<ProductDraft>(EMPTY_DRAFT)
  const [deactivating, setDeactivating] = useState<Product | null>(null)
  const [notice, setNotice] = useState("")
  const [error, setError] = useState("")

  const loadProducts = useCallback(async () => {
    setLoading(true)
    setError("")
    setProductsLoadFailed(false)
    try {
      setProducts(await apiRequest<Product[]>("/seller/products"))
    } catch (reason) {
      setProductsLoadFailed(true)
      setError(messageFromError(reason))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadProducts()
  }, [loadProducts])

  const filteredProducts = useMemo(
    () =>
      products.filter((product) => {
        const query = search.trim().toLocaleLowerCase("pt-BR")
        const matchesSearch = `${product.name} ${product.brand ?? ""}`
          .toLocaleLowerCase("pt-BR")
          .includes(query)
        const matchesFilter =
          filter === "all" ||
          (filter === "active" && product.active) ||
          (filter === "inactive" && !product.active) ||
          (filter === "out-of-stock" && product.stock === 0)
        return matchesSearch && matchesFilter
      }),
    [filter, products, search],
  )

  const activeProducts = products.filter((product) => product.active)
  const lowStockProducts = activeProducts.filter(
    (product) => product.stock > 0 && product.stock <= 3,
  )
  const outOfStockProducts = activeProducts.filter(
    (product) => product.stock === 0,
  )
  const attentionProducts = activeProducts.filter((product) => product.stock <= 3)

  function startCreate() {
    setEditing(null)
    setDraft({ ...EMPTY_DRAFT })
    setEditorOpen(true)
    setError("")
    setNotice("")
  }

  function startEdit(product: Product) {
    setEditing(product)
    setEditorOpen(true)
    setDraft({
      ...EMPTY_DRAFT,
      name: product.name,
      brand: product.brand ?? "",
      description: product.description ?? "",
      price: String(product.price),
      stock: String(product.stock),
      badge: product.badge ?? "",
      image_url: product.image_url ?? "",
    })
    setError("")
    setNotice("")
  }

  async function saveProduct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError("")
    setNotice("")

    const commonFields = {
      name: draft.name.trim(),
      brand: draft.brand.trim(),
      description: draft.description.trim(),
      price: Number(draft.price),
      stock: Number(draft.stock),
      badge: draft.badge.trim(),
      image_url: draft.image_url.trim(),
    }

    try {
      if (editing) {
        await apiRequest<Product>(
          `/seller/product/${encodeURIComponent(editing.id)}`,
          {
            method: "PATCH",
            body: JSON.stringify(commonFields),
          },
        )
      } else {
        await apiRequest<Product>("/seller/products", {
          method: "POST",
          body: JSON.stringify({
            ...commonFields,
            weight_kg: Number(draft.weight_kg),
            height_cm: Number(draft.height_cm),
            width_cm: Number(draft.width_cm),
            length_cm: Number(draft.length_cm),
          }),
        })
      }

      setProducts(await apiRequest<Product[]>("/seller/products"))
      setEditing(null)
      setEditorOpen(false)
      setNotice(editing ? "Produto atualizado." : "Produto cadastrado.")
      onTabChange("products")
    } catch (reason) {
      setError(messageFromError(reason))
    } finally {
      setBusy(false)
    }
  }

  async function setProductActive(product: Product, active: boolean) {
    setBusy(true)
    setError("")
    setNotice("")
    try {
      await apiRequest<Product>(
        `/seller/product/${encodeURIComponent(product.id)}`,
        {
          method: "PATCH",
          body: JSON.stringify({ active }),
        },
      )
      setProducts(await apiRequest<Product[]>("/seller/products"))
      setNotice(active ? "Produto reativado." : "Produto desativado.")
    } catch (reason) {
      setError(messageFromError(reason))
    } finally {
      setBusy(false)
      setDeactivating(null)
    }
  }

  return (
    <section className="preview-stack admin-seller-page">
      <header className="preview-panel admin-seller-header">
        <div>
          <h2>Minha loja</h2>
          <p className="muted">
            Produtos gerenciados pela conta {user.username}.
          </p>
        </div>
        <button
          className="button-secondary"
          onClick={onSwitchToBuyer}
          type="button"
        >
          Comprar
        </button>
      </header>

      {error && <p className="preview-notice error">{error}</p>}
      {notice && <p className="preview-notice">{notice}</p>}

      {activeTab === "summary" && (
        <section className="preview-panel">
          <h2>Resumo</h2>
          <p className="muted">
            Números calculados a partir dos produtos retornados pela API.
          </p>
          {loading ? (
            <p className="muted">Carregando produtos…</p>
          ) : productsLoadFailed ? (
            <p className="muted">Não foi possível carregar o resumo.</p>
          ) : (
            <>
              <div className="admin-seller-metrics">
                <Metric label="Produtos ativos" value={activeProducts.length} />
                <Metric label="Estoque baixo" value={lowStockProducts.length} />
                <Metric
                  label="Sem estoque"
                  value={outOfStockProducts.length}
                />
              </div>
              <div className="admin-seller-attention">
                <div className="admin-seller-attention-heading">
                  <h3>Precisa de atenção</h3>
                  <button
                    className="button-secondary"
                    onClick={() => onTabChange("products")}
                    type="button"
                  >
                    Ver produtos
                  </button>
                </div>
                {attentionProducts.length === 0 ? (
                  <p className="muted">Nenhum produto com estoque baixo.</p>
                ) : (
                  attentionProducts.map((product) => (
                    <div className="preview-row" key={product.id}>
                      <strong>{product.name}</strong>
                      <span className="preview-pill">
                        {product.stock === 0
                          ? "Sem estoque"
                          : `${product.stock} unidade(s)`}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </>
          )}
        </section>
      )}

      {activeTab === "products" && (
        <section className="preview-panel">
          <div className="admin-seller-products-heading">
            <div>
              <h2>Catálogo do vendedor</h2>
              <p className="muted">{products.length} produto(s)</p>
            </div>
            <button
              className="button-primary"
              onClick={startCreate}
              type="button"
            >
              Novo produto
            </button>
          </div>
          <label className="admin-seller-search">
            <input
              aria-label="Buscar produtos"
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Buscar no catálogo"
              value={search}
            />
          </label>
          <div className="admin-seller-filters">
            {FILTERS.map((item) => (
              <button
                key={item.value}
                aria-pressed={filter === item.value}
                className={
                  filter === item.value
                    ? "admin-seller-filter active"
                    : "admin-seller-filter"
                }
                onClick={() => setFilter(item.value)}
                type="button"
              >
                {item.label}
              </button>
            ))}
          </div>
          {loading ? (
            <p className="muted">Carregando produtos…</p>
          ) : productsLoadFailed ? (
            <div className="admin-seller-empty">
              <h3>Catálogo indisponível</h3>
              <p className="muted">
                Tente carregar os produtos novamente.
              </p>
              <button
                className="button-secondary"
                onClick={() => void loadProducts()}
                type="button"
              >
                Tentar novamente
              </button>
            </div>
          ) : filteredProducts.length === 0 ? (
            <div className="admin-seller-empty">
              <h3>
                {products.length === 0
                  ? "Cadastre seu primeiro produto"
                  : "Nenhum produto encontrado"}
              </h3>
              <p className="muted">
                {products.length === 0
                  ? "Os produtos cadastrados serão publicados no marketplace."
                  : "Tente mudar a busca ou os filtros."}
              </p>
            </div>
          ) : (
            <div className="admin-seller-product-list">
              {filteredProducts.map((product) => (
                <ProductCard
                  key={product.id}
                  product={product}
                  busy={busy}
                  onEdit={() => startEdit(product)}
                  onToggle={() => {
                    if (product.active) setDeactivating(product)
                    else void setProductActive(product, true)
                  }}
                />
              ))}
            </div>
          )}
        </section>
      )}

      {activeTab === "orders" && <OrdersPage />}
      {activeTab === "profile" && (
        <ProfilePage onProfileChange={onProfileChange} />
      )}

      {editorOpen && (
        <ProductEditor
          product={editing}
          draft={draft}
          busy={busy}
          error={error}
          onChange={setDraft}
          onClose={() => {
            setEditing(null)
            setEditorOpen(false)
            setDraft({ ...EMPTY_DRAFT })
            setError("")
          }}
          onSubmit={saveProduct}
        />
      )}

      {deactivating && (
        <AppDialog
          title="Desativar produto?"
          description={`“${deactivating.name}” deixará de aparecer no catálogo. Você poderá reativá-lo depois.`}
          confirmLabel="Desativar"
          destructive
          onCancel={() => setDeactivating(null)}
          onConfirm={() => void setProductActive(deactivating, false)}
        />
      )}
    </section>
  )
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <div className="admin-seller-metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}

function ProductCard({
  product,
  busy,
  onEdit,
  onToggle,
}: {
  product: Product
  busy: boolean
  onEdit: () => void
  onToggle: () => void
}) {
  return (
    <article className="admin-seller-product">
      <div className="admin-seller-product-main">
        {product.image_url ? (
          <img src={product.image_url} alt="" loading="lazy" />
        ) : (
          <div className="admin-seller-product-placeholder" aria-hidden="true">
            A
          </div>
        )}
        <div className="admin-seller-product-info">
          <div className="admin-seller-product-title">
            <div>
              <h3>{product.name}</h3>
              <p>{product.brand || "Alcateia"}</p>
            </div>
            <span
              className={
                product.active
                  ? "admin-seller-status active"
                  : "admin-seller-status inactive"
              }
            >
              {product.active ? "Ativo" : "Inativo"}
            </span>
          </div>
          <strong>{money(product.price)}</strong>
          <span
            className={
              product.stock === 0
                ? "admin-seller-stock empty"
                : product.stock <= 3
                  ? "admin-seller-stock low"
                  : "admin-seller-stock"
            }
          >
            {product.stock === 0
              ? "Sem estoque"
              : product.stock <= 3
                ? `Estoque baixo · ${product.stock} un.`
                : `${product.stock} unidades em estoque`}
          </span>
        </div>
      </div>
      <div className="admin-seller-product-actions">
        <button
          className="button-secondary"
          disabled={busy}
          onClick={onEdit}
          type="button"
        >
          Editar
        </button>
        <button
          className={
            product.active ? "button-danger" : "button-secondary"
          }
          disabled={busy}
          onClick={onToggle}
          type="button"
        >
          {product.active ? "Desativar" : "Reativar"}
        </button>
      </div>
    </article>
  )
}

function ProductEditor({
  product,
  draft,
  busy,
  error,
  onChange,
  onClose,
  onSubmit,
}: {
  product: Product | null
  draft: ProductDraft
  busy: boolean
  error: string
  onChange: (draft: ProductDraft) => void
  onClose: () => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
}) {
  function update(field: keyof ProductDraft, value: string) {
    onChange({ ...draft, [field]: value })
  }

  return (
    <div className="admin-seller-modal">
      <section
        aria-labelledby="seller-product-editor-title"
        aria-modal="true"
        className="preview-panel admin-seller-editor"
        role="dialog"
      >
        <div className="admin-seller-editor-heading">
          <h2 id="seller-product-editor-title">
            {product ? "Editar produto" : "Novo produto"}
          </h2>
          <button
            aria-label="Fechar formulário"
            className="button-secondary"
            disabled={busy}
            onClick={onClose}
            type="button"
          >
            Fechar
          </button>
        </div>
        <form className="preview-form" onSubmit={(event) => void onSubmit(event)}>
          <label>
            Nome *
            <input
              maxLength={160}
              onChange={(event) => update("name", event.target.value)}
              required
              value={draft.name}
            />
          </label>
          <label>
            Marca
            <input
              maxLength={80}
              onChange={(event) => update("brand", event.target.value)}
              value={draft.brand}
            />
          </label>
          <label>
            Descrição
            <textarea
              maxLength={4000}
              onChange={(event) => update("description", event.target.value)}
              value={draft.description}
            />
          </label>
          <label>
            Preço (R$) *
            <input
              min="0.01"
              onChange={(event) => update("price", event.target.value)}
              required
              step="0.01"
              type="number"
              value={draft.price}
            />
          </label>
          <label>
            Estoque *
            <input
              min="0"
              onChange={(event) => update("stock", event.target.value)}
              required
              step="1"
              type="number"
              value={draft.stock}
            />
          </label>
          <label>
            Selo (opcional)
            <input
              maxLength={40}
              onChange={(event) => update("badge", event.target.value)}
              value={draft.badge}
            />
          </label>
          <label>
            Imagem (URL)
            <input
              onChange={(event) => update("image_url", event.target.value)}
              type="url"
              value={draft.image_url}
            />
          </label>
          {!product && (
            <div className="admin-seller-package-fields">
              <p className="muted">
                Medidas da embalagem são exigidas pela API para calcular o frete.
              </p>
              <label>
                Peso (kg) *
                <input
                  min="0.001"
                  onChange={(event) => update("weight_kg", event.target.value)}
                  required
                  step="0.001"
                  type="number"
                  value={draft.weight_kg}
                />
              </label>
              <label>
                Altura (cm) *
                <input
                  min="0.1"
                  onChange={(event) => update("height_cm", event.target.value)}
                  required
                  step="0.1"
                  type="number"
                  value={draft.height_cm}
                />
              </label>
              <label>
                Largura (cm) *
                <input
                  min="0.1"
                  onChange={(event) => update("width_cm", event.target.value)}
                  required
                  step="0.1"
                  type="number"
                  value={draft.width_cm}
                />
              </label>
              <label>
                Comprimento (cm) *
                <input
                  min="0.1"
                  onChange={(event) => update("length_cm", event.target.value)}
                  required
                  step="0.1"
                  type="number"
                  value={draft.length_cm}
                />
              </label>
            </div>
          )}
          {error && <p className="preview-notice error">{error}</p>}
          <div className="preview-actions">
            <button
              className="button-primary"
              disabled={busy}
              type="submit"
            >
              {busy ? "Salvando…" : product ? "Salvar alterações" : "Cadastrar"}
            </button>
            <button
              className="button-secondary"
              disabled={busy}
              onClick={onClose}
              type="button"
            >
              Cancelar
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
