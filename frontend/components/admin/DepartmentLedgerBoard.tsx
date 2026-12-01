"use client"

import { useState, useEffect } from "react"
import { BookOpen, Plus, CheckCircle, XCircle, FileSpreadsheet, FileText, Upload, Eye } from "lucide-react"
import { toast } from "sonner"
import { apiFetch, apiUrl, hasPermission, AuthUser } from "@/lib/api"

export default function DepartmentLedgerBoard({ user }: { user: AuthUser | null }) {
  const [dash, setDash] = useState<any>(null)
  const [entries, setEntries] = useState<any[]>([])
  const [meta, setMeta] = useState<any>({ departments: [], expense_categories: [], payment_methods: [] })
  const [suppliers, setSuppliers] = useState<any[]>([])
  const [deptFilter, setDeptFilter] = useState("")
  const [statusFilter, setStatusFilter] = useState("all")
  const [bookFilter, setBookFilter] = useState("all")
  const [startDate, setStartDate] = useState("")
  const [endDate, setEndDate] = useState("")
  const [showCreate, setShowCreate] = useState(false)
  const [showAddDept, setShowAddDept] = useState(false)
  const [deptForm, setDeptForm] = useState({ name: "", code: "", opening_balance: "0", description: "" })
  const [uploading, setUploading] = useState(false)
  const [selectedJournal, setSelectedJournal] = useState<any>(null)

  const [form, setForm] = useState({
    transaction_date: new Date().toISOString().split("T")[0],
    department_id: "",
    entry_type: "expense",
    debit_credit: "debit",
    category_id: "",
    payment_method_id: "",
    supplier_id: "",
    description: "",
    amount: "",
    invoice_number: "",
    bill_file_url: "",
    notes: "",
  })

  const loadMeta = async () => {
    try {
      const [m, sups] = await Promise.all([
        apiFetch("/api/admin/finance/meta"),
        apiFetch("/api/admin/suppliers"),
      ])
      setMeta(m)
      setSuppliers(sups)
    } catch (err: any) { toast.error(err.message) }
  }

  const loadAll = async () => {
    try {
      const params = new URLSearchParams()
      if (deptFilter) params.set("department_id", deptFilter)
      if (statusFilter !== "all") params.set("approval_status", statusFilter)
      if (bookFilter !== "all") params.set("book_type", bookFilter)
      if (startDate) params.set("start_date", startDate)
      if (endDate) params.set("end_date", endDate)

      const [d, list] = await Promise.all([
        apiFetch("/api/admin/finance/dashboard"),
        apiFetch(`/api/admin/ledger?${params.toString()}`),
      ])
      setDash(d)
      setEntries(list)
    } catch (err: any) { toast.error(err.message) }
  }

  useEffect(() => { loadMeta() }, [])
  useEffect(() => { loadAll() }, [deptFilter, statusFilter, bookFilter, startDate, endDate])

  const handleBillUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    try {
      const fd = new FormData()
      fd.append("file", file)
      const res = await apiFetch("/api/admin/finance/upload-bill", { method: "POST", body: fd })
      setForm({ ...form, bill_file_url: res.url })
      toast.success(`Uploaded: ${res.filename}`)
    } catch (err: any) { toast.error(err.message) }
    setUploading(false)
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/ledger", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          department_id: Number(form.department_id),
          category_id: form.category_id ? Number(form.category_id) : null,
          payment_method_id: form.payment_method_id ? Number(form.payment_method_id) : null,
          supplier_id: form.supplier_id ? Number(form.supplier_id) : null,
          amount: Number(form.amount),
        }),
      })
      toast.success("Ledger entry submitted for approval")
      setShowCreate(false)
      setForm({ ...form, description: "", amount: "", invoice_number: "", bill_file_url: "", notes: "" })
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const handleApprove = async (id: number) => {
    try {
      await apiFetch(`/api/admin/ledger/${id}/approve`, { method: "POST" })
      toast.success("Approved & posted to double-entry journal!")
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const handleReject = async (id: number) => {
    const reason = prompt("Reason for rejection:") || "Rejected"
    try {
      await apiFetch(`/api/admin/ledger/${id}/reject`, { method: "POST", body: JSON.stringify({ reason }) })
      toast.success("Entry rejected")
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const canApprove = hasPermission(user, "ledger:approve")
  const canManageDepts = hasPermission(user, "employees:manage")

  const handleAddDept = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/departments", {
        method: "POST",
        body: JSON.stringify({
          name: deptForm.name,
          code: deptForm.code,
          description: deptForm.description,
          opening_balance: Number(deptForm.opening_balance || 0),
        }),
      })
      toast.success(`Department "${deptForm.name}" created`)
      setShowAddDept(false)
      setDeptForm({ name: "", code: "", opening_balance: "0", description: "" })
      loadMeta()
    } catch (err: any) { toast.error(err.message) }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">Department-Wise Ledger &amp; Accounting</h1>
          <p className="text-xs text-slate-500 mt-1">Double-entry departmental accounting, cashbook, bankbook, bill uploads &amp; manager approvals.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a href={apiUrl("/api/admin/ledger/export/excel")} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 text-xs font-semibold hover:bg-slate-50">
            <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" /> Excel
          </a>
          <a href={apiUrl("/api/admin/ledger/export/pdf")} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 text-xs font-semibold hover:bg-slate-50">
            <FileText className="w-3.5 h-3.5 text-rose-700" /> PDF
          </a>
          {canManageDepts && (
            <button onClick={() => setShowAddDept(!showAddDept)} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 text-xs font-semibold hover:bg-slate-50">
              <Plus className="w-3.5 h-3.5 text-amber-700" /> Add Department
            </button>
          )}
          <button onClick={() => setShowCreate(!showCreate)} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-700 text-white text-xs font-semibold shadow-sm">
            <Plus className="w-4 h-4" /> New Ledger Entry
          </button>
        </div>
      </div>

      {showAddDept && (
        <form onSubmit={handleAddDept} className="bg-white p-5 rounded-2xl border border-amber-200 shadow-sm grid grid-cols-1 sm:grid-cols-5 gap-3 text-xs">
          <input required placeholder="Department Name *" value={deptForm.name} onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input required placeholder="Code (e.g. SPA) *" value={deptForm.code} onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value.toUpperCase() })} className="px-3 py-2 border rounded-lg font-mono uppercase" />
          <input type="number" step="0.01" placeholder="Opening Balance (₹)" value={deptForm.opening_balance} onChange={(e) => setDeptForm({ ...deptForm, opening_balance: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input placeholder="Description (Optional)" value={deptForm.description} onChange={(e) => setDeptForm({ ...deptForm, description: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Create Department</button>
        </form>
      )}

      {/* Financial Dashboard KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Ledger Income</p>
          <p className="text-base font-bold text-emerald-700 mt-1">₹{(dash?.total_income || 0).toLocaleString()}</p>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Total Expenses</p>
          <p className="text-base font-bold text-rose-700 mt-1">₹{(dash?.total_expenses || 0).toLocaleString()}</p>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Net Operating</p>
          <p className="text-base font-bold text-slate-900 mt-1">₹{(dash?.net_operating_balance || 0).toLocaleString()}</p>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Cashbook Balance</p>
          <p className="text-base font-bold text-slate-900 mt-1">₹{(dash?.cash_balance || 0).toLocaleString()}</p>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Bank / UPI Balance</p>
          <p className="text-base font-bold text-slate-900 mt-1">₹{(dash?.bank_balance || 0).toLocaleString()}</p>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm">
          <p className="text-[11px] font-semibold text-slate-500">Pending Approvals</p>
          <p className="text-base font-bold text-amber-700 mt-1">{dash?.pending_approvals || 0}</p>
        </div>
      </div>

      {/* Create Entry Form */}
      {showCreate && (
        <form onSubmit={handleCreate} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <input type="date" required value={form.transaction_date} onChange={(e) => setForm({ ...form, transaction_date: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <select required value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Select Department *</option>
            {meta.departments?.map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
          <select value={form.entry_type} onChange={(e) => setForm({ ...form, entry_type: e.target.value, debit_credit: e.target.value === "income" ? "credit" : "debit" })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="expense">Expense Entry (Debit)</option>
            <option value="purchase">Purchase Bill (Debit)</option>
            <option value="supplier_payment">Supplier Payment</option>
            <option value="petty_cash">Petty Cash Expense</option>
            <option value="cash_tx">Cash Transaction</option>
            <option value="bank_tx">Bank Transaction</option>
            <option value="advance">Advance Payment</option>
            <option value="reimbursement">Reimbursement</option>
            <option value="income">Department Income (Credit)</option>
          </select>
          <select value={form.category_id} onChange={(e) => setForm({ ...form, category_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Expense Category</option>
            {meta.expense_categories?.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <select required value={form.payment_method_id} onChange={(e) => setForm({ ...form, payment_method_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Payment Method *</option>
            {meta.payment_methods?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <select value={form.supplier_id} onChange={(e) => setForm({ ...form, supplier_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Supplier / Vendor (Optional)</option>
            {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
          <input required placeholder="Description *" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="sm:col-span-2 px-3 py-2 border rounded-lg" />
          <input required type="number" step="0.01" placeholder="Amount (₹) *" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input placeholder="Invoice / Bill #" value={form.invoice_number} onChange={(e) => setForm({ ...form, invoice_number: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <label className="flex items-center gap-2 px-3 py-2 border rounded-lg bg-slate-50 cursor-pointer">
            <Upload className="w-3.5 h-3.5 text-amber-700" />
            <span className="truncate">{uploading ? "Uploading..." : form.bill_file_url ? "Bill Attached ✓" : "Upload Bill (PDF/Img)"}</span>
            <input type="file" accept=".pdf,.png,.jpg,.jpeg,.webp" onChange={handleBillUpload} className="hidden" />
          </label>
          <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Submit for Approval</button>
        </form>
      )}

      {/* Filters */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-sm flex flex-wrap gap-3 items-center text-xs">
        <select value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)} className="px-3 py-1.5 border rounded-lg bg-white">
          <option value="">All Departments</option>
          {meta.departments?.map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <select value={bookFilter} onChange={(e) => setBookFilter(e.target.value)} className="px-3 py-1.5 border rounded-lg bg-white">
          <option value="all">All Books</option>
          <option value="cashbook">Cashbook Only</option>
          <option value="bankbook">Bankbook / UPI Only</option>
        </select>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="px-3 py-1.5 border rounded-lg bg-white">
          <option value="all">All Statuses</option>
          <option value="pending">Pending Approval</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </select>
        <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="px-2.5 py-1.5 border rounded-lg" />
        <span className="text-slate-400">to</span>
        <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="px-2.5 py-1.5 border rounded-lg" />
      </div>

      {/* Ledger Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200 text-left text-slate-500">
              <th className="p-3">Entry #</th>
              <th className="p-3">Date</th>
              <th className="p-3">Department</th>
              <th className="p-3">Description</th>
              <th className="p-3">Payment / Bill</th>
              <th className="p-3 text-right">Amount</th>
              <th className="p-3">Status</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {entries.map((e) => (
              <tr key={e.id} className="hover:bg-slate-50">
                <td className="p-3 font-mono font-bold text-slate-800">{e.entry_number}</td>
                <td className="p-3 text-slate-600">{e.transaction_date}</td>
                <td className="p-3 font-semibold text-slate-800">{e.department_name}</td>
                <td className="p-3">
                  <p className="font-medium text-slate-900">{e.description}</p>
                  <p className="text-[11px] text-slate-500">{e.entry_type} {e.supplier_name ? `· ${e.supplier_name}` : ""}</p>
                </td>
                <td className="p-3">
                  <span className="text-slate-600">{e.payment_method_name || "—"}</span>
                  {e.bill_file_url && (
                    <a href={e.bill_file_url} target="_blank" className="block text-[11px] text-amber-700 underline">View Bill</a>
                  )}
                </td>
                <td className={`p-3 text-right font-bold ${e.debit_credit === "credit" ? "text-emerald-700" : "text-rose-700"}`}>
                  {e.debit_credit === "credit" ? "+" : "-"}₹{e.amount.toLocaleString()}
                </td>
                <td className="p-3">
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                    e.approval_status === "approved" ? "bg-emerald-50 text-emerald-700" :
                    e.approval_status === "rejected" ? "bg-rose-50 text-rose-700" : "bg-amber-50 text-amber-800"
                  }`}>
                    {e.approval_status}
                  </span>
                </td>
                <td className="p-3 text-right space-x-1">
                  {e.approval_status === "pending" && canApprove && (
                    <>
                      <button onClick={() => handleApprove(e.id)} className="px-2 py-1 rounded bg-emerald-600 text-white text-[11px] font-semibold">Approve</button>
                      <button onClick={() => handleReject(e.id)} className="px-2 py-1 rounded bg-rose-50 text-rose-700 border border-rose-200 text-[11px] font-semibold">Reject</button>
                    </>
                  )}
                  {e.journal_lines?.length > 0 && (
                    <button onClick={() => setSelectedJournal(e)} className="px-2 py-1 rounded border text-[11px] text-slate-600 hover:bg-slate-100">
                      Journal
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {entries.length === 0 && (
              <tr><td colSpan={8} className="p-8 text-center text-slate-400">No ledger entries found for the selected filters.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Double-Entry Journal Modal */}
      {selectedJournal && (
        <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-xl">
            <div className="flex justify-between items-center border-b pb-3">
              <h3 className="font-bold text-slate-900 text-sm">Double-Entry Accounting Journal — {selectedJournal.entry_number}</h3>
              <button onClick={() => setSelectedJournal(null)} className="text-xs text-slate-500">Close</button>
            </div>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b text-slate-500 text-left">
                  <th className="py-2">Account</th>
                  <th className="py-2 text-right">Debit (₹)</th>
                  <th className="py-2 text-right">Credit (₹)</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {selectedJournal.journal_lines.map((j: any, i: number) => (
                  <tr key={i}>
                    <td className="py-2 font-medium">{j.account_code} · {j.account_name}</td>
                    <td className="py-2 text-right font-semibold">{j.debit > 0 ? j.debit.toLocaleString() : "—"}</td>
                    <td className="py-2 text-right font-semibold">{j.credit > 0 ? j.credit.toLocaleString() : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
