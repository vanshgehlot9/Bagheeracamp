"use client"

import { useState, useEffect } from "react"
import { UtensilsCrossed, Plus, ChefHat, CheckCircle2, XCircle, Trash2, Sparkles } from "lucide-react"
import { toast } from "sonner"
import { apiFetch } from "@/lib/api"

export default function KitchenRecipesBoard() {
  const [subTab, setSubTab] = useState<"orders" | "recipes">("orders")
  const [orders, setOrders] = useState<any[]>([])
  const [menu, setMenu] = useState<any[]>([])
  const [ingredients, setIngredients] = useState<any[]>([])
  const [units, setUnits] = useState<any[]>([])
  const [bookedRooms, setBookedRooms] = useState<any[]>([])

  // New Order Form
  const [showNewOrder, setShowNewOrder] = useState(false)
  const [orderForm, setOrderForm] = useState({
    guest_name: "", room_number: "", guest_type: "in_house", confirm_immediately: true,
    items: [{ menu_item_id: "", quantity: 1 }],
  })

  // New/Edit Recipe Form
  const [showNewDish, setShowNewDish] = useState(false)
  const [dishForm, setDishForm] = useState({
    name: "", category: "Main Course", dish_type: "veg", price: "", description: "",
    ingredients: [{ ingredient_id: "", quantity: "", unit_id: "" }],
  })

  const loadAll = async () => {
    try {
      const [ordList, menuList, ingList, meta, resList] = await Promise.all([
        apiFetch("/api/admin/food-orders"),
        apiFetch("/api/admin/menu"),
        apiFetch("/api/admin/inventory/ingredients"),
        apiFetch("/api/admin/inventory/meta"),
        apiFetch("/api/admin/reservations").catch(() => []),
      ])
      setOrders(ordList)
      setMenu(menuList)
      setIngredients(ingList)
      setUnits(meta.units || [])
      setBookedRooms(
        (resList || []).filter((r: any) => r.status === "checked_in" || r.status === "confirmed")
      )
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  useEffect(() => { loadAll() }, [])

  const handlePlaceOrder = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const validItems = orderForm.items
        .filter((i) => i.menu_item_id && i.quantity > 0)
        .map((i) => ({ menu_item_id: Number(i.menu_item_id), quantity: Number(i.quantity) }))
      const res = await apiFetch("/api/admin/food-orders", {
        method: "POST",
        body: JSON.stringify({ ...orderForm, items: validItems }),
      })
      toast.success(
        res.inventory_deducted
          ? `Order ${res.order_number} confirmed! ${res.ingredients_deducted_count} ingredients auto-deducted from grocery stock.`
          : `Order ${res.order_number} created as pending.`
      )
      setShowNewOrder(false)
      setOrderForm({ guest_name: "", room_number: "", guest_type: "in_house", confirm_immediately: true, items: [{ menu_item_id: "", quantity: 1 }] })
      loadAll()
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const updateOrderStatus = async (orderId: number, status: string) => {
    try {
      const res = await apiFetch(`/api/admin/food-orders/${orderId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      })
      toast.success(res.message)
      loadAll()
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const handleSaveDish = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const cleanIngs = dishForm.ingredients
        .filter((i) => i.ingredient_id && i.quantity && i.unit_id)
        .map((i) => ({ ingredient_id: Number(i.ingredient_id), quantity: Number(i.quantity), unit_id: Number(i.unit_id) }))

      await apiFetch("/api/admin/menu", {
        method: "POST",
        body: JSON.stringify({
          name: dishForm.name,
          category: dishForm.category,
          dish_type: dishForm.dish_type,
          price: Number(dishForm.price),
          description: dishForm.description,
          ingredients: cleanIngs,
        }),
      })
      toast.success("Dish & Recipe saved!")
      setShowNewDish(false)
      setDishForm({ name: "", category: "Main Course", dish_type: "veg", price: "", description: "", ingredients: [{ ingredient_id: "", quantity: "", unit_id: "" }] })
      loadAll()
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const handleDeleteDish = async (id: number) => {
    if (!confirm("Delete this menu item & recipe?")) return
    try {
      await apiFetch(`/api/admin/menu/${id}`, { method: "DELETE" })
      toast.success("Dish deleted")
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">Kitchen Orders &amp; Recipe Management</h1>
          <p className="text-xs text-slate-500 mt-1">
            Confirming an order automatically deducts recipe ingredients from grocery stock; cancelling reverses stock atomically.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setSubTab("orders")}
            className={`px-3.5 py-2 rounded-lg text-xs font-semibold ${subTab === "orders" ? "bg-amber-700 text-white" : "bg-slate-100 text-slate-700"}`}
          >
            Kitchen Orders ({orders.length})
          </button>
          <button
            onClick={() => setSubTab("recipes")}
            className={`px-3.5 py-2 rounded-lg text-xs font-semibold ${subTab === "recipes" ? "bg-amber-700 text-white" : "bg-slate-100 text-slate-700"}`}
          >
            Menu &amp; Recipes ({menu.length})
          </button>
        </div>
      </div>

      {subTab === "orders" ? (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button onClick={() => setShowNewOrder(!showNewOrder)} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-700 text-white text-xs font-semibold shadow-sm">
              <Plus className="w-4 h-4" /> Place Kitchen Order
            </button>
          </div>

          {showNewOrder && (
            <form onSubmit={handlePlaceOrder} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm space-y-4 text-xs">
              <h3 className="font-bold text-slate-900 text-sm">New Kitchen Order (Auto-Deducts Recipe Stock on Confirm)</h3>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <select
                  value={orderForm.guest_type}
                  onChange={(e) => setOrderForm({ ...orderForm, guest_type: e.target.value, room_number: "", guest_name: "" })}
                  className="px-3 py-2 border rounded-lg bg-white"
                >
                  <option value="in_house">In-House Guest (Post to Folio)</option>
                  <option value="restaurant_visitor">Walk-In Restaurant Visitor</option>
                </select>
                {orderForm.guest_type === "in_house" ? (
                  <>
                    <select
                      required
                      value={orderForm.room_number}
                      onChange={(e) => {
                        const rnum = e.target.value
                        const match = bookedRooms.find((r) => r.room_number === rnum)
                        setOrderForm({
                          ...orderForm,
                          room_number: rnum,
                          guest_name: match ? match.guest_name : "",
                        })
                      }}
                      className="px-3 py-2 border rounded-lg bg-white"
                    >
                      <option value="">Select Booked Room *</option>
                      {bookedRooms.map((r) => (
                        <option key={r.id} value={r.room_number}>
                          {r.room_number} — {r.guest_name} ({r.status.replace("_", " ")})
                        </option>
                      ))}
                    </select>
                    <input
                      required
                      placeholder="Guest Name (auto-filled)"
                      value={orderForm.guest_name}
                      onChange={(e) => setOrderForm({ ...orderForm, guest_name: e.target.value })}
                      className="px-3 py-2 border rounded-lg bg-slate-50"
                    />
                  </>
                ) : (
                  <input
                    required
                    placeholder="Walk-In Guest Name *"
                    value={orderForm.guest_name}
                    onChange={(e) => setOrderForm({ ...orderForm, guest_name: e.target.value })}
                    className="sm:col-span-2 px-3 py-2 border rounded-lg"
                  />
                )}
              </div>
              <div className="space-y-2">
                <label className="font-semibold text-slate-600 block">Ordered Dishes</label>
                {orderForm.items.map((it, idx) => (
                  <div key={idx} className="flex gap-2">
                    <select
                      required
                      value={it.menu_item_id}
                      onChange={(e) => {
                        const copy = [...orderForm.items]
                        copy[idx].menu_item_id = e.target.value
                        setOrderForm({ ...orderForm, items: copy })
                      }}
                      className="flex-1 px-3 py-2 border rounded-lg bg-white"
                    >
                      <option value="">Select Dish...</option>
                      {menu.map((m) => (
                        <option key={m.id} value={m.id}>{m.name} (₹{m.price})</option>
                      ))}
                    </select>
                    <input
                      type="number"
                      min={1}
                      value={it.quantity}
                      onChange={(e) => {
                        const copy = [...orderForm.items]
                        copy[idx].quantity = Number(e.target.value)
                        setOrderForm({ ...orderForm, items: copy })
                      }}
                      className="w-24 px-3 py-2 border rounded-lg"
                    />
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => setOrderForm({ ...orderForm, items: [...orderForm.items, { menu_item_id: "", quantity: 1 }] })}
                  className="text-amber-700 font-semibold"
                >
                  + Add Another Dish
                </button>
              </div>
              <div className="flex items-center justify-between pt-2">
                <label className="flex items-center gap-2 font-medium text-slate-700">
                  <input type="checkbox" checked={orderForm.confirm_immediately} onChange={(e) => setOrderForm({ ...orderForm, confirm_immediately: e.target.checked })} />
                  Confirm immediately &amp; deduct grocery inventory
                </label>
                <div className="flex gap-2">
                  <button type="button" onClick={() => setShowNewOrder(false)} className="px-4 py-2 rounded-lg border">Cancel</button>
                  <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Submit Order</button>
                </div>
              </div>
            </form>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {orders.map((o) => (
              <div key={o.id} className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
                <div className="flex justify-between items-start">
                  <div>
                    <span className="font-mono text-[11px] font-bold text-slate-500">{o.order_number}</span>
                    <h3 className="font-bold text-slate-900 text-sm">{o.guest_name}</h3>
                    <span className="inline-block mt-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-900 border border-amber-200">
                      {o.room_number}
                    </span>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold text-slate-900">₹{o.total_price}</p>
                    <span className={`inline-block mt-1 px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                      o.status === "cancelled" ? "bg-rose-50 text-rose-700" :
                      o.status === "delivered" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800"
                    }`}>
                      {o.status}
                    </span>
                  </div>
                </div>

                <ul className="border-y border-slate-100 py-2 space-y-1 text-xs text-slate-700">
                  {o.items?.map((it: any) => (
                    <li key={it.id} className="flex justify-between">
                      <span>{it.item_name} × {it.quantity}</span>
                      <span className="font-semibold">₹{it.subtotal}</span>
                    </li>
                  ))}
                </ul>

                <div className="flex items-center justify-between text-[11px]">
                  <span className={`font-semibold ${o.inventory_deducted ? "text-emerald-700" : "text-slate-400"}`}>
                    {o.inventory_deducted ? "✓ Stock Deducted" : "Stock Not Deducted"}
                  </span>
                  <div className="flex gap-1.5">
                    {o.status === "pending" && (
                      <button onClick={() => updateOrderStatus(o.id, "confirmed")} className="px-2.5 py-1 rounded bg-amber-700 text-white font-semibold">Confirm</button>
                    )}
                    {o.status === "confirmed" && (
                      <button onClick={() => updateOrderStatus(o.id, "preparing")} className="px-2.5 py-1 rounded bg-blue-600 text-white font-semibold">Prepare</button>
                    )}
                    {o.status === "preparing" && (
                      <button onClick={() => updateOrderStatus(o.id, "delivered")} className="px-2.5 py-1 rounded bg-emerald-600 text-white font-semibold">Deliver</button>
                    )}
                    {o.status !== "cancelled" && o.status !== "delivered" && (
                      <button onClick={() => updateOrderStatus(o.id, "cancelled")} className="px-2.5 py-1 rounded bg-rose-50 text-rose-700 border border-rose-200 font-semibold">Cancel</button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button onClick={() => setShowNewDish(!showNewDish)} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-700 text-white text-xs font-semibold shadow-sm">
              <Plus className="w-4 h-4" /> Add Dish &amp; Recipe
            </button>
          </div>

          {showNewDish && (
            <form onSubmit={handleSaveDish} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm space-y-4 text-xs">
              <h3 className="font-bold text-slate-900 text-sm">Create Menu Item &amp; Recipe Ingredients</h3>
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                <input required placeholder="Dish Name *" value={dishForm.name} onChange={(e) => setDishForm({ ...dishForm, name: e.target.value })} className="px-3 py-2 border rounded-lg" />
                <input required placeholder="Category (e.g. Main Course)" value={dishForm.category} onChange={(e) => setDishForm({ ...dishForm, category: e.target.value })} className="px-3 py-2 border rounded-lg" />
                <select value={dishForm.dish_type} onChange={(e) => setDishForm({ ...dishForm, dish_type: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
                  <option value="veg">Veg</option>
                  <option value="non-veg">Non-Veg</option>
                  <option value="vegan">Vegan</option>
                  <option value="beverage">Beverage</option>
                </select>
                <input required type="number" placeholder="Menu Price (₹) *" value={dishForm.price} onChange={(e) => setDishForm({ ...dishForm, price: e.target.value })} className="px-3 py-2 border rounded-lg" />
              </div>

              <div className="space-y-2">
                <label className="font-semibold text-slate-600 block">Recipe Ingredients (Per 1 Serving)</label>
                {dishForm.ingredients.map((ri, idx) => (
                  <div key={idx} className="grid grid-cols-3 gap-2">
                    <select
                      value={ri.ingredient_id}
                      onChange={(e) => {
                        const copy = [...dishForm.ingredients]
                        copy[idx].ingredient_id = e.target.value
                        setDishForm({ ...dishForm, ingredients: copy })
                      }}
                      className="px-3 py-2 border rounded-lg bg-white"
                    >
                      <option value="">Select Ingredient</option>
                      {ingredients.map((ing) => (
                        <option key={ing.id} value={ing.id}>{ing.name} ({ing.unit_symbol})</option>
                      ))}
                    </select>
                    <input
                      type="number"
                      step="0.01"
                      placeholder="Quantity"
                      value={ri.quantity}
                      onChange={(e) => {
                        const copy = [...dishForm.ingredients]
                        copy[idx].quantity = e.target.value
                        setDishForm({ ...dishForm, ingredients: copy })
                      }}
                      className="px-3 py-2 border rounded-lg"
                    />
                    <select
                      value={ri.unit_id}
                      onChange={(e) => {
                        const copy = [...dishForm.ingredients]
                        copy[idx].unit_id = e.target.value
                        setDishForm({ ...dishForm, ingredients: copy })
                      }}
                      className="px-3 py-2 border rounded-lg bg-white"
                    >
                      <option value="">Unit</option>
                      {units.map((u) => (
                        <option key={u.id} value={u.id}>{u.symbol}</option>
                      ))}
                    </select>
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => setDishForm({ ...dishForm, ingredients: [...dishForm.ingredients, { ingredient_id: "", quantity: "", unit_id: "" }] })}
                  className="text-amber-700 font-semibold"
                >
                  + Add Ingredient
                </button>
              </div>

              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowNewDish(false)} className="px-4 py-2 rounded-lg border">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Save Dish &amp; Recipe</button>
              </div>
            </form>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {menu.map((m) => (
              <div key={m.id} className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
                <div className="flex justify-between items-start">
                  <div>
                    <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-slate-100 text-slate-600">{m.category}</span>
                    <h3 className="font-bold text-slate-900 text-sm mt-1">{m.name}</h3>
                    <p className="text-[11px] text-slate-500 mt-0.5">{m.description}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold text-slate-900">₹{m.price}</p>
                    <p className="text-[11px] font-semibold text-emerald-700">Cost: ₹{m.estimated_cost}</p>
                  </div>
                </div>
                <div className="border-t border-slate-100 pt-2">
                  <p className="text-[11px] font-bold text-slate-500 uppercase mb-1.5 flex items-center gap-1">
                    <ChefHat className="w-3.5 h-3.5 text-amber-700" /> Recipe (1 Serving)
                  </p>
                  {m.ingredients?.length ? (
                    <div className="flex flex-wrap gap-1.5">
                      {m.ingredients.map((ri: any) => (
                        <span key={ri.id} className="px-2 py-0.5 rounded-full bg-amber-50 border border-amber-200 text-amber-900 text-[11px] font-medium">
                          {ri.ingredient_name}: {ri.quantity} {ri.unit_symbol}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="text-[11px] text-slate-400">No recipe ingredients linked</p>
                  )}
                </div>
                <div className="flex justify-end">
                  <button onClick={() => handleDeleteDish(m.id)} className="text-slate-400 hover:text-rose-600 text-xs flex items-center gap-1">
                    <Trash2 className="w-3.5 h-3.5" /> Remove
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
