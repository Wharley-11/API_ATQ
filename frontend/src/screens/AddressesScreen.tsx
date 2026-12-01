import { useState } from "react"
import ScreenHeader from "@/components/ScreenHeader"
import SettingsInput from "@/components/SettingsInput"
import ToggleRow from "@/components/ToggleRow"
import type { Address } from "@/features/settings/types"
import { BG, BORDER, CARD } from "@/lib/theme"

const INITIAL_ADDRESSES: Address[] = [
  {
    id: 1,
    label: "Casa",
    zip: "88036-001",
    street: "Rua Lauro Linhares",
    number: "123",
    complement: "Apto 302",
    neighborhood: "Trindade",
    city: "Florianópolis",
    state: "SC",
    isDefault: true,
  },
  {
    id: 2,
    label: "Universidade",
    zip: "88040-900",
    street: "Campus Universitário Reitor João David Ferreira Lima",
    number: "s/n",
    complement: "",
    neighborhood: "Trindade",
    city: "Florianópolis",
    state: "SC",
    isDefault: false,
  },
]

const EMPTY_ADDRESS: Address = {
  id: 0,
  label: "",
  zip: "",
  street: "",
  number: "",
  complement: "",
  neighborhood: "",
  city: "",
  state: "",
  isDefault: false,
}

export default function AddressesScreen({ onBack }: { onBack: () => void }) {
  const [addresses, setAddresses] = useState(INITIAL_ADDRESSES)
  const [editing, setEditing] = useState<Address | null>(null)

  const update = (field: keyof Address, value: string | boolean) => {
    setEditing((current) =>
      current ? { ...current, [field]: value } : current,
    )
  }

  const save = () => {
    if (!editing) return
    let next = editing.id
      ? addresses.map((address) =>
          address.id === editing.id ? editing : address,
        )
      : [...addresses, { ...editing, id: Date.now() }]
    if (editing.isDefault)
      next = next.map((address) => ({
        ...address,
        isDefault:
          address.id === editing.id ||
          (!editing.id && address === next[next.length - 1]),
      }))
    setAddresses(next)
    setEditing(null)
  }

  if (editing) {
    return (
      <div
        style={{
          width: "100%",
          height: "100%",
          background: BG,
          display: "flex",
          flexDirection: "column",
        }}
      >
        <ScreenHeader
          title={editing.id ? "Editar endereço" : "Adicionar endereço"}
          onBack={() => setEditing(null)}
        />
        <div
          style={{
            flex: 1,
            overflowY: "auto",
            padding: "20px 20px 120px",
            display: "grid",
            gap: 15,
          }}
        >
          <SettingsInput
            label="Nome do endereço"
            value={editing.label}
            onChange={(value) => update("label", value)}
            placeholder="Casa, trabalho..."
          />
          <SettingsInput
            label="CEP"
            value={editing.zip}
            onChange={(value) => update("zip", value)}
            inputMode="numeric"
            placeholder="00000-000"
          />
          <SettingsInput
            label="Rua"
            value={editing.street}
            onChange={(value) => update("street", value)}
          />
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1.4fr",
              gap: 12,
            }}
          >
            <SettingsInput
              label="Número"
              value={editing.number}
              onChange={(value) => update("number", value)}
            />
            <SettingsInput
              label="Complemento"
              value={editing.complement}
              onChange={(value) => update("complement", value)}
            />
          </div>
          <SettingsInput
            label="Bairro"
            value={editing.neighborhood}
            onChange={(value) => update("neighborhood", value)}
          />
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 90px",
              gap: 12,
            }}
          >
            <SettingsInput
              label="Cidade"
              value={editing.city}
              onChange={(value) => update("city", value)}
            />
            <SettingsInput
              label="Estado"
              value={editing.state}
              onChange={(value) => update("state", value)}
            />
          </div>
          <div
            style={{
              border: `1px solid ${BORDER}`,
              borderRadius: 16,
              background: CARD,
              overflow: "hidden",
            }}
          >
            <ToggleRow
              label="Definir como padrão"
              checked={editing.isDefault}
              onChange={(checked) => update("isDefault", checked)}
              isLast
            />
          </div>
          <button
            type="button"
            onClick={save}
            disabled={!editing.label || !editing.street}
            style={{
              width: "100%",
              marginTop: 6,
              padding: 15,
              border: "none",
              borderRadius: 14,
              background: "#fff",
              color: "#0d0d0d",
              fontFamily: "'Outfit',sans-serif",
              fontWeight: 700,
              cursor: "pointer",
              opacity: !editing.label || !editing.street ? 0.45 : 1,
            }}
          >
            Salvar endereço
          </button>
        </div>
      </div>
    )
  }

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        background: BG,
        display: "flex",
        flexDirection: "column",
      }}
    >
      <ScreenHeader title="Endereços salvos" onBack={onBack} />
      <div
        style={{
          flex: 1,
          overflowY: "auto",
          padding: "18px 20px 120px",
          display: "flex",
          flexDirection: "column",
          gap: 12,
        }}
      >
        {addresses.map((address) => (
          <article
            key={address.id}
            style={{
              padding: 15,
              border: `1px solid ${BORDER}`,
              borderRadius: 16,
              background: CARD,
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 10,
              }}
            >
              <h2 style={{ margin: 0, color: "#e2e8f0", fontSize: 14 }}>
                {address.label}
              </h2>
              {address.isDefault && (
                <span
                  style={{
                    padding: "3px 8px",
                    borderRadius: 99,
                    background: "#312e8155",
                    color: "#a5b4fc",
                    fontSize: 9.5,
                    fontWeight: 700,
                  }}
                >
                  Padrão
                </span>
              )}
            </div>
            <p
              style={{
                margin: "9px 0 0",
                color: "#64748b",
                fontSize: 12.5,
                lineHeight: 1.6,
              }}
            >
              {address.street}, {address.number}
              {address.complement ? ` · ${address.complement}` : ""}
              <br />
              {address.neighborhood} · {address.city}, {address.state}
              <br />
              CEP {address.zip}
            </p>
            <div style={{ display: "flex", gap: 18, marginTop: 13 }}>
              <button
                type="button"
                onClick={() => setEditing(address)}
                style={{
                  border: "none",
                  background: "none",
                  color: "#818cf8",
                  padding: 0,
                  fontFamily: "'Outfit',sans-serif",
                  fontSize: 12,
                  fontWeight: 650,
                  cursor: "pointer",
                }}
              >
                Editar
              </button>
              <button
                type="button"
                onClick={() =>
                  setAddresses((current) =>
                    current.filter((item) => item.id !== address.id),
                  )
                }
                style={{
                  border: "none",
                  background: "none",
                  color: "#f87171",
                  padding: 0,
                  fontFamily: "'Outfit',sans-serif",
                  fontSize: 12,
                  fontWeight: 650,
                  cursor: "pointer",
                }}
              >
                Excluir
              </button>
            </div>
          </article>
        ))}
        <button
          type="button"
          onClick={() => setEditing({ ...EMPTY_ADDRESS })}
          style={{
            width: "100%",
            marginTop: 6,
            padding: 14,
            border: `1px solid ${BORDER}`,
            borderRadius: 14,
            background: "transparent",
            color: "#e2e8f0",
            fontFamily: "'Outfit',sans-serif",
            fontWeight: 700,
            cursor: "pointer",
          }}
        >
          Adicionar endereço
        </button>
      </div>
    </div>
  )
}
