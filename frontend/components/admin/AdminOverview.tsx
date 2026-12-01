"use client"

import { useState, useEffect } from "react"
import {
  Bed, IndianRupee, Utensils, AlertTriangle, CalendarCheck,
  TrendingUp, Wallet, Building2, Clock, RefreshCw
} from "lucide-react"
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Legend
} from "recharts"
import { apiFetch } from "@/lib/api"

export default function AdminOverview() {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  const loadOverview = async () => {
    setLoading(true)
    try {
      const res = await apiFetch("/api/admin/dashboard/overview")
      setData(res)
    } catch (err) {
      console.error(err)
    }
    setLoading(false)
  }

  useEffect(() => {
    loadOverview()
  }, [])

  if (loading && !data) {
    return (
      <div className="bg-white border border-slate-200/80 rounded-2xl p-12 text-center text-sm text-slate-500">
        Loading Bagheera&apos;s Camp live operations overview...
      </div>
    )
  }

  const kpis = data?.kpis || {}
  const deptSummary = data?.department_summary || []
  const alerts = data?.inventory_alerts || { low_stock: [], expiring_soon: [] }
  const monthly = data?.monthly_analytics || []
  const recent = data?.recent_activities || []

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight font-serif">
            Operations &amp; Financial Overview
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Live database metrics across reservations, occupancy, kitchen inventory, and departmental ledgers.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className="bg-amber-50 border border-amber-200/80 px-4 py-2 rounded-xl">
            <p className="text-[10px] uppercase font-bold text-amber-800 tracking-wider">Gross Revenue</p>
            <p className="text-lg font-bold text-amber-900">
              ₹{(kpis.total_revenue || 0).toLocaleString()}
            </p>
          </div>
          <div className="bg-rose-50 border border-rose-200/80 px-4 py-2 rounded-xl">
            <p className="text-[10px] uppercase font-bold text-rose-700 tracking-wider">Pending Receivables</p>
            <p className="text-lg font-bold text-rose-800">
              ₹{(kpis.pending_payments || 0).toLocaleString()}
            </p>
          </div>
          <button
            onClick={loadOverview}
            className="p-2.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600"
            title="Refresh"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200/80 rounded-xl p-5 shadow-sm space-y-2">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-xs font-semibold text-slate-500">Room Occupancy</p>
              <h3 className="text-2xl font-bold text-slate-900 mt-1">{kpis.occupancy_rate || 0}%</h3>
            </div>
            <div className="p-2.5 rounded-lg bg-amber-50 text-amber-700 border border-amber-200/60">
              <Bed className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-slate-500">
            {kpis.occupied_rooms || 0} occupied · {kpis.available_rooms || 0} available ({kpis.total_rooms || 0} total)
          </p>
        </div>

        <div className="bg-white border border-slate-200/80 rounded-xl p-5 shadow-sm space-y-2">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-xs font-semibold text-slate-500">Bookings &amp; Today</p>
              <h3 className="text-2xl font-bold text-slate-900 mt-1">{kpis.total_bookings || 0}</h3>
            </div>
            <div className="p-2.5 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200/60">
              <CalendarCheck className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-slate-500">
            {kpis.todays_checkins || 0} check-ins · {kpis.todays_checkouts || 0} check-outs · {kpis.upcoming_reservations || 0} upcoming
          </p>
        </div>

        <div className="bg-white border border-slate-200/80 rounded-xl p-5 shadow-sm space-y-2">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-xs font-semibold text-slate-500">Approved Expenses</p>
              <h3 className="text-2xl font-bold text-slate-900 mt-1">₹{(kpis.total_expenses || 0).toLocaleString()}</h3>
            </div>
            <div className="p-2.5 rounded-lg bg-blue-50 text-blue-700 border border-blue-200/60">
              <Wallet className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-slate-500">
            {kpis.pending_approvals || 0} ledger entries pending approval
          </p>
        </div>

        <div className="bg-white border border-slate-200/80 rounded-xl p-5 shadow-sm space-y-2">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-xs font-semibold text-slate-500">Grocery Stock Value</p>
              <h3 className="text-2xl font-bold text-slate-900 mt-1">₹{(kpis.total_stock_value || 0).toLocaleString()}</h3>
            </div>
            <div className="p-2.5 rounded-lg bg-orange-50 text-orange-700 border border-orange-200/60">
              <Utensils className="w-5 h-5" />
            </div>
          </div>
          <p className="text-xs text-slate-500">
            {kpis.low_stock_count || 0} low-stock alerts · ₹{(kpis.food_revenue || 0).toLocaleString()} food rev
          </p>
        </div>
      </div>

      {/* Charts + Inventory Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-amber-700" />
                Monthly Revenue vs Approved Expenses
              </h2>
              <p className="text-xs text-slate-500">6-month operational trend from database records</p>
            </div>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={monthly}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748b" }} />
                <YAxis tick={{ fontSize: 11, fill: "#64748b" }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Bar dataKey="revenue" name="Revenue (₹)" fill="#b45309" radius={[4, 4, 0, 0]} />
                <Bar dataKey="expenses" name="Expenses (₹)" fill="#475569" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Inventory Alerts */}
        <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm flex flex-col">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2 mb-3">
            <AlertTriangle className="w-4 h-4 text-amber-600" />
            Kitchen Inventory Alerts
          </h2>
          <div className="space-y-3 flex-1 overflow-y-auto max-h-64">
            {alerts.low_stock.length === 0 && alerts.expiring_soon.length === 0 ? (
              <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-700">
                All grocery ingredients are above minimum stock levels and within expiry.
              </div>
            ) : (
              <>
                {alerts.low_stock.map((item: any) => (
                  <div key={`low-${item.id}`} className="p-3 rounded-xl bg-rose-50 border border-rose-200/80 flex justify-between items-center">
                    <div>
                      <p className="text-xs font-bold text-rose-900">{item.name}</p>
                      <p className="text-[11px] text-rose-700">
                        Available: {item.current_stock} {item.unit} (Min: {item.minimum_stock})
                      </p>
                    </div>
                    <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-rose-100 text-rose-800">
                      Low Stock
                    </span>
                  </div>
                ))}
                {alerts.expiring_soon.map((item: any) => (
                  <div key={`exp-${item.id}`} className="p-3 rounded-xl bg-amber-50 border border-amber-200/80 flex justify-between items-center">
                    <div>
                      <p className="text-xs font-bold text-amber-900">{item.name}</p>
                      <p className="text-[11px] text-amber-700">Expires: {item.expiry_date}</p>
                    </div>
                    <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-amber-100 text-amber-800">
                      Expiring
                    </span>
                  </div>
                ))}
              </>
            )}
          </div>
        </div>
      </div>

      {/* Department Financial Summary & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2 mb-4">
            <Building2 className="w-4 h-4 text-amber-700" />
            Department-Wise Financial Summary
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 text-left">
                  <th className="py-2 font-semibold">Department</th>
                  <th className="py-2 font-semibold text-right">Income</th>
                  <th className="py-2 font-semibold text-right">Expenses</th>
                  <th className="py-2 font-semibold text-right">Net Balance</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {deptSummary.map((d: any) => (
                  <tr key={d.id} className="hover:bg-slate-50">
                    <td className="py-2.5 font-semibold text-slate-800">{d.name}</td>
                    <td className="py-2.5 text-right text-emerald-700 font-medium">₹{d.income.toLocaleString()}</td>
                    <td className="py-2.5 text-right text-rose-700 font-medium">₹{d.expenses.toLocaleString()}</td>
                    <td className="py-2.5 text-right font-bold text-slate-900">₹{d.balance.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2 mb-4">
            <Clock className="w-4 h-4 text-amber-700" />
            Recent System Activities
          </h2>
          <div className="space-y-2.5 max-h-72 overflow-y-auto">
            {recent.length === 0 ? (
              <p className="text-xs text-slate-500">No recent activities logged yet.</p>
            ) : (
              recent.map((a: any) => (
                <div key={a.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200/60 flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-semibold text-slate-800">
                      <span className="uppercase text-[10px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 mr-1.5">
                        {a.module}
                      </span>
                      {a.action} — {a.details || "Action recorded"}
                    </p>
                    <p className="text-[11px] text-slate-500 mt-0.5">By {a.actor}</p>
                  </div>
                  <span className="text-[10px] text-slate-400 font-mono shrink-0">
                    {a.created_at ? new Date(a.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : ""}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
