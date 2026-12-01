"use client"

import { useState, useEffect } from "react"
import { Users, Shield, Plus, ScrollText, KeyRound } from "lucide-react"
import { toast } from "sonner"
import { apiFetch } from "@/lib/api"

export default function StaffRolesBoard() {
  const [employees, setEmployees] = useState<any[]>([])
  const [roles, setRoles] = useState<any[]>([])
  const [departments, setDepartments] = useState<any[]>([])
  const [auditLogs, setAuditLogs] = useState<any[]>([])
  const [showAddEmp, setShowAddEmp] = useState(false)
  const [editingEmp, setEditingEmp] = useState<any>(null)
  const [empForm, setEmpForm] = useState({
    username: "", full_name: "", mobile: "", email: "", password: "", role_id: "", department_id: "", designation: "",
  })
  const [editForm, setEditForm] = useState({
    username: "", full_name: "", mobile: "", role_id: "", department_id: "", designation: "", password: "", is_active: true,
  })

  const loadAll = async () => {
    try {
      const [emps, rolesRes, depts, logs] = await Promise.all([
        apiFetch("/api/admin/employees"),
        apiFetch("/api/admin/roles"),
        apiFetch("/api/admin/departments"),
        apiFetch("/api/admin/audit-logs?limit=40").catch(() => []),
      ])
      setEmployees(emps)
      setRoles(rolesRes.roles || [])
      setDepartments(depts)
      setAuditLogs(logs)
    } catch (err: any) { toast.error(err.message) }
  }

  useEffect(() => { loadAll() }, [])

  const handleAddEmp = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/employees", {
        method: "POST",
        body: JSON.stringify({
          ...empForm,
          role_id: Number(empForm.role_id),
          department_id: empForm.department_id ? Number(empForm.department_id) : null,
        }),
      })
      toast.success("Staff login ID & password created")
      setShowAddEmp(false)
      setEmpForm({ username: "", full_name: "", mobile: "", email: "", password: "", role_id: "", department_id: "", designation: "" })
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  const openEdit = (e: any) => {
    setEditingEmp(e)
    setEditForm({
      username: e.username,
      full_name: e.full_name,
      mobile: e.mobile,
      role_id: String(e.role_id || ""),
      department_id: String(e.department_id || ""),
      designation: e.designation || "",
      password: "",
      is_active: e.is_active,
    })
  }

  const handleSaveEdit = async (ev: React.FormEvent) => {
    ev.preventDefault()
    if (!editingEmp) return
    try {
      const payload: any = {
        username: editForm.username,
        full_name: editForm.full_name,
        mobile: editForm.mobile,
        role_id: Number(editForm.role_id),
        department_id: editForm.department_id ? Number(editForm.department_id) : null,
        designation: editForm.designation,
        is_active: editForm.is_active,
      }
      if (editForm.password.trim()) {
        payload.password = editForm.password
      }
      await apiFetch(`/api/admin/employees/${editingEmp.id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      })
      toast.success("Credentials & role updated")
      setEditingEmp(null)
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">Employees, Roles &amp; Credentials</h1>
          <p className="text-xs text-slate-500 mt-1">Create login IDs &amp; passwords for Accountant, Kitchen, Front Office &amp; Staff, or update credentials anytime.</p>
        </div>
        <button onClick={() => setShowAddEmp(!showAddEmp)} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-700 text-white text-xs font-semibold">
          <Plus className="w-4 h-4" /> Create Staff ID &amp; Password
        </button>
      </div>

      {showAddEmp && (
        <form onSubmit={handleAddEmp} className="bg-white p-6 rounded-2xl border border-amber-200 shadow-sm grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs">
          <input required placeholder="Login Username *" value={empForm.username} onChange={(e) => setEmpForm({ ...empForm, username: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input required placeholder="Full Name *" value={empForm.full_name} onChange={(e) => setEmpForm({ ...empForm, full_name: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input required placeholder="Mobile *" value={empForm.mobile} onChange={(e) => setEmpForm({ ...empForm, mobile: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input required type="password" placeholder="Password *" value={empForm.password} onChange={(e) => setEmpForm({ ...empForm, password: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <select required value={empForm.role_id} onChange={(e) => setEmpForm({ ...empForm, role_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Select Role (Accountant, Kitchen, etc.) *</option>
            {roles.map((r) => <option key={r.id} value={r.id}>{r.display_name}</option>)}
          </select>
          <select value={empForm.department_id} onChange={(e) => setEmpForm({ ...empForm, department_id: e.target.value })} className="px-3 py-2 border rounded-lg bg-white">
            <option value="">Department</option>
            {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
          <input placeholder="Designation" value={empForm.designation} onChange={(e) => setEmpForm({ ...empForm, designation: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Create Account</button>
        </form>
      )}

      {/* Edit / Change ID & Password Modal */}
      {editingEmp && (
        <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
          <form onSubmit={handleSaveEdit} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl text-xs">
            <div className="flex justify-between items-center border-b pb-3">
              <h3 className="font-bold text-slate-900 text-sm">Edit Credentials — {editingEmp.full_name}</h3>
              <button type="button" onClick={() => setEditingEmp(null)} className="text-slate-500">Close</button>
            </div>
            <div className="space-y-3">
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Login Username</label>
                <input required value={editForm.username} onChange={(e) => setEditForm({ ...editForm, username: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">New Password (leave blank to keep existing)</label>
                <input type="password" placeholder="Enter new password" value={editForm.password} onChange={(e) => setEditForm({ ...editForm, password: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-semibold text-slate-600 mb-1">Role</label>
                  <select value={editForm.role_id} onChange={(e) => setEditForm({ ...editForm, role_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg bg-white">
                    {roles.map((r) => <option key={r.id} value={r.id}>{r.display_name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-600 mb-1">Department</label>
                  <select value={editForm.department_id} onChange={(e) => setEditForm({ ...editForm, department_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg bg-white">
                    <option value="">None</option>
                    {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                  </select>
                </div>
              </div>
              <label className="flex items-center gap-2 font-medium text-slate-700">
                <input type="checkbox" checked={editForm.is_active} onChange={(e) => setEditForm({ ...editForm, is_active: e.target.checked })} />
                Account Active
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditingEmp(null)} className="px-4 py-2 rounded-lg border">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold">Save Changes</button>
            </div>
          </form>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2"><Users className="w-4 h-4 text-amber-700" /> Staff Directory</h2>
          <div className="divide-y divide-slate-100">
            {employees.map((e) => (
              <div key={e.id} className="py-3 flex justify-between items-center text-xs gap-2">
                <div>
                  <p className="font-bold text-slate-900">{e.full_name} <span className="font-mono text-slate-400">(@{e.username})</span></p>
                  <p className="text-[11px] text-slate-500">{e.designation || e.role_display} · {e.department_name || "All Depts"} · {e.is_active ? "Active" : "Disabled"}</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-900 border border-amber-200 text-[10px] font-bold">
                    {e.role_display}
                  </span>
                  <button onClick={() => openEdit(e)} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 hover:bg-slate-50 text-[11px] font-semibold text-slate-700">
                    <KeyRound className="w-3 h-3" /> Edit ID/Pass
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2"><Shield className="w-4 h-4 text-amber-700" /> RBAC Roles &amp; Permissions</h2>
          <div className="space-y-2.5 max-h-80 overflow-y-auto">
            {roles.map((r) => (
              <div key={r.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200/60 text-xs">
                <div className="flex justify-between font-bold text-slate-900">
                  <span>{r.display_name}</span>
                  <span className="text-amber-700">{r.permissions.length} permissions</span>
                </div>
                <p className="text-[11px] text-slate-500 mt-0.5">{r.description}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
        <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2"><ScrollText className="w-4 h-4 text-amber-700" /> System Audit Log</h2>
        <div className="overflow-x-auto max-h-64">
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-slate-50 border-b text-left text-slate-500">
                <th className="p-2.5">Actor</th>
                <th className="p-2.5">Module</th>
                <th className="p-2.5">Action</th>
                <th className="p-2.5">Details</th>
                <th className="p-2.5">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.map((l) => (
                <tr key={l.id}>
                  <td className="p-2.5 font-semibold">{l.actor_username}</td>
                  <td className="p-2.5 uppercase text-[10px] font-bold">{l.module}</td>
                  <td className="p-2.5">{l.action}</td>
                  <td className="p-2.5 text-slate-600">{l.details}</td>
                  <td className="p-2.5 font-mono text-[11px] text-slate-400">{l.created_at ? new Date(l.created_at).toLocaleString() : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
