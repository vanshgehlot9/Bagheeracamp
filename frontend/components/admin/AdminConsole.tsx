"use client"

import { useState, useEffect } from "react"
import {
  Activity, Bed, ReceiptText, Users, UtensilsCrossed, Package,
  BookOpen, Truck, BellRing, MessageSquare, ShieldCheck,
  LogOut, Menu as MenuIcon, Clock, Building, ChevronRight, Lock
} from "lucide-react"
import { toast } from "sonner"
import { apiFetch, apiUrl, AuthUser, hasPermission } from "@/lib/api"
import { auth } from "@/lib/firebase"
import { signInWithEmailAndPassword } from "firebase/auth"
import AdminOverview from "@/components/admin/AdminOverview"
import ReservationsBoard from "@/components/admin/ReservationsBoard"
import BillingBoard from "@/components/admin/BillingBoard"
import GuestsBoard from "@/components/admin/GuestsBoard"
import KitchenRecipesBoard from "@/components/admin/KitchenRecipesBoard"
import GroceryInventoryBoard from "@/components/admin/GroceryInventoryBoard"
import DepartmentLedgerBoard from "@/components/admin/DepartmentLedgerBoard"
import SuppliersPurchasesBoard from "@/components/admin/SuppliersPurchasesBoard"
import ServicesSafarisBoard from "@/components/admin/ServicesSafarisBoard"
import WhatsAppBoard from "@/components/admin/WhatsAppBoard"
import StaffRolesBoard from "@/components/admin/StaffRolesBoard"

const TABS = [
  { id: "overview", label: "Overview", icon: Activity, perms: ["dashboard:view"] },
  { id: "reservations", label: "Reservations & Rooms", icon: Bed, perms: ["reservations:view"] },
  { id: "billing", label: "Billing & Folios", icon: ReceiptText, perms: ["billing:manage", "reservations:view"] },
  { id: "guests", label: "Guest Directory", icon: Users, perms: ["guests:manage", "reservations:view"] },
  { id: "kitchen", label: "Kitchen & Recipes", icon: UtensilsCrossed, perms: ["kitchen:view", "kitchen:order", "recipes:manage"] },
  { id: "inventory", label: "Grocery Inventory", icon: Package, perms: ["inventory:view"] },
  { id: "ledger", label: "Department Ledger", icon: BookOpen, perms: ["ledger:view_dept", "ledger:view_all"] },
  { id: "suppliers", label: "Suppliers & Purchases", icon: Truck, perms: ["suppliers:view"] },
  { id: "services", label: "Room Service & Safaris", icon: BellRing, perms: ["services:manage"] },
  { id: "whatsapp", label: "WhatsApp Hub", icon: MessageSquare, perms: ["whatsapp:view"] },
  { id: "staff", label: "Staff, Roles & Audit", icon: ShieldCheck, perms: ["employees:view", "employees:manage"] },
]

export default function AdminConsole() {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [checkingAuth, setCheckingAuth] = useState(true)
  const [activeTab, setActiveTab] = useState("overview")
  const [isSidebarOpen, setIsSidebarOpen] = useState(true)
  const [currentTime, setCurrentTime] = useState("")

  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [loggingIn, setLoggingIn] = useState(false)

  useEffect(() => {
    const updateClock = () => {
      setCurrentTime(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }))
    }
    updateClock()
    const timer = setInterval(updateClock, 1000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    const token = typeof window !== "undefined" ? localStorage.getItem("bagheera_token") : null
    if (!token) {
      setCheckingAuth(false)
      return
    }
    apiFetch<AuthUser>("/api/auth/me")
      .then((u) => setUser(u))
      .catch(() => setUser(null))
      .finally(() => setCheckingAuth(false))
  }, [])

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoggingIn(true)
    try {
      const ident = username.trim()
      let data: any = null

      if (ident.includes("@") && process.env.NEXT_PUBLIC_FIREBASE_API_KEY) {
        try {
          const cred = await signInWithEmailAndPassword(auth, ident, password)
          const idToken = await cred.user.getIdToken()
          const fbRes = await fetch(apiUrl("/api/auth/firebase-login"), {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id_token: idToken }),
          })
          data = await fbRes.json()
          if (!fbRes.ok) throw new Error(data.detail || "Firebase login failed")
        } catch (fbErr: any) {
          // Fallback to local email login only if Firebase Auth itself rejected the credentials
          const fd = new FormData()
          fd.append("username", ident)
          fd.append("password", password)
          const res = await fetch(apiUrl("/api/auth/login"), { method: "POST", body: fd })
          data = await res.json()
          if (!res.ok) throw new Error(fbErr.message || data.detail || "Invalid email or password")
        }
      } else {
        const fd = new FormData()
        fd.append("username", ident)
        fd.append("password", password)
        const res = await fetch(apiUrl("/api/auth/login"), { method: "POST", body: fd })
        data = await res.json()
        if (!res.ok) {
          if (ident.includes("@") && !process.env.NEXT_PUBLIC_FIREBASE_API_KEY) {
            throw new Error("Firebase env vars (NEXT_PUBLIC_FIREBASE_*) are missing in Vercel settings.")
          }
          throw new Error(data.detail || "Invalid username or password")
        }
      }

      localStorage.setItem("bagheera_token", data.access_token)
      setUser(data.user)
      toast.success(`Welcome back, ${data.user.full_name}`)
    } catch (err: any) {
      toast.error(err.message)
    }
    setLoggingIn(false)
  }

  const handleLogout = async () => {
    await fetch(apiUrl("/api/auth/logout"), { method: "POST" }).catch(() => {})
    localStorage.removeItem("bagheera_token")
    setUser(null)
  }

  if (checkingAuth) {
    return (
      <div className="h-screen flex items-center justify-center bg-slate-100/70 text-sm text-slate-500">
        Initialising Bagheera&apos;s Camp ERP...
      </div>
    )
  }

  if (!user) {
    return (
      <div className="min-h-screen bg-slate-100/70 flex items-center justify-center p-4">
        <div className="bg-white border border-slate-200/80 rounded-2xl shadow-sm max-w-md w-full p-8 space-y-6">
          <div className="text-center space-y-2">
            <img src="/bagheera-logo.png" alt="Bagheera's Camp" className="w-20 h-20 rounded-full object-cover mx-auto border-2 border-amber-200 shadow-sm" />
            <h1 className="text-xl font-bold text-slate-900 font-serif">Bagheera&apos;s Camp — Jawai</h1>
            <p className="text-xs text-slate-500 uppercase tracking-wider">ERP &amp; Management Console</p>
          </div>

          <form onSubmit={handleLogin} className="space-y-4 text-xs">
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Username</label>
              <input required value={username} onChange={(e) => setUsername(e.target.value)} placeholder="e.g. admin" className="w-full px-3.5 py-2.5 border border-slate-200 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Password</label>
              <input required type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" className="w-full px-3.5 py-2.5 border border-slate-200 rounded-lg" />
            </div>
            <button disabled={loggingIn} type="submit" className="w-full py-2.5 rounded-lg bg-amber-700 hover:bg-amber-800 text-white font-semibold flex items-center justify-center gap-2 shadow-sm">
              <Lock className="w-4 h-4" />
              {loggingIn ? "Signing In..." : "Sign In to ERP"}
            </button>
          </form>
        </div>
      </div>
    )
  }

  const visibleTabs = TABS.filter((t) => hasPermission(user, ...t.perms))

  return (
    <div className="flex h-screen w-full bg-slate-100/70 text-slate-800 font-sans overflow-hidden antialiased print:h-auto print:overflow-visible print:bg-white">
      {/* Sidebar */}
      <aside className={`h-full bg-white border-r border-slate-200/80 flex flex-col transition-all duration-300 relative z-30 shadow-sm shrink-0 print:hidden ${isSidebarOpen ? "w-64" : "w-20"}`}>
        <div className="h-16 px-4 flex items-center gap-3 border-b border-slate-200/80 bg-white">
          <img src="/bagheera-logo.png" alt="Bagheera's Camp" className="w-10 h-10 rounded-full object-cover shrink-0 border border-amber-200" />
          {isSidebarOpen && (
            <div className="whitespace-nowrap overflow-hidden">
              <h1 className="text-sm font-bold text-slate-900 tracking-tight font-serif truncate">Bagheera&apos;s Camp</h1>
              <p className="text-[10px] text-slate-500 font-medium tracking-wider uppercase">Management Console</p>
            </div>
          )}
        </div>

        <div className="flex-1 overflow-y-auto py-4 px-3 space-y-1">
          {visibleTabs.map((tab) => {
            const isActive = activeTab === tab.id
            const Icon = tab.icon
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-xs font-medium transition-all group ${
                  isActive
                    ? "bg-amber-50 text-amber-900 font-semibold border-l-4 border-amber-700 shadow-2xs"
                    : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                }`}
              >
                <Icon className={`w-4 h-4 shrink-0 ${isActive ? "text-amber-700" : "text-slate-400 group-hover:text-slate-600"}`} />
                {isSidebarOpen && <span className="truncate">{tab.label}</span>}
              </button>
            )
          })}
        </div>

        <div className="p-3 border-t border-slate-200/80 bg-slate-50/50 space-y-2">
          {isSidebarOpen && (
            <div className="px-3 py-2 rounded-lg bg-white border border-slate-200/80 flex items-center justify-between">
              <div className="min-w-0">
                <p className="text-xs font-semibold text-slate-800 truncate">{user.full_name}</p>
                <p className="text-[10px] text-slate-500 truncate">{user.role_display}</p>
              </div>
              <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
            </div>
          )}
          <button onClick={handleLogout} className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-slate-600 text-xs font-medium hover:bg-rose-50 hover:text-rose-700 transition-all">
            <LogOut className="w-4 h-4 shrink-0" />
            {isSidebarOpen && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 h-full flex flex-col relative overflow-hidden bg-slate-100/60 print:h-auto print:overflow-visible print:bg-white">
        <header className="h-16 flex items-center justify-between px-6 bg-white border-b border-slate-200/80 z-20 shrink-0 print:hidden">
          <div className="flex items-center gap-4">
            <button onClick={() => setIsSidebarOpen(!isSidebarOpen)} className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-600">
              <MenuIcon className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Building className="w-3.5 h-3.5 text-slate-400" />
              <span className="font-medium text-slate-700">Bagheera&apos;s Camp</span>
              <ChevronRight className="w-3 h-3 text-slate-300" />
              <span className="font-semibold text-slate-900 bg-slate-100 px-2.5 py-0.5 rounded-md">
                {TABS.find((t) => t.id === activeTab)?.label}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden sm:flex items-center gap-2 px-3 py-1 rounded-md bg-slate-50 border border-slate-200 text-xs text-slate-600 font-mono">
              <Clock className="w-3.5 h-3.5 text-slate-400" />
              <span>{currentTime}</span>
            </div>
            <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-xs text-emerald-700 font-medium">
              <span className="w-2 h-2 rounded-full bg-emerald-500" />
              <span>System Online</span>
            </div>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto p-6 md:p-8 print:overflow-visible print:p-0">
          <div className="max-w-7xl mx-auto">
            {activeTab === "overview" && <AdminOverview />}
            {activeTab === "reservations" && <ReservationsBoard />}
            {activeTab === "billing" && <BillingBoard />}
            {activeTab === "guests" && <GuestsBoard />}
            {activeTab === "kitchen" && <KitchenRecipesBoard />}
            {activeTab === "inventory" && <GroceryInventoryBoard />}
            {activeTab === "ledger" && <DepartmentLedgerBoard user={user} />}
            {activeTab === "suppliers" && <SuppliersPurchasesBoard />}
            {activeTab === "services" && <ServicesSafarisBoard />}
            {activeTab === "whatsapp" && <WhatsAppBoard />}
            {activeTab === "staff" && <StaffRolesBoard />}
          </div>
        </div>
      </main>
    </div>
  )
}
