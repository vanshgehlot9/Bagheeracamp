"use client"

import { useState, useEffect } from "react"
import { Bed, Plus, Search, Download, CheckCircle, LogIn, LogOut, XCircle, Trash2 } from "lucide-react"
import { toast } from "sonner"
import { apiFetch, apiUrl } from "@/lib/api"

export default function ReservationsBoard() {
  const [reservations, setReservations] = useState<any[]>([])
  const [rooms, setRooms] = useState<any[]>([])
  const [categories, setCategories] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState("")
  const [statusFilter, setStatusFilter] = useState("all")
  const [showCreate, setShowCreate] = useState(false)
  const [showAddRoom, setShowAddRoom] = useState(false)
  const [roomForm, setRoomForm] = useState({ room_number: "", category_id: "", floor_or_zone: "Camp Ground", price_per_night: "" })

  const [form, setForm] = useState({
    guest_name: "",
    mobile: "",
    email: "",
    room_id: "",
    check_in_date: new Date().toISOString().split("T")[0],
    check_out_date: new Date(Date.now() + 86400000).toISOString().split("T")[0],
    adults: 2,
    children: 0,
    price_per_night: "",
    paid_amount: "0",
    booking_source: "direct",
    special_requests: "",
    send_whatsapp: true,
  })

  const loadData = async () => {
    setLoading(true)
    try {
      const [resList, roomList, catList] = await Promise.all([
        apiFetch(`/api/admin/reservations?status=${statusFilter}&search=${encodeURIComponent(search)}`),
        apiFetch("/api/admin/rooms"),
        apiFetch("/api/admin/room-categories"),
      ])
      setReservations(resList)
      setRooms(roomList)
      setCategories(catList)
    } catch (err: any) {
      toast.error(err.message)
    }
    setLoading(false)
  }

  useEffect(() => {
    loadData()
  }, [statusFilter])

  const handleRoomSelect = (roomId: string) => {
    const rm = rooms.find((r) => String(r.id) === roomId)
    setForm({
      ...form,
      room_id: roomId,
      price_per_night: rm ? String(rm.price_per_night) : form.price_per_night,
    })
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/reservations", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          room_id: Number(form.room_id),
          adults: Number(form.adults),
          children: Number(form.children),
          price_per_night: form.price_per_night ? Number(form.price_per_night) : null,
          paid_amount: Number(form.paid_amount || 0),
        }),
      })
      toast.success("Reservation created successfully")
      setShowCreate(false)
      loadData()
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const updateStatus = async (id: number, status: string) => {
    try {
      await apiFetch(`/api/admin/reservations/${id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      })
      toast.success(`Reservation updated to ${status}`)
      loadData()
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this reservation permanently?")) return
    try {
      await apiFetch(`/api/admin/reservations/${id}`, { method: "DELETE" })
      toast.success("Reservation deleted")
      loadData()
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const handleRoomStatus = async (roomId: number, status: string) => {
    try {
      await apiFetch(`/api/admin/rooms/${roomId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      })
      toast.success("Room status updated")
      loadData()
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const handleAddRoom = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/rooms", {
        method: "POST",
        body: JSON.stringify({
          ...roomForm,
          category_id: Number(roomForm.category_id),
          price_per_night: Number(roomForm.price_per_night),
        }),
      })
      toast.success("Room added")
      setShowAddRoom(false)
      setRoomForm({ room_number: "", category_id: "", floor_or_zone: "Camp Ground", price_per_night: "" })
      loadData()
    } catch (err: any) { toast.error(err.message) }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">Reservations &amp; Room Inventory</h1>
          <p className="text-xs text-slate-500 mt-1">Manage tents, cottages, villas, check-ins, check-outs &amp; booking sources.</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowAddRoom(!showAddRoom)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
          >
            <Plus className="w-3.5 h-3.5" /> Add Room
          </button>
          <a
            href={apiUrl("/api/admin/reservations/export")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </a>
          <button
            onClick={() => setShowCreate(!showCreate)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-700 hover:bg-amber-800 text-white text-xs font-semibold shadow-sm"
          >
            <Plus className="w-4 h-4" />
            New Reservation
          </button>
        </div>
      </div>

      {showAddRoom && (
        <form onSubmit={handleAddRoom} className="bg-white p-5 rounded-2xl border border-amber-200 shadow-sm grid grid-cols-1 sm:grid-cols-5 gap-3 text-xs">
          <input required placeholder="Room / Tent # (e.g. T-101) *" value={roomForm.room_number} onChange={(e) => setRoomForm({ ...roomForm, room_number: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <select required value={roomForm.category_id} onChange={(e) => setRoomForm({ ...roomForm, category_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Category *</option>
            {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <input placeholder="Zone / Floor" value={roomForm.floor_or_zone} onChange={(e) => setRoomForm({ ...roomForm, floor_or_zone: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input required type="number" placeholder="Price / Night (₹) *" value={roomForm.price_per_night} onChange={(e) => setRoomForm({ ...roomForm, price_per_night: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Save Room</button>
        </form>
      )}

      {/* Room Inventory Strip */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm">
        <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">Camp Accommodation Status ({rooms.length} Units)</h2>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
          {rooms.map((r) => (
            <div
              key={r.id}
              className={`p-3 rounded-xl border text-xs ${
                r.status === "occupied"
                  ? "bg-amber-50 border-amber-200"
                  : r.status === "cleaning"
                  ? "bg-blue-50 border-blue-200"
                  : r.status === "maintenance"
                  ? "bg-rose-50 border-rose-200"
                  : "bg-emerald-50 border-emerald-200"
              }`}
            >
              <div className="flex items-center justify-between font-bold text-slate-900">
                <span>{r.room_number}</span>
                <span className="text-[10px] uppercase">{r.status}</span>
              </div>
              <p className="text-[11px] text-slate-600 truncate mt-0.5">{r.category_name}</p>
              <div className="mt-2 flex items-center justify-between">
                <span className="font-semibold text-slate-700">₹{r.price_per_night}</span>
                <select
                  value={r.status}
                  onChange={(e) => handleRoomStatus(r.id, e.target.value)}
                  className="text-[10px] bg-white border border-slate-200 rounded px-1 py-0.5"
                >
                  <option value="available">Available</option>
                  <option value="occupied">Occupied</option>
                  <option value="cleaning">Cleaning</option>
                  <option value="maintenance">Maintenance</option>
                </select>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Create Reservation Modal/Panel */}
      {showCreate && (
        <form onSubmit={handleCreate} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm space-y-4">
          <h2 className="text-sm font-bold text-slate-900">Create New Reservation</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Guest Full Name *</label>
              <input required value={form.guest_name} onChange={(e) => setForm({ ...form, guest_name: e.target.value })} className="w-full px-3 py-2 border border-slate-200 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Mobile (WhatsApp) *</label>
              <input required value={form.mobile} onChange={(e) => setForm({ ...form, mobile: e.target.value })} className="w-full px-3 py-2 border border-slate-200 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Room / Tent *</label>
              <select required value={form.room_id} onChange={(e) => handleRoomSelect(e.target.value)} className="w-full px-3 py-2 border border-slate-200 rounded-lg bg-white">
                <option value="">Select Room</option>
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>{r.room_number} — {r.category_name} (₹{r.price_per_night}/night)</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Check-In Date *</label>
              <input type="date" required value={form.check_in_date} onChange={(e) => setForm({ ...form, check_in_date: e.target.value })} className="w-full px-3 py-2 border border-slate-200 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Check-Out Date *</label>
              <input type="date" required value={form.check_out_date} onChange={(e) => setForm({ ...form, check_out_date: e.target.value })} className="w-full px-3 py-2 border border-slate-200 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Rate / Night (₹)</label>
              <input type="number" required value={form.price_per_night} onChange={(e) => setForm({ ...form, price_per_night: e.target.value })} className="w-full px-3 py-2 border border-slate-200 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Advance Paid (₹)</label>
              <input type="number" value={form.paid_amount} onChange={(e) => setForm({ ...form, paid_amount: e.target.value })} className="w-full px-3 py-2 border border-slate-200 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Booking Source</label>
              <select value={form.booking_source} onChange={(e) => setForm({ ...form, booking_source: e.target.value })} className="w-full px-3 py-2 border border-slate-200 rounded-lg bg-white">
                <option value="direct">Direct Walk-In / Call</option>
                <option value="website">Website</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="ota">OTA (Booking/MMT)</option>
                <option value="agent">Travel Agent</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Special Requests</label>
              <input value={form.special_requests} onChange={(e) => setForm({ ...form, special_requests: e.target.value })} className="w-full px-3 py-2 border border-slate-200 rounded-lg" />
            </div>
          </div>
          <div className="flex items-center justify-between pt-2">
            <label className="flex items-center gap-2 text-xs text-slate-600">
              <input type="checkbox" checked={form.send_whatsapp} onChange={(e) => setForm({ ...form, send_whatsapp: e.target.checked })} />
              Send automated WhatsApp confirmation
            </label>
            <div className="flex gap-2">
              <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 rounded-lg border border-slate-200 text-xs font-semibold">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white text-xs font-semibold">Confirm Booking</button>
            </div>
          </div>
        </form>
      )}

      {/* Search & Filter */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row gap-3 justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            placeholder="Search guest, booking code, room or mobile..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadData()}
            className="w-full pl-9 pr-3 py-2 text-xs border border-slate-200 rounded-lg"
          />
        </div>
        <div className="flex gap-2">
          {["all", "confirmed", "checked_in", "checked_out", "cancelled"].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold capitalize ${
                statusFilter === st ? "bg-amber-700 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {st.replace("_", " ")}
            </button>
          ))}
        </div>
      </div>

      {/* Reservations Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200 text-slate-500 text-left">
              <th className="p-3.5 font-semibold">Code</th>
              <th className="p-3.5 font-semibold">Guest</th>
              <th className="p-3.5 font-semibold">Room</th>
              <th className="p-3.5 font-semibold">Dates</th>
              <th className="p-3.5 font-semibold">Amount</th>
              <th className="p-3.5 font-semibold">Status</th>
              <th className="p-3.5 font-semibold text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr><td colSpan={7} className="p-8 text-center text-slate-400">Loading reservations...</td></tr>
            ) : reservations.length === 0 ? (
              <tr><td colSpan={7} className="p-8 text-center text-slate-400">No reservations found.</td></tr>
            ) : (
              reservations.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70">
                  <td className="p-3.5 font-mono font-bold text-slate-800">{r.booking_code}</td>
                  <td className="p-3.5">
                    <p className="font-semibold text-slate-900">{r.guest_name}</p>
                    <p className="text-[11px] text-slate-500">{r.mobile} · {r.booking_source}</p>
                  </td>
                  <td className="p-3.5">
                    <span className="px-2 py-0.5 rounded-full bg-amber-50 text-amber-900 border border-amber-200 font-semibold">
                      {r.room_number}
                    </span>
                  </td>
                  <td className="p-3.5 text-slate-600">
                    {r.check_in_date} → {r.check_out_date} ({r.total_nights}N)
                  </td>
                  <td className="p-3.5">
                    <p className="font-bold text-slate-900">₹{r.total_amount.toLocaleString()}</p>
                    <span className={`text-[10px] font-bold uppercase ${r.payment_status === "paid" ? "text-emerald-700" : "text-rose-600"}`}>
                      {r.payment_status}
                    </span>
                  </td>
                  <td className="p-3.5">
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                      r.status === "checked_in" ? "bg-emerald-50 text-emerald-700" :
                      r.status === "confirmed" ? "bg-amber-50 text-amber-800" :
                      r.status === "cancelled" ? "bg-rose-50 text-rose-700" : "bg-slate-100 text-slate-700"
                    }`}>
                      {r.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="p-3.5 text-right space-x-1">
                    {r.status === "confirmed" && (
                      <button onClick={() => updateStatus(r.id, "checked_in")} title="Check In" className="px-2 py-1 rounded bg-emerald-600 text-white text-[11px] font-semibold">
                        Check-In
                      </button>
                    )}
                    {r.status === "checked_in" && (
                      <button onClick={() => updateStatus(r.id, "checked_out")} title="Check Out" className="px-2 py-1 rounded bg-slate-800 text-white text-[11px] font-semibold">
                        Check-Out
                      </button>
                    )}
                    {r.status === "confirmed" && (
                      <button onClick={() => updateStatus(r.id, "cancelled")} title="Cancel" className="px-2 py-1 rounded bg-rose-50 text-rose-700 border border-rose-200 text-[11px] font-semibold">
                        Cancel
                      </button>
                    )}
                    <button onClick={() => handleDelete(r.id)} className="p-1 text-slate-400 hover:text-rose-600">
                      <Trash2 className="w-3.5 h-3.5 inline" />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
