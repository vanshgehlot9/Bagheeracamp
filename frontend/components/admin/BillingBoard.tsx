"use client"

import { useState, useEffect } from "react"
import { Printer, CheckCircle, Plus, ArrowLeft, Bed } from "lucide-react"
import { toast } from "sonner"
import { apiFetch } from "@/lib/api"

export default function BillingBoard() {
  const [folios, setFolios] = useState<any[]>([])
  const [filterStatus, setFilterStatus] = useState<"unpaid" | "paid" | "all">("unpaid")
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

  const allPaid =
    billing &&
    billing.charges?.length > 0 &&
    billing.charges.every((c: any) => c.payment_status === "paid")

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4 print:hidden">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">Billing &amp; Guest Folios</h1>
          <p className="text-xs text-slate-500 mt-1">View itemized room, dining, safari, and manual charges and generate print-ready invoices.</p>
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
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 print:hidden">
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
        <div className="space-y-4">
          {/* Action Toolbar (hidden when printing) */}
          <div className="bg-white px-6 py-4 rounded-2xl border border-slate-200/80 shadow-sm flex flex-wrap items-center justify-between gap-3 print:hidden">
            <button onClick={() => setBilling(null)} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900">
              <ArrowLeft className="w-4 h-4" /> Back to Folios
            </button>
            <div className="flex gap-2">
              <button onClick={() => setShowAddCharge(!showAddCharge)} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold hover:bg-slate-50">
                <Plus className="w-3.5 h-3.5" /> Add Charge
              </button>
              <button onClick={() => window.print()} className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800">
                <Printer className="w-3.5 h-3.5" /> Print Invoice
              </button>
              {filterStatus !== "paid" && billing.charges.length > 0 && !allPaid && (
                <button onClick={handleSettle} className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700">
                  <CheckCircle className="w-3.5 h-3.5" /> Mark Paid
                </button>
              )}
            </div>
          </div>

          {showAddCharge && (
            <form onSubmit={handleAddCharge} className="bg-white p-4 rounded-xl border border-amber-200 grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs print:hidden">
              <input required placeholder="Charge description" value={chargeForm.description} onChange={(e) => setChargeForm({ ...chargeForm, description: e.target.value })} className="sm:col-span-2 px-3 py-2 border border-slate-200 rounded-lg bg-white" />
              <input required type="number" placeholder="Amount (₹)" value={chargeForm.amount} onChange={(e) => setChargeForm({ ...chargeForm, amount: e.target.value })} className="px-3 py-2 border border-slate-200 rounded-lg bg-white" />
              <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Add to Folio</button>
            </form>
          )}

          {/* Classic Print-Ready A4 Tax Invoice */}
          <div className="bg-white border border-slate-300 rounded-xl shadow-sm p-8 md:p-10 max-w-4xl mx-auto text-slate-900 print:border-0 print:shadow-none print:p-0 print:max-w-none">
            {/* Invoice Header */}
            <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-6 pb-6 border-b-2 border-slate-900">
              <div className="flex items-start gap-4">
                <img
                  src="/bagheera-logo.png"
                  alt="Bagheera's Camp"
                  className="w-16 h-16 rounded-full object-cover border border-slate-300 shrink-0"
                />
                <div>
                  <h2 className="text-2xl font-bold font-serif tracking-tight text-slate-900">
                    Bagheera&apos;s Camp
                  </h2>
                  <p className="text-xs font-semibold uppercase tracking-widest text-slate-600 mt-0.5">
                    Jawai Bandh · Dist. Pali, Rajasthan · Est. 2005
                  </p>
                  <p className="text-[11px] text-slate-500 mt-1">
                    Wilderness Hospitality &amp; Safari Retreat
                  </p>
                </div>
              </div>

              <div className="sm:text-right">
                <p className="text-lg font-bold tracking-widest uppercase text-slate-900">
                  Tax Invoice
                </p>
                <p className="text-xs font-mono font-semibold text-slate-700 mt-1">
                  {billing.invoice_number}
                </p>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Date: {new Date().toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })}
                </p>
                <span className={`inline-block mt-2 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider border ${
                  allPaid
                    ? "border-emerald-700 text-emerald-800 bg-emerald-50"
                    : "border-slate-800 text-slate-900 bg-slate-100"
                }`}>
                  {allPaid ? "Paid" : "Payment Due"}
                </span>
              </div>
            </div>

            {/* Guest & Stay Details */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 py-5 border-b border-slate-200 text-xs">
              <div className="space-y-1">
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Billed To</p>
                <p className="text-sm font-bold text-slate-900">{billing.guest_name}</p>
                {billing.mobile && <p className="text-slate-600">Phone: {billing.mobile}</p>}
              </div>
              <div className="sm:text-right space-y-1">
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Accommodation / Folio</p>
                <p className="text-sm font-bold text-slate-900">Unit: {billing.room_number}</p>
                <p className="text-slate-600">Currency: INR (₹)</p>
              </div>
            </div>

            {/* Itemized Charges Table */}
            <div className="py-6">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-900 text-white text-left">
                    <th className="py-2.5 px-3 font-semibold w-10">#</th>
                    <th className="py-2.5 px-3 font-semibold w-28">Category</th>
                    <th className="py-2.5 px-3 font-semibold">Description</th>
                    <th className="py-2.5 px-3 font-semibold text-right w-28">Base (₹)</th>
                    <th className="py-2.5 px-3 font-semibold text-right w-24">Tax (₹)</th>
                    <th className="py-2.5 px-3 font-semibold text-right w-28">Total (₹)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 border-b border-slate-300">
                  {billing.charges.map((c: any, idx: number) => {
                    const lineTotal = Number(c.amount || 0) + Number(c.tax_amount || 0)
                    return (
                      <tr key={c.id}>
                        <td className="py-3 px-3 text-slate-500 font-mono">{idx + 1}</td>
                        <td className="py-3 px-3 capitalize font-semibold text-slate-800">{c.type}</td>
                        <td className="py-3 px-3 text-slate-700">{c.description}</td>
                        <td className="py-3 px-3 text-right font-mono">{Number(c.amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                        <td className="py-3 px-3 text-right font-mono text-slate-600">{Number(c.tax_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                        <td className="py-3 px-3 text-right font-mono font-semibold text-slate-900">{lineTotal.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            {/* Totals Box */}
            <div className="flex justify-end pb-8 border-b border-slate-200">
              <div className="w-full sm:w-72 space-y-2 text-xs">
                <div className="flex justify-between text-slate-600">
                  <span>Subtotal</span>
                  <span className="font-mono">₹{Number(billing.total_amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Taxes (GST)</span>
                  <span className="font-mono">₹{Number(billing.taxes).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</span>
                </div>
                <div className="flex justify-between text-base font-bold text-slate-900 pt-2.5 border-t-2 border-slate-900">
                  <span>Grand Total</span>
                  <span className="font-mono">₹{Number(billing.grand_total).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</span>
                </div>
              </div>
            </div>

            {/* Footer & Signatory */}
            <div className="pt-6 grid grid-cols-1 sm:grid-cols-2 gap-6 items-end text-[11px] text-slate-500">
              <div className="space-y-1">
                <p className="font-semibold text-slate-700">Terms &amp; Notes</p>
                <p>1. All charges are payable in INR upon check-out unless settled in advance.</p>
                <p>2. Thank you for choosing Bagheera&apos;s Camp, Jawai.</p>
              </div>
              <div className="sm:text-right pt-6">
                <div className="inline-block border-t border-slate-400 pt-1.5 px-4">
                  <p className="font-semibold text-slate-800">Authorized Signatory</p>
                  <p className="text-[10px] text-slate-500">For Bagheera&apos;s Camp — Jawai</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
