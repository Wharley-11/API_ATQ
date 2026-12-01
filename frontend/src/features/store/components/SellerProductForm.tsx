import { useMemo, useState } from "react"
import AppDialog from "@/components/AppDialog"
import ScreenHeader from "@/components/ScreenHeader"
import type { SellerProduct } from "@/features/store/types"
import { BG, BORDER, CARD, SAFE_B } from "@/lib/theme"

const PURPLE = "#7c3aed"

type FormData = Omit<SellerProduct, "id" | "status">
type Errors = Partial<Record<keyof FormData, string>>

const EMPTY_FORM: FormData = {
  name: "",
  brand: "",
  category: "Roupas",
  description: "",
  price: "",
  stock: 0,
  img: "",
  weight: "0,5",
  height: "10",
  width: "20",
  length: "30",
}

export default function SellerProductForm({
  product,
  onClose,
  onSave,
}: {
  product?: SellerProduct
  onClose: () => void
  onSave: (data: FormData) => void
}) {
  const initial = useMemo<FormData>(
    () =>
      product
        ? {
            name: product.name,
            brand: product.brand,
            category: product.category,
            description: product.description,
            price: product.price,
            stock: product.stock,
            img: product.img,
            weight: product.weight,
            height: product.height,
            width: product.width,
            length: product.length,
          }
        : EMPTY_FORM,
    [product],
  )
  const [form, setForm] = useState(initial)
  const [errors, setErrors] = useState<Errors>({})
  const [saving, setSaving] = useState(false)
  const [showDiscard, setShowDiscard] = useState(false)
  const [additionalPhotos, setAdditionalPhotos] = useState(0)
  const dirty =
    JSON.stringify(form) !== JSON.stringify(initial) || additionalPhotos > 0

  const setField = <K extends keyof FormData>(key: K, value: FormData[K]) => {
    setForm((previous) => ({ ...previous, [key]: value }))
    if (errors[key])
      setErrors((previous) => ({ ...previous, [key]: undefined }))
  }

  const validate = () => {
    const next: Errors = {}
    if (!form.name.trim()) next.name = "Informe o nome do produto."
    if (!form.brand.trim()) next.brand = "Informe a marca."
    if (!form.price.trim()) next.price = "Informe o preço."
    else if (!/^\d+(,\d{1,2})?$/.test(form.price))
      next.price = "Use um valor válido, como 89,90."
    if (!Number.isInteger(form.stock) || form.stock < 0)
      next.stock = "O estoque deve ser um número inteiro maior ou igual a zero."
    ;(["weight", "height", "width", "length"] as const).forEach((key) => {
      if (!form[key] || Number(form[key].replace(",", ".")) <= 0)
        next[key] = "Informe uma medida válida."
    })
    setErrors(next)
    return Object.keys(next).length === 0
  }

  const submit = () => {
    if (!validate()) return
    setSaving(true)
    window.setTimeout(() => {
      onSave(form)
      setSaving(false)
    }, 650)
  }

  const requestClose = () => (dirty ? setShowDiscard(true) : onClose())

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 450,
        display: "flex",
        flexDirection: "column",
        background: BG,
      }}
    >
      <ScreenHeader
        title={product ? "Editar produto" : "Novo produto"}
        onBack={requestClose}
      />
      <main style={{ flex: 1, overflowY: "auto", padding: "20px 20px 140px" }}>
        <Section title="Fotos">
          <div style={{ display: "flex", gap: 10, overflowX: "auto" }}>
            <PhotoButton
              label={form.img ? "Foto principal adicionada" : "Foto principal"}
              main
              onChange={() =>
                setField(
                  "img",
                  form.img ||
                    "https://images.unsplash.com/photo-1523381210434-271e8be1f52b?w=300&h=300&fit=crop&auto=format",
                )
              }
            />
            <PhotoButton
              label={
                additionalPhotos
                  ? `${additionalPhotos} adicional(is)`
                  : "Fotos adicionais"
              }
              onChange={() => setAdditionalPhotos((count) => count + 1)}
            />
          </div>
        </Section>

        <Section title="Informações">
          <Field
            label="Nome *"
            value={form.name}
            onChange={(value) => setField("name", value)}
            error={errors.name}
            placeholder="Ex.: Camiseta UFSC"
          />
          <Field
            label="Marca *"
            value={form.brand}
            onChange={(value) => setField("brand", value)}
            error={errors.brand}
            placeholder="Nome da marca"
          />
          <label style={labelStyle}>
            Categoria
            <select
              value={form.category}
              onChange={(event) =>
                setField("category", event.target.value as FormData["category"])
              }
              style={inputStyle}
            >
              <option>Roupas</option>
              <option>Calçados</option>
              <option>Acessórios</option>
            </select>
          </label>
          <label style={labelStyle}>
            Descrição
            <textarea
              value={form.description}
              onChange={(event) => setField("description", event.target.value)}
              placeholder="Conte os detalhes do produto"
              rows={4}
              style={{ ...inputStyle, resize: "none" }}
            />
          </label>
          <div
            style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}
          >
            <Field
              label="Preço *"
              value={form.price}
              onChange={(value) => setField("price", value)}
              error={errors.price}
              placeholder="0,00"
              prefix="R$"
              inputMode="decimal"
            />
            <Field
              label="Estoque"
              value={String(form.stock)}
              onChange={(value) => setField("stock", Number(value))}
              error={errors.stock}
              inputMode="numeric"
            />
          </div>
        </Section>

        <Section
          title="Embalagem e envio"
          hint="Dimensões da embalagem, usadas para calcular o custo do frete."
        >
          <div
            style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}
          >
            <Field
              label="Peso (kg)"
              value={form.weight}
              onChange={(value) => setField("weight", value)}
              error={errors.weight}
              inputMode="decimal"
            />
            <Field
              label="Altura (cm)"
              value={form.height}
              onChange={(value) => setField("height", value)}
              error={errors.height}
              inputMode="decimal"
            />
            <Field
              label="Largura (cm)"
              value={form.width}
              onChange={(value) => setField("width", value)}
              error={errors.width}
              inputMode="decimal"
            />
            <Field
              label="Comprimento (cm)"
              value={form.length}
              onChange={(value) => setField("length", value)}
              error={errors.length}
              inputMode="decimal"
            />
          </div>
        </Section>
      </main>
      <div
        style={{
          position: "fixed",
          left: 0,
          right: 0,
          bottom: 0,
          zIndex: 5,
          padding: `14px 20px calc(${SAFE_B} + 14px)`,
          borderTop: `1px solid ${BORDER}`,
          background: "rgba(3,8,17,.96)",
          backdropFilter: "blur(16px)",
        }}
      >
        <button
          type="button"
          disabled={saving}
          onClick={submit}
          style={{
            width: "100%",
            height: 52,
            border: 0,
            borderRadius: 15,
            background: PURPLE,
            color: "#fff",
            fontFamily: "'Outfit',sans-serif",
            fontSize: 15,
            fontWeight: 750,
            opacity: saving ? 0.65 : 1,
            cursor: saving ? "wait" : "pointer",
          }}
        >
          {saving
            ? "Salvando..."
            : product
              ? "Salvar alterações"
              : "Criar produto"}
        </button>
      </div>
      {showDiscard && (
        <AppDialog
          title="Descartar alterações?"
          description="As informações preenchidas não serão salvas."
          cancelLabel="Continuar editando"
          confirmLabel="Descartar"
          destructive
          onCancel={() => setShowDiscard(false)}
          onConfirm={onClose}
        />
      )}
    </div>
  )
}

function Section({
  title,
  hint,
  children,
}: {
  title: string
  hint?: string
  children: React.ReactNode
}) {
  const [showHint, setShowHint] = useState(false)
  return (
    <section style={{ marginBottom: 26 }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 7,
          marginBottom: 14,
        }}
      >
        <h2 style={{ margin: 0, color: "#fff", fontSize: 16, fontWeight: 700 }}>
          {title}
        </h2>
        {hint && (
          <div style={{ position: "relative" }}>
            <button
              type="button"
              aria-label="Ajuda sobre embalagem"
              onClick={() => setShowHint((value) => !value)}
              style={{
                width: 19,
                height: 19,
                padding: 0,
                borderRadius: "50%",
                border: `1px solid ${BORDER}`,
                background: CARD,
                color: "#94a3b8",
                fontSize: 11,
                cursor: "pointer",
              }}
            >
              ?
            </button>
            {showHint && (
              <div
                role="tooltip"
                style={{
                  position: "absolute",
                  top: 27,
                  left: -80,
                  zIndex: 10,
                  width: 230,
                  padding: 10,
                  border: `1px solid ${BORDER}`,
                  borderRadius: 10,
                  background: "#132136",
                  color: "#cbd5e1",
                  fontSize: 12,
                  lineHeight: 1.4,
                  boxShadow: "0 12px 30px rgba(0,0,0,.45)",
                }}
              >
                {hint}
              </div>
            )}
          </div>
        )}
      </div>
      {children}
    </section>
  )
}

function Field({
  label,
  value,
  onChange,
  error,
  placeholder,
  prefix,
  inputMode,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  error?: string
  placeholder?: string
  prefix?: string
  inputMode?: React.HTMLAttributes<HTMLInputElement>["inputMode"]
}) {
  return (
    <label style={labelStyle}>
      {label}
      <div style={{ position: "relative" }}>
        {prefix && (
          <span
            style={{
              position: "absolute",
              left: 14,
              top: "50%",
              transform: "translateY(-50%)",
              color: "#64748b",
              fontSize: 13,
            }}
          >
            {prefix}
          </span>
        )}
        <input
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
          inputMode={inputMode}
          style={{
            ...inputStyle,
            width: "100%",
            paddingLeft: prefix ? 40 : 14,
            borderColor: error ? "#ef4444" : BORDER,
          }}
        />
      </div>
      {error && (
        <span style={{ color: "#f87171", fontSize: 11, fontWeight: 500 }}>
          {error}
        </span>
      )}
    </label>
  )
}

function PhotoButton({
  label,
  main = false,
  onChange,
}: {
  label: string
  main?: boolean
  onChange: () => void
}) {
  return (
    <button
      type="button"
      onClick={onChange}
      style={{
        minWidth: 134,
        height: 104,
        padding: 12,
        display: "grid",
        placeItems: "center",
        gap: 5,
        borderRadius: 15,
        border: `1px dashed ${main ? PURPLE : BORDER}`,
        background: main ? "rgba(124,58,237,.1)" : CARD,
        color: main ? "#c4b5fd" : "#64748b",
        fontFamily: "'Outfit',sans-serif",
        fontSize: 11,
        fontWeight: 650,
        cursor: "pointer",
      }}
    >
      <svg
        width="24"
        height="24"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
      >
        <rect x="3" y="5" width="18" height="15" rx="2" />
        <circle cx="8.5" cy="10" r="1.5" />
        <path d="m21 15-5-5L5 20M12 5l1-2h3l1 2" />
      </svg>
      {label}
    </button>
  )
}

const labelStyle: React.CSSProperties = {
  display: "grid",
  gap: 7,
  marginBottom: 14,
  color: "#94a3b8",
  fontSize: 12,
  fontWeight: 600,
}

const inputStyle: React.CSSProperties = {
  width: "100%",
  minHeight: 46,
  padding: "12px 14px",
  border: `1px solid ${BORDER}`,
  borderRadius: 12,
  outline: "none",
  background: CARD,
  color: "#f8fafc",
  fontFamily: "'Outfit',sans-serif",
  fontSize: 14,
}
