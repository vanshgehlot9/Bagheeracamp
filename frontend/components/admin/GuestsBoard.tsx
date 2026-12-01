"use client"

import { useState, useEffect } from "react"
import { Users, Search, Plus, Star, MessageSquare, Calendar } from "lucide-react"
import { toast } from "sonner"
import { apiFetch } from "@/lib/api"

export default function GuestsBoard() {
  const [guests, setGuests] = useState<any[]>([])
  const [selected, setSelected] = useState<any>(null)
  const [search, setSearch] = useState("")
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({
    full_name: "", mobile: "", email: "", id_proof_type: "Aadhaar",
    id_proof_number: "", nationality: "Indian", preferences: "", vip_status: false, notes: "",
  })

  const loadGuests = async () => {
    try {
      const data = await apiFetch(`/api/admin/guests?search=${encodeURIComponent(search)}`)
      setGuests(data)
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  useEffect(() => {
    loadGuests()
  }, [])

  const openGuest = async (id: number) => {
    try {
      const detail = await apiFetch(`/api/admin/guests/${id}`)
      setSelected(detail)
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/guests", { method: "POST", body: JSON.stringify(form) })
      toast.success("Guest profile created")
      setShowCreate(false)
      setForm({ full_name: "", mobile: "", email: "", id_proof_type: "Aadhaar", id_proof_number: "", nationality: "Indian", preferences: "", vip_status: false, notes: "" })
      loadGuests()
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">Guest Directory &amp; History</h1>
          <p className="text-xs text-slate-500 mt-1">Manage guest profiles, preferences, stay history, and WhatsApp communication logs.</p>
        </div>
        <button onClick={() => setShowCreate(!showCreate)} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-700 text-white text-xs font-semibold">
          <Plus className="w-4 h-4" /> Add Guest
        </button>
      </div>

      {showCreate && (
        <form onSubmit={handleCreate} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <input required placeholder="Full Name *" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="px-3 py-2 border border-slate-200 rounded-lg" />
          <input required placeholder="Mobile *" value={form.mobile} onChange={(e) => setForm({ ...form, mobile: e.target.value })} className="px-3 py-2 border border-slate-200 rounded-lg" />
          <input placeholder="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="px-3 py-2 border border-slate-200 rounded-lg" />
          <input placeholder="ID Proof Type" value={form.id_proof_type} onChange={(e) => setForm({ ...form, id_proof_type: e.target.value })} className="px-3 py-2 border border-slate-200 rounded-lg" />
          <input placeholder="ID Proof Number" value={form.id_proof_number} onChange={(e) => setForm({ ...form, id_proof_number: e.target.value })} className="px-3 py-2 border border-slate-200 rounded-lg" />
          <input placeholder="Preferences / Dietary Notes" value={form.preferences} onChange={(e) => setForm({ ...form, preferences: e.target.value })} className="px-3 py-2 border border-slate-200 rounded-lg" />
          <div className="sm:col-span-3 flex justify-between items-center">
            <label className="flex items-center gap-2"><input type="checkbox" checked={form.vip_status} onChange={(e) => setForm({ ...form, vip_status: e.target.checked })} /> VIP Guest</label>
            <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Save Profile</button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200/80 shadow-sm p-4 space-y-4">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              placeholder="Search guests by name, mobile, or email..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && loadGuests()}
              className="w-full pl-9 pr-3 py-2 text-xs border border-slate-200 rounded-lg"
            />
          </div>
          <div className="divide-y divide-slate-100">
            {guests.map((g) => (
              <div key={g.id} onClick={() => openGuest(g.id)} className="py-3 px-2 hover:bg-slate-50 rounded-lg cursor-pointer flex items-center justify-between">
                <div>
                  <p className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                    {g.full_name}
                    {g.vip_status && <Star className="w-3.5 h-3.5 text-amber-500 fill-amber-500" />}
                  </p>
                  <p className="text-[11px] text-slate-500">{g.mobile} {g.email ? `· ${g.email}` : ""}</p>
                </div>
                <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700">
                  {g.total_stays} stays
                </span>
              </div>
            ))}
            {guests.length === 0 && <p className="text-xs text-slate-400 py-8 text-center">No guest profiles found.</p>}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm p-5">
          {!selected ? (
            <div className="text-center py-12 text-xs text-slate-400">Select a guest to inspect stay history &amp; WhatsApp logs.</div>
          ) : (
            <div className="space-y-4">
              <div>
                <h3 className="text-sm font-bold text-slate-900">{selected.full_name}</h3>
                <p className="text-xs text-slate-500">{selected.mobile} · {selected.nationality}</p>
                {selected.preferences && <p className="text-xs text-amber-800 bg-amber-50 px-2.5 py-1.5 rounded-lg mt-2">Preferences: {selected.preferences}</p>}
              </div>
              <div>
                <h4 className="text-xs font-bold text-slate-700 flex items-center gap-1.5 mb-2"><Calendar className="w-3.5 h-3.5 text-amber-700" /> Reservations</h4>
                <div className="space-y-2 max-h-40 overflow-y-auto">
                  {selected.reservations?.map((r: any) => (
                    <div key={r.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200/60 text-xs">
                      <div className="flex justify-between font-semibold"><span>{r.booking_code} ({r.room_number})</span><span>₹{r.total_amount}</span></div>
                      <p className="text-[11px] text-slate-500">{r.check_in_date} → {r.check_out_date} · {r.status}</p>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <h4 className="text-xs font-bold text-slate-700 flex items-center gap-1.5 mb-2"><MessageSquare className="w-3.5 h-3.5 text-emerald-600" /> WhatsApp History</h4>
                <div className="space-y-2 max-h-40 overflow-y-auto">
                  {selected.messages?.map((m: any) => (
                    <div key={m.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200/60 text-[11px]">
                      <span className="font-bold uppercase text-[10px] mr-1.5">{m.direction}</span>
                      {m.body}
                    </div>
                  ))}
                  {(!selected.messages || selected.messages.length === 0) && <p className="text-[11px] text-slate-400">No messages recorded.</p>}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
