"use client"

import { useState, useEffect } from "react"
import { BellRing, Compass, Plus } from "lucide-react"
import { toast } from "sonner"
import { apiFetch } from "@/lib/api"

export default function ServicesSafarisBoard() {
  const [services, setServices] = useState<any[]>([])
  const [safaris, setSafaris] = useState<any[]>([])
  const [activities, setActivities] = useState<any[]>([])
  const [svcForm, setSvcForm] = useState({ room_number: "", guest_name: "", category: "Housekeeping", item: "", notes: "" })
  const [safForm, setSafForm] = useState({ activity_id: "", guest_name: "", mobile: "", room_number: "", booking_date: new Date().toISOString().split("T")[0], time_slot: "Morning (06:00 AM)", pax: 2, amount: "9000" })

  const loadAll = async () => {
    try {
      const [s, b, a] = await Promise.all([
        apiFetch("/api/admin/service-requests"),
        apiFetch("/api/admin/safari-bookings"),
        apiFetch("/api/admin/safari-activities"),
      ])
      setServices(s)
      setSafaris(b)
      setActivities(a)
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  useEffect(() => { loadAll() }, [])

  const addService = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/service-requests", { method: "POST", body: JSON.stringify(svcForm) })
      toast.success("Service request logged")
      setSvcForm({ room_number: "", guest_name: "", category: "Housekeeping", item: "", notes: "" })
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const updateSvcStatus = async (id: number, status: string) => {
    await apiFetch(`/api/admin/service-requests/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) })
    loadAll()
  }

  const addSafari = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/safari-bookings", {
        method: "POST",
        body: JSON.stringify({ ...safForm, activity_id: safForm.activity_id ? Number(safForm.activity_id) : null, pax: Number(safForm.pax), amount: Number(safForm.amount) }),
      })
      toast.success("Safari booking confirmed")
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Room Service */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <h2 className="text-base font-bold text-slate-900 font-serif flex items-center gap-2">
          <BellRing className="w-4 h-4 text-amber-700" /> Room Service &amp; Housekeeping Requests
        </h2>
        <form onSubmit={addService} className="grid grid-cols-2 gap-2 text-xs bg-slate-50 p-3 rounded-xl border border-slate-200/60">
          <input required placeholder="Room #" value={svcForm.room_number} onChange={(e) => setSvcForm({ ...svcForm, room_number: e.target.value })} className="px-2.5 py-1.5 border rounded bg-white" />
          <input required placeholder="Guest Name" value={svcForm.guest_name} onChange={(e) => setSvcForm({ ...svcForm, guest_name: e.target.value })} className="px-2.5 py-1.5 border rounded bg-white" />
          <input required placeholder="Request Item (e.g. Extra Towels)" value={svcForm.item} onChange={(e) => setSvcForm({ ...svcForm, item: e.target.value })} className="col-span-2 px-2.5 py-1.5 border rounded bg-white" />
          <button type="submit" className="col-span-2 py-1.5 rounded bg-amber-700 text-white font-semibold flex items-center justify-center gap-1"><Plus className="w-3.5 h-3.5" /> Log Request</button>
        </form>
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {services.map((s) => (
            <div key={s.id} className="p-3 rounded-xl border border-slate-200/80 flex justify-between items-center text-xs">
              <div>
                <p className="font-bold text-slate-900">{s.item} — Room {s.room_number}</p>
                <p className="text-[11px] text-slate-500">{s.guest_name} · {s.category}</p>
              </div>
              <select value={s.status} onChange={(e) => updateSvcStatus(s.id, e.target.value)} className="text-[11px] border rounded px-2 py-1 bg-slate-50 font-semibold">
                <option value="pending">Pending</option>
                <option value="in_progress">In Progress</option>
                <option value="completed">Completed</option>
              </select>
            </div>
          ))}
        </div>
      </div>

      {/* Safari & Excursions */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <h2 className="text-base font-bold text-slate-900 font-serif flex items-center gap-2">
          <Compass className="w-4 h-4 text-amber-700" /> Jawai Safari &amp; Excursion Bookings
        </h2>
        <form onSubmit={addSafari} className="grid grid-cols-2 gap-2 text-xs bg-slate-50 p-3 rounded-xl border border-slate-200/60">
          <select value={safForm.activity_id} onChange={(e) => setSafForm({ ...safForm, activity_id: e.target.value })} className="col-span-2 px-2.5 py-1.5 border rounded bg-white">
            <option value="">Select Safari / Activity</option>
            {activities.map((a) => <option key={a.id} value={a.id}>{a.name} (₹{a.price_per_person}/pax)</option>)}
          </select>
          <input required placeholder="Guest Name" value={safForm.guest_name} onChange={(e) => setSafForm({ ...safForm, guest_name: e.target.value })} className="px-2.5 py-1.5 border rounded bg-white" />
          <input placeholder="Room # (for Folio)" value={safForm.room_number} onChange={(e) => setSafForm({ ...safForm, room_number: e.target.value })} className="px-2.5 py-1.5 border rounded bg-white" />
          <input type="date" value={safForm.booking_date} onChange={(e) => setSafForm({ ...safForm, booking_date: e.target.value })} className="px-2.5 py-1.5 border rounded bg-white" />
          <input type="number" placeholder="Total ₹" value={safForm.amount} onChange={(e) => setSafForm({ ...safForm, amount: e.target.value })} className="px-2.5 py-1.5 border rounded bg-white" />
          <button type="submit" className="col-span-2 py-1.5 rounded bg-amber-700 text-white font-semibold">Book Safari</button>
        </form>
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {safaris.map((b) => (
            <div key={b.id} className="p-3 rounded-xl border border-slate-200/80 flex justify-between items-center text-xs">
              <div>
                <p className="font-bold text-slate-900">{b.activity_name}</p>
                <p className="text-[11px] text-slate-500">{b.guest_name} ({b.pax} pax) · {b.booking_date} · {b.time_slot}</p>
              </div>
              <span className="font-bold text-amber-800">₹{b.amount.toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
