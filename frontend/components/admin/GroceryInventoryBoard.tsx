"use client"

import { useState, useEffect } from "react"
import { Package, Plus, History, SlidersHorizontal, Pencil, Trash2 } from "lucide-react"
import { toast } from "sonner"
import { apiFetch } from "@/lib/api"

export default function GroceryInventoryBoard() {
  const [dashboard, setDashboard] = useState<any>(null)
  const [ingredients, setIngredients] = useState<any[]>([])
  const [transactions, setTransactions] = useState<any[]>([])
  const [meta, setMeta] = useState<any>({ categories: [], units: [] })
  const [lowStockOnly, setLowStockOnly] = useState(false)
  const [showAdd, setShowAdd] = useState(false)
  const [showAdjust, setShowAdjust] = useState(false)
  const [editingIng, setEditingIng] = useState<any>(null)
  const [editForm, setEditForm] = useState({
    name: "", category_id: "", unit_id: "", minimum_stock: "0", cost_per_unit: "0", expiry_date: "",
  })

  const [ingForm, setIngForm] = useState({
    name: "", category_id: "", unit_id: "", opening_stock: "0", minimum_stock: "0", cost_per_unit: "0", expiry_date: "",
  })
  const [adjForm, setAdjForm] = useState({
    ingredient_id: "", transaction_type: "adjustment", quantity_change: "", notes: "",
  })

  const loadAll = async () => {
    try {
      const [dash, ings, txs, m] = await Promise.all([
        apiFetch("/api/admin/inventory/dashboard"),
        apiFetch(`/api/admin/inventory/ingredients?low_stock_only=${lowStockOnly}`),
        apiFetch("/api/admin/inventory/transactions?limit=50"),
        apiFetch("/api/admin/inventory/meta"),
      ])
      setDashboard(dash)
      setIngredients(ings)
      setTransactions(txs)
      setMeta(m)
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  useEffect(() => { loadAll() }, [lowStockOnly])

  const handleAddIngredient = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/inventory/ingredients", {
        method: "POST",
        body: JSON.stringify({
          ...ingForm,
          category_id: Number(ingForm.category_id),
          unit_id: Number(ingForm.unit_id),
          opening_stock: Number(ingForm.opening_stock),
          minimum_stock: Number(ingForm.minimum_stock),
          cost_per_unit: Number(ingForm.cost_per_unit),
          expiry_date: ingForm.expiry_date || null,
        }),
      })
      toast.success("Ingredient added to grocery store")
      setShowAdd(false)
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const handleAdjust = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/inventory/adjust", {
        method: "POST",
        body: JSON.stringify({
          ingredient_id: Number(adjForm.ingredient_id),
          transaction_type: adjForm.transaction_type,
          quantity_change: Number(adjForm.quantity_change),
          notes: adjForm.notes,
        }),
      })
      toast.success("Stock updated & transaction logged")
      setShowAdjust(false)
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const openEdit = (i: any) => {
    setEditingIng(i)
    setEditForm({
      name: i.name,
      category_id: String(i.category_id),
      unit_id: String(i.unit_id),
      minimum_stock: String(i.minimum_stock),
      cost_per_unit: String(i.cost_per_unit),
      expiry_date: i.expiry_date || "",
    })
  }

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editingIng) return
    try {
      await apiFetch(`/api/admin/inventory/ingredients/${editingIng.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          name: editForm.name,
          category_id: Number(editForm.category_id),
          unit_id: Number(editForm.unit_id),
          minimum_stock: Number(editForm.minimum_stock),
          cost_per_unit: Number(editForm.cost_per_unit),
          expiry_date: editForm.expiry_date || null,
        }),
      })
      toast.success("Ingredient updated")
      setEditingIng(null)
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const handleDeleteIng = async (i: any) => {
    if (!confirm(`Delete ingredient "${i.name}"?`)) return
    try {
      await apiFetch(`/api/admin/inventory/ingredients/${i.id}`, { method: "DELETE" })
      toast.success("Ingredient deleted")
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">Smart Grocery &amp; Kitchen Inventory</h1>
          <p className="text-xs text-slate-500 mt-1">Real-time ingredient stock, low-stock alerts, expiry tracking, wastage &amp; consumption ledger.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setShowAdjust(!showAdjust)} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 text-xs font-semibold">
            <SlidersHorizontal className="w-3.5 h-3.5" /> Adjust / Wastage
          </button>
          <button onClick={() => setShowAdd(!showAdd)} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-700 text-white text-xs font-semibold">
            <Plus className="w-4 h-4" /> Add Ingredient
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Total Stock Value</p>
          <p className="text-lg font-bold text-slate-900 mt-1">₹{(dashboard?.total_stock_value || 0).toLocaleString()}</p>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Low-Stock Alerts</p>
          <p className="text-lg font-bold text-rose-700 mt-1">{dashboard?.low_stock_count || 0} items</p>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Today&apos;s Consumption</p>
          <p className="text-lg font-bold text-amber-800 mt-1">₹{(dashboard?.today_consumption_value || 0).toLocaleString()}</p>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Monthly Consumption</p>
          <p className="text-lg font-bold text-slate-900 mt-1">₹{(dashboard?.monthly_consumption_value || 0).toLocaleString()}</p>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Monthly Wastage</p>
          <p className="text-lg font-bold text-rose-600 mt-1">₹{(dashboard?.monthly_wastage_value || 0).toLocaleString()}</p>
        </div>
      </div>

      {showAdd && (
        <form onSubmit={handleAddIngredient} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs">
          <input required placeholder="Ingredient Name *" value={ingForm.name} onChange={(e) => setIngForm({ ...ingForm, name: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <select required value={ingForm.category_id} onChange={(e) => setIngForm({ ...ingForm, category_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Category *</option>
            {meta.categories?.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <select required value={ingForm.unit_id} onChange={(e) => setIngForm({ ...ingForm, unit_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Unit *</option>
            {meta.units?.map((u: any) => <option key={u.id} value={u.id}>{u.name} ({u.symbol})</option>)}
          </select>
          <input type="number" step="0.01" placeholder="Opening Stock" value={ingForm.opening_stock} onChange={(e) => setIngForm({ ...ingForm, opening_stock: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input type="number" step="0.01" placeholder="Min Stock Alert" value={ingForm.minimum_stock} onChange={(e) => setIngForm({ ...ingForm, minimum_stock: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input type="number" step="0.01" placeholder="Cost / Unit (₹)" value={ingForm.cost_per_unit} onChange={(e) => setIngForm({ ...ingForm, cost_per_unit: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input type="date" value={ingForm.expiry_date} onChange={(e) => setIngForm({ ...ingForm, expiry_date: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Save Ingredient</button>
        </form>
      )}

      {showAdjust && (
        <form onSubmit={handleAdjust} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs">
          <select required value={adjForm.ingredient_id} onChange={(e) => setAdjForm({ ...adjForm, ingredient_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Select Ingredient *</option>
            {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name} ({i.current_stock} {i.unit_symbol})</option>)}
          </select>
          <select value={adjForm.transaction_type} onChange={(e) => setAdjForm({ ...adjForm, transaction_type: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="adjustment">Stock Adjustment (+/-)</option>
            <option value="wastage">Record Wastage (-)</option>
          </select>
          <input required type="number" step="0.01" placeholder="Quantity" value={adjForm.quantity_change} onChange={(e) => setAdjForm({ ...adjForm, quantity_change: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input required placeholder="Reason / Notes" value={adjForm.notes} onChange={(e) => setAdjForm({ ...adjForm, notes: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <div className="sm:col-span-4 flex justify-end">
            <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Post Stock Adjustment</button>
          </div>
        </form>
      )}

      {/* Ingredients Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200/80 flex items-center justify-between">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Package className="w-4 h-4 text-amber-700" /> Ingredient Stock Register
          </h2>
          <label className="flex items-center gap-2 text-xs font-semibold text-slate-600">
            <input type="checkbox" checked={lowStockOnly} onChange={(e) => setLowStockOnly(e.target.checked)} />
            Low-Stock Only
          </label>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-left text-slate-500">
                <th className="p-3">Ingredient</th>
                <th className="p-3">Category</th>
                <th className="p-3 text-right">Available</th>
                <th className="p-3 text-right">Min Level</th>
                <th className="p-3 text-right">Stock Value</th>
                <th className="p-3">Expiry</th>
                <th className="p-3">Status</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {ingredients.map((i) => (
                <tr key={i.id} className="hover:bg-slate-50">
                  <td className="p-3 font-bold text-slate-900">{i.name}</td>
                  <td className="p-3 text-slate-600">{i.category_name}</td>
                  <td className="p-3 text-right font-bold">{i.current_stock} {i.unit_symbol}</td>
                  <td className="p-3 text-right text-slate-500">{i.minimum_stock} {i.unit_symbol}</td>
                  <td className="p-3 text-right font-semibold">₹{i.stock_value.toLocaleString()}</td>
                  <td className="p-3 text-slate-500">{i.expiry_date || "—"}</td>
                  <td className="p-3">
                    {i.is_low_stock ? (
                      <span className="px-2 py-0.5 rounded-full bg-rose-50 text-rose-700 text-[10px] font-bold uppercase">Low Stock</span>
                    ) : (
                      <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 text-[10px] font-bold uppercase">Healthy</span>
                    )}
                  </td>
                  <td className="p-3 text-right space-x-1.5">
                    <button onClick={() => openEdit(i)} title="Edit Ingredient" className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-100 text-slate-600">
                      <Pencil className="w-3.5 h-3.5 inline" />
                    </button>
                    <button onClick={() => handleDeleteIng(i)} title="Delete Ingredient" className="p-1.5 rounded-lg border border-rose-200 hover:bg-rose-50 text-rose-600">
                      <Trash2 className="w-3.5 h-3.5 inline" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Edit Ingredient Modal */}
      {editingIng && (
        <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
          <form onSubmit={handleSaveEdit} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl text-xs">
            <div className="flex justify-between items-center border-b pb-3">
              <h3 className="font-bold text-slate-900 text-sm">Edit Ingredient — {editingIng.name}</h3>
              <button type="button" onClick={() => setEditingIng(null)} className="text-slate-500">Close</button>
            </div>
            <div className="space-y-3">
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Ingredient Name</label>
                <input required value={editForm.name} onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-semibold text-slate-600 mb-1">Category</label>
                  <select value={editForm.category_id} onChange={(e) => setEditForm({ ...editForm, category_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg bg-white">
                    {meta.categories?.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-600 mb-1">Unit</label>
                  <select value={editForm.unit_id} onChange={(e) => setEditForm({ ...editForm, unit_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg bg-white">
                    {meta.units?.map((u: any) => <option key={u.id} value={u.id}>{u.name} ({u.symbol})</option>)}
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-semibold text-slate-600 mb-1">Minimum Stock Alert</label>
                  <input type="number" step="0.01" value={editForm.minimum_stock} onChange={(e) => setEditForm({ ...editForm, minimum_stock: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-600 mb-1">Cost / Unit (₹)</label>
                  <input type="number" step="0.01" value={editForm.cost_per_unit} onChange={(e) => setEditForm({ ...editForm, cost_per_unit: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
                </div>
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Expiry Date</label>
                <input type="date" value={editForm.expiry_date} onChange={(e) => setEditForm({ ...editForm, expiry_date: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditingIng(null)} className="px-4 py-2 rounded-lg border">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Save Changes</button>
            </div>
          </form>
        </div>
      )}

      {/* Transaction Audit History */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200/80">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <History className="w-4 h-4 text-amber-700" /> Automated &amp; Manual Stock Transaction Ledger
          </h2>
        </div>
        <div className="overflow-x-auto max-h-80">
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-left text-slate-500">
                <th className="p-3">Ingredient</th>
                <th className="p-3">Type</th>
                <th className="p-3 text-right">Change</th>
                <th className="p-3 text-right">New Balance</th>
                <th className="p-3">Notes</th>
                <th className="p-3">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {transactions.map((t) => (
                <tr key={t.id}>
                  <td className="p-3 font-semibold text-slate-900">{t.ingredient_name}</td>
                  <td className="p-3 uppercase text-[10px] font-bold">{t.transaction_type}</td>
                  <td className={`p-3 text-right font-bold ${t.quantity_change < 0 ? "text-rose-600" : "text-emerald-700"}`}>
                    {t.quantity_change > 0 ? `+${t.quantity_change}` : t.quantity_change} {t.unit_symbol}
                  </td>
                  <td className="p-3 text-right">{t.new_stock} {t.unit_symbol}</td>
                  <td className="p-3 text-slate-600">{t.notes}</td>
                  <td className="p-3 text-slate-400 font-mono text-[11px]">{t.created_at ? new Date(t.created_at).toLocaleString() : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
