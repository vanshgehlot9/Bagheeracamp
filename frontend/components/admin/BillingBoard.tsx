"use client"

import { useState, useEffect } from "react"
import { Receipt, Printer, CheckCircle, Plus, ArrowLeft, Bed } from "lucide-react"
import { toast } from "sonner"
import { apiFetch } from "@/lib/api"

export default function BillingBoard() {
  const [folios, setFolios] = useState<any[]>([])
  const [filterStatus, setFilterStatus] = useState<"unpaid" | "paid" | "all">("unpaid")
  const [selectedRoom, setSelectedRoom] = useState<string>("")
  const [billing, setBilling] = useState<any>(null)
  const [showAddCharge, setShowAddCharge] = useState(false)
  const [chargeForm, setChargeForm] = useState({ description: "", amount: "", charge_type: "manual" })

  const loadFolios = async () => {
    try {
      const data = await apiFetch(`/api/admin/billing/folios?status=${filterStatus}`)
      setFolios(data)
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  useEffect(() => {
    loadFolios()
  }, [filterStatus])

  const openFolio = async (room: string) => {
    setSelectedRoom(room)
    try {
      const data = await apiFetch(`/api/admin/billing/${encodeURIComponent(room)}?status=${filterStatus}`)
      setBilling(data)
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const handleAddCharge = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/billing/manual-charge", {
        method: "POST",
        body: JSON.stringify({
          room_number: billing.room_number,
          description: chargeForm.description,
          amount: Number(chargeForm.amount),
          charge_type: chargeForm.charge_type,
        }),
      })
      toast.success("Manual charge added to folio")
      setShowAddCharge(false)
      setChargeForm({ description: "", amount: "", charge_type: "manual" })
      openFolio(billing.room_number)
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  const handleSettle = async () => {
    if (!confirm(`Mark all pending charges for ${billing.room_number} as PAID?`)) return
    try {
      await apiFetch(`/api/admin/billing/${encodeURIComponent(billing.room_number)}/pay`, { method: "POST" })
      toast.success("Folio settled!")
      openFolio(billing.room_number)
      loadFolios()
    } catch (err: any) {
      toast.error(err.message)
    }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">Billing &amp; Guest Folios</h1>
          <p className="text-xs text-slate-500 mt-1">View itemized room, dining, safari, and manual charges and generate branded receipts.</p>
        </div>
        <div className="flex gap-2">
          {(["unpaid", "paid", "all"] as const).map((st) => (
            <button
              key={st}
              onClick={() => { setFilterStatus(st); setBilling(null) }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold capitalize ${
                filterStatus === st ? "bg-amber-700 text-white" : "bg-slate-100 text-slate-600"
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {!billing ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {folios.length === 0 ? (
            <div className="col-span-full bg-white p-10 rounded-2xl border border-slate-200/80 text-center text-xs text-slate-500">
              No {filterStatus} folios found.
            </div>
          ) : (
            folios.map((f) => (
              <div
                key={f.room_number}
                onClick={() => openFolio(f.room_number)}
                className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm hover:border-amber-300 cursor-pointer transition-all"
              >
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-sm font-bold text-slate-900">
                    <Bed className="w-4 h-4 text-amber-700" />
                    {f.room_number}
                  </span>
                  <span className="text-xs font-bold text-amber-800 bg-amber-50 px-2.5 py-0.5 rounded-full">
                    {f.charge_count} items
                  </span>
                </div>
                <p className="text-xs text-slate-600 mt-2">{f.guest_name}</p>
                <p className="text-lg font-bold text-slate-900 mt-3">₹{f.total_amount.toLocaleString()}</p>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
            <button onClick={() => setBilling(null)} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900">
              <ArrowLeft className="w-4 h-4" /> Back to Folios
            </button>
            <div className="flex gap-2">
              <button onClick={() => setShowAddCharge(!showAddCharge)} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold">
                <Plus className="w-3.5 h-3.5" /> Add Charge
              </button>
              <button onClick={() => window.print()} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold">
                <Printer className="w-3.5 h-3.5" /> Print Invoice
              </button>
              {filterStatus !== "paid" && billing.charges.length > 0 && (
                <button onClick={handleSettle} className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold">
                  <CheckCircle className="w-3.5 h-3.5" /> Mark Paid
                </button>
              )}
            </div>
          </div>

          {showAddCharge && (
            <form onSubmit={handleAddCharge} className="p-4 rounded-xl bg-amber-50/50 border border-amber-200 grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs">
              <input required placeholder="Charge description" value={chargeForm.description} onChange={(e) => setChargeForm({ ...chargeForm, description: e.target.value })} className="sm:col-span-2 px-3 py-2 border border-slate-200 rounded-lg bg-white" />
              <input required type="number" placeholder="Amount (₹)" value={chargeForm.amount} onChange={(e) => setChargeForm({ ...chargeForm, amount: e.target.value })} className="px-3 py-2 border border-slate-200 rounded-lg bg-white" />
              <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Add to Folio</button>
            </form>
          )}

          {/* Branded Invoice Header */}
          <div className="flex items-start justify-between border-b border-slate-200 pb-4">
            <div className="flex items-center gap-3">
              <img src="/bagheera-logo.png" alt="Bagheera's Camp" className="w-12 h-12 rounded-full object-cover border border-amber-200" />
              <div>
                <h2 className="text-lg font-bold font-serif text-slate-900">Bagheera&apos;s Camp — Jawai</h2>
                <p className="text-xs text-slate-500">Tax Invoice / Guest Folio · {billing.invoice_number}</p>
              </div>
            </div>
            <div className="text-right text-xs">
              <p className="font-bold text-slate-900">{billing.guest_name}</p>
              <p className="text-slate-500">Room: {billing.room_number}</p>
              {billing.mobile && <p className="text-slate-500">{billing.mobile}</p>}
            </div>
          </div>

          <table className="w-full text-xs">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-left text-slate-500">
                <th className="p-3">Category</th>
                <th className="p-3">Description</th>
                <th className="p-3 text-right">Amount</th>
                <th className="p-3 text-right">Tax</th>
                <th className="p-3 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {billing.charges.map((c: any) => (
                <tr key={c.id}>
                  <td className="p-3 capitalize font-semibold">{c.type}</td>
                  <td className="p-3">{c.description}</td>
                  <td className="p-3 text-right font-semibold">₹{c.amount.toLocaleString()}</td>
                  <td className="p-3 text-right text-slate-500">₹{c.tax_amount.toLocaleString()}</td>
                  <td className="p-3 text-right uppercase font-bold text-[10px]">{c.payment_status}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="flex justify-end pt-4 border-t border-slate-200">
            <div className="w-64 space-y-1.5 text-xs">
              <div className="flex justify-between text-slate-600"><span>Subtotal</span><span>₹{billing.total_amount.toLocaleString()}</span></div>
              <div className="flex justify-between text-slate-600"><span>Taxes</span><span>₹{billing.taxes.toLocaleString()}</span></div>
              <div className="flex justify-between text-base font-bold text-slate-900 pt-2 border-t border-slate-200">
                <span>Grand Total</span><span>₹{billing.grand_total.toLocaleString()}</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
