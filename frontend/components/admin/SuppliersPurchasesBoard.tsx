"use client"

import { useState, useEffect } from "react"
import { Truck, Plus, CheckCircle } from "lucide-react"
import { toast } from "sonner"
import { apiFetch } from "@/lib/api"

export default function SuppliersPurchasesBoard() {
  const [suppliers, setSuppliers] = useState<any[]>([])
  const [pos, setPos] = useState<any[]>([])
  const [ingredients, setIngredients] = useState<any[]>([])
  const [units, setUnits] = useState<any[]>([])
  const [departments, setDepartments] = useState<any[]>([])
  const [showAddSup, setShowAddSup] = useState(false)
  const [showAddPo, setShowAddPo] = useState(false)

  const [supForm, setSupForm] = useState({ name: "", category: "grocery", contact_person: "", mobile: "", email: "", gst_number: "" })
  const [poForm, setPoForm] = useState({
    supplier_id: "", department_id: "", invoice_number: "", purchase_date: new Date().toISOString().split("T")[0],
    items: [{ ingredient_id: "", item_name: "", quantity: "", unit_id: "", unit_price: "" }],
  })

  const loadAll = async () => {
    try {
      const [s, p, ings, invMeta, finMeta] = await Promise.all([
        apiFetch("/api/admin/suppliers"),
        apiFetch("/api/admin/purchase-orders"),
        apiFetch("/api/admin/inventory/ingredients"),
        apiFetch("/api/admin/inventory/meta"),
        apiFetch("/api/admin/finance/meta"),
      ])
      setSuppliers(s)
      setPos(p)
      setIngredients(ings)
      setUnits(invMeta.units || [])
      setDepartments(finMeta.departments || [])
    } catch (err: any) { toast.error(err.message) }
  }

  useEffect(() => { loadAll() }, [])

  const handleAddSup = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/suppliers", { method: "POST", body: JSON.stringify(supForm) })
      toast.success("Supplier added")
      setShowAddSup(false)
      setSupForm({ name: "", category: "grocery", contact_person: "", mobile: "", email: "", gst_number: "" })
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const handleAddPo = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const items = poForm.items.map((it) => ({
        ingredient_id: it.ingredient_id ? Number(it.ingredient_id) : null,
        item_name: it.item_name || (ingredients.find((x) => String(x.id) === it.ingredient_id)?.name || "Item"),
        quantity: Number(it.quantity),
        unit_id: it.unit_id ? Number(it.unit_id) : null,
        unit_price: Number(it.unit_price),
      }))
      await apiFetch("/api/admin/purchase-orders", {
        method: "POST",
        body: JSON.stringify({
          supplier_id: Number(poForm.supplier_id),
          department_id: Number(poForm.department_id),
          invoice_number: poForm.invoice_number,
          purchase_date: poForm.purchase_date,
          items,
        }),
      })
      toast.success("Purchase Order created (pending approval)")
      setShowAddPo(false)
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const handleApprovePo = async (poId: number) => {
    try {
      await apiFetch(`/api/admin/purchase-orders/${poId}/approve`, { method: "POST", body: JSON.stringify({}) })
      toast.success("Purchase Order approved! Grocery stock & departmental ledger updated.")
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">Suppliers &amp; Purchase Management</h1>
          <p className="text-xs text-slate-500 mt-1">Approving a grocery Purchase Order automatically increases ingredient stock &amp; posts the departmental ledger.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setShowAddSup(!showAddSup)} className="px-3.5 py-2 rounded-lg border border-slate-200 text-xs font-semibold">+ Add Supplier</button>
          <button onClick={() => setShowAddPo(!showAddPo)} className="px-4 py-2 rounded-lg bg-amber-700 text-white text-xs font-semibold">+ New Purchase Order</button>
        </div>
      </div>

      {showAddSup && (
        <form onSubmit={handleAddSup} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <input required placeholder="Supplier Name *" value={supForm.name} onChange={(e) => setSupForm({ ...supForm, name: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <select value={supForm.category} onChange={(e) => setSupForm({ ...supForm, category: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="grocery">Grocery &amp; Dairy</option>
            <option value="maintenance">Maintenance</option>
            <option value="housekeeping">Housekeeping</option>
            <option value="general">General</option>
          </select>
          <input required placeholder="Mobile *" value={supForm.mobile} onChange={(e) => setSupForm({ ...supForm, mobile: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input placeholder="Contact Person" value={supForm.contact_person} onChange={(e) => setSupForm({ ...supForm, contact_person: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input placeholder="GST Number" value={supForm.gst_number} onChange={(e) => setSupForm({ ...supForm, gst_number: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Save Supplier</button>
        </form>
      )}

      {showAddPo && (
        <form onSubmit={handleAddPo} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm space-y-3 text-xs">
          <h3 className="font-bold text-slate-900 text-sm">Create Purchase Order</h3>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
            <select required value={poForm.supplier_id} onChange={(e) => setPoForm({ ...poForm, supplier_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
              <option value="">Supplier *</option>
              {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <select required value={poForm.department_id} onChange={(e) => setPoForm({ ...poForm, department_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
              <option value="">Department *</option>
              {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
            <input placeholder="Invoice #" value={poForm.invoice_number} onChange={(e) => setPoForm({ ...poForm, invoice_number: e.target.value })} className="px-3 py-2 border rounded-lg" />
            <input type="date" value={poForm.purchase_date} onChange={(e) => setPoForm({ ...poForm, purchase_date: e.target.value })} className="px-3 py-2 border rounded-lg" />
          </div>
          {poForm.items.map((it, idx) => (
            <div key={idx} className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              <select
                value={it.ingredient_id}
                onChange={(e) => {
                  const copy = [...poForm.items]
                  copy[idx].ingredient_id = e.target.value
                  const ing = ingredients.find((x) => String(x.id) === e.target.value)
                  if (ing) { copy[idx].item_name = ing.name; copy[idx].unit_id = String(ing.unit_id) }
                  setPoForm({ ...poForm, items: copy })
                }}
                className="px-3 py-2 border rounded-lg bg-white"
              >
                <option value="">Link Ingredient (Optional)</option>
                {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
              </select>
              <input required type="number" step="0.01" placeholder="Qty *" value={it.quantity} onChange={(e) => { const c = [...poForm.items]; c[idx].quantity = e.target.value; setPoForm({ ...poForm, items: c }) }} className="px-3 py-2 border rounded-lg" />
              <select value={it.unit_id} onChange={(e) => { const c = [...poForm.items]; c[idx].unit_id = e.target.value; setPoForm({ ...poForm, items: c }) }} className="px-3 py-2 border rounded-lg bg-white">
                <option value="">Unit</option>
                {units.map((u) => <option key={u.id} value={u.id}>{u.symbol}</option>)}
              </select>
              <input required type="number" step="0.01" placeholder="Unit Price (₹) *" value={it.unit_price} onChange={(e) => { const c = [...poForm.items]; c[idx].unit_price = e.target.value; setPoForm({ ...poForm, items: c }) }} className="px-3 py-2 border rounded-lg" />
            </div>
          ))}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowAddPo(false)} className="px-4 py-2 rounded-lg border">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Create PO</button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm p-5 space-y-3">
          <h2 className="text-sm font-bold text-slate-900">Suppliers &amp; Payables</h2>
          <div className="divide-y divide-slate-100">
            {suppliers.map((s) => (
              <div key={s.id} className="py-3 flex justify-between items-center text-xs">
                <div>
                  <p className="font-bold text-slate-900">{s.name}</p>
                  <p className="text-[11px] text-slate-500 capitalize">{s.category} · {s.mobile}</p>
                </div>
                <div className="text-right">
                  <p className="text-[11px] text-slate-500">Payable</p>
                  <p className="font-bold text-rose-700">₹{(s.current_payable || 0).toLocaleString()}</p>
                </div>
              </div>
            ))}
            {suppliers.length === 0 && <p className="text-xs text-slate-400 py-6 text-center">No suppliers added yet.</p>}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm p-5 space-y-3">
          <h2 className="text-sm font-bold text-slate-900">Purchase Orders</h2>
          <div className="space-y-3">
            {pos.map((p) => (
              <div key={p.id} className="p-3.5 rounded-xl border border-slate-200/80 text-xs space-y-2">
                <div className="flex justify-between items-start">
                  <div>
                    <span className="font-mono font-bold text-slate-700">{p.po_number}</span>
                    <p className="font-bold text-slate-900">{p.supplier_name}</p>
                    <p className="text-[11px] text-slate-500">{p.department_name} · {p.purchase_date}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-bold text-slate-900">₹{p.total_amount.toLocaleString()}</p>
                    <span className={`inline-block mt-1 px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                      p.approval_status === "approved" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800"
                    }`}>{p.approval_status}</span>
                  </div>
                </div>
                {p.approval_status === "pending" && (
                  <button onClick={() => handleApprovePo(p.id)} className="w-full py-1.5 rounded-lg bg-emerald-600 text-white font-semibold flex items-center justify-center gap-1">
                    <CheckCircle className="w-3.5 h-3.5" /> Approve PO (Post Stock &amp; Ledger)
                  </button>
                )}
              </div>
            ))}
            {pos.length === 0 && <p className="text-xs text-slate-400 py-6 text-center">No purchase orders yet.</p>}
          </div>
        </div>
      </div>
    </div>
  )
}
