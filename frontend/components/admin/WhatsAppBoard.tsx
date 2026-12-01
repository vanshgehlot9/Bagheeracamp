"use client"

import { useState, useEffect } from "react"
import { MessageSquare, Send, Settings, FileText, CheckCircle2 } from "lucide-react"
import { toast } from "sonner"
import { apiFetch } from "@/lib/api"

export default function WhatsAppBoard() {
  const [config, setConfig] = useState<any>(null)
  const [templates, setTemplates] = useState<any[]>([])
  const [messages, setMessages] = useState<any[]>([])
  const [sendForm, setSendForm] = useState({ mobile: "", guest_name: "", body: "" })

  const loadAll = async () => {
    try {
      const [cfgRes, msgList] = await Promise.all([
        apiFetch("/api/admin/whatsapp/config"),
        apiFetch("/api/admin/whatsapp/messages"),
      ])
      setConfig(cfgRes.config)
      setTemplates(cfgRes.templates || [])
      setMessages(msgList)
    } catch (err: any) { toast.error(err.message) }
  }

  useEffect(() => { loadAll() }, [])

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiFetch("/api/admin/whatsapp/config", { method: "PUT", body: JSON.stringify(config) })
      toast.success("Bagheera's Camp WhatsApp configuration saved")
    } catch (err: any) { toast.error(err.message) }
  }

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const res = await apiFetch("/api/admin/whatsapp/send", { method: "POST", body: JSON.stringify(sendForm) })
      toast.success(`Message logged (${res.delivery_status})`)
      setSendForm({ mobile: "", guest_name: "", body: "" })
      loadAll()
    } catch (err: any) { toast.error(err.message) }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 font-serif">WhatsApp Business Hub — Bagheera&apos;s Camp</h1>
          <p className="text-xs text-slate-500 mt-1">Independent WhatsApp Cloud API integration, automated booking/check-in templates &amp; guest conversations.</p>
        </div>
        <span className={`px-3 py-1 rounded-full text-xs font-semibold border ${
          config?.api_token_configured ? "bg-emerald-50 text-emerald-700 border-emerald-200" : "bg-amber-50 text-amber-800 border-amber-200"
        }`}>
          {config?.api_token_configured ? "Cloud API Token Active" : "Local Queue Mode (Set WHATSAPP_ACCESS_TOKEN in .env)"}
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Send Message & Conversations */}
        <div className="lg:col-span-2 bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-amber-700" /> Guest Conversations &amp; Quick Send
          </h2>
          <form onSubmit={handleSend} className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs bg-slate-50 p-3 rounded-xl border border-slate-200/60">
            <input required placeholder="Guest Mobile *" value={sendForm.mobile} onChange={(e) => setSendForm({ ...sendForm, mobile: e.target.value })} className="px-3 py-2 border rounded-lg bg-white" />
            <input placeholder="Guest Name" value={sendForm.guest_name} onChange={(e) => setSendForm({ ...sendForm, guest_name: e.target.value })} className="px-3 py-2 border rounded-lg bg-white" />
            <button type="submit" className="px-4 py-2 rounded-lg bg-amber-700 text-white font-semibold flex items-center justify-center gap-1.5">
              <Send className="w-3.5 h-3.5" /> Send WhatsApp
            </button>
            <textarea required rows={2} placeholder="Message body..." value={sendForm.body} onChange={(e) => setSendForm({ ...sendForm, body: e.target.value })} className="sm:col-span-3 px-3 py-2 border rounded-lg bg-white" />
          </form>

          <div className="space-y-2.5 max-h-96 overflow-y-auto">
            {messages.map((m) => (
              <div key={m.id} className={`p-3 rounded-xl border text-xs ${m.direction === "outbound" ? "bg-amber-50/50 border-amber-200/80 ml-6" : "bg-slate-50 border-slate-200 mr-6"}`}>
                <div className="flex justify-between font-semibold text-slate-700 mb-1">
                  <span>{m.guest_name} ({m.wa_id}) · {m.direction.toUpperCase()}</span>
                  <span className="text-[10px] uppercase px-2 py-0.5 rounded-full bg-white border">{m.delivery_status}</span>
                </div>
                <p className="text-slate-800">{m.body}</p>
              </div>
            ))}
            {messages.length === 0 && <p className="text-xs text-slate-400 text-center py-8">No WhatsApp messages logged yet.</p>}
          </div>
        </div>

        {/* Config & Templates */}
        <div className="space-y-6">
          {config && (
            <form onSubmit={handleSaveConfig} className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-3 text-xs">
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2"><Settings className="w-4 h-4 text-amber-700" /> Independent Credentials</h2>
              <input placeholder="Business Name" value={config.business_name} onChange={(e) => setConfig({ ...config, business_name: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
              <input placeholder="Phone Number ID" value={config.phone_number_id} onChange={(e) => setConfig({ ...config, phone_number_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
              <input placeholder="WABA ID" value={config.waba_id} onChange={(e) => setConfig({ ...config, waba_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
              <input placeholder="Webhook Verify Token" value={config.verify_token} onChange={(e) => setConfig({ ...config, verify_token: e.target.value })} className="w-full px-3 py-2 border rounded-lg" />
              <label className="flex items-center gap-2"><input type="checkbox" checked={config.auto_reply_enabled} onChange={(e) => setConfig({ ...config, auto_reply_enabled: e.target.checked })} /> Enable Auto-Replies (MENU / SAFARI / HELP)</label>
              <button type="submit" className="w-full py-2 rounded-lg bg-amber-700 text-white font-semibold">Save Settings</button>
            </form>
          )}

          <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2"><FileText className="w-4 h-4 text-amber-700" /> Active Templates</h2>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {templates.map((t) => (
                <div key={t.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200/60 text-[11px]">
                  <p className="font-bold text-slate-900">{t.name}</p>
                  <p className="text-slate-600 mt-0.5">{t.body_text}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
