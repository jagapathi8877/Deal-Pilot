"use client";
import { useEffect, useState } from "react";
import { createBrowserClient } from "@supabase/ssr";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { create } from "zustand";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { toast, Toaster } from "sonner";
import {
  Flower2,
  LayoutDashboard,
  Users,
  MapPin,
  CalendarDays,
  Package,
  Handshake,
  ChartColumn,
  Wallet,
  ListChecks,
  CreditCard,
  ShieldCheck,
  Activity,
  Settings as Cog,
} from "lucide-react";
import {
  BarChart,
  Bar,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from "recharts";
import FullCalendar from "@fullcalendar/react";
import dayGridPlugin from "@fullcalendar/daygrid";
import { Button } from "../components/ui/button";
import { modules, money, months, pipeline } from "../lib/desk";
import { DeskActions } from "../components/desk-actions";
import trace from "../lib/walkthrough.json";

const icons = [
  LayoutDashboard,
  Users,
  MapPin,
  CalendarDays,
  Package,
  Handshake,
  ChartColumn,
  Wallet,
  ListChecks,
  CreditCard,
  ShieldCheck,
  Activity,
  Cog,
];
const useNav = create<{ module: string; choose: (v: string) => void }>(
  (set) => ({ module: "Overview", choose: (module) => set({ module }) }),
);
type Row = Record<string, unknown>;
function fmt(k: string, v: unknown): string {
  if (v == null) return "—";
  if (k.endsWith("_paise")) return money(Number(v));
  if (Array.isArray(v)) return v.map((x) => fmt("", x)).join(", ");
  if (typeof v === "object")
    return Object.entries(v as Row)
      .map(([a, b]) => a.replaceAll("_", " ") + " · " + fmt(a, b))
      .join(" / ");
  return String(v);
}
function Table({ rows }: { rows: Row[] }) {
  if (!rows.length) return <p>No records yet.</p>;
  const cols = Object.keys(rows[0]);
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c}>{c.replaceAll("_", " ")}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={String(r.id ?? i)}>
              {cols.map((c) => (
                <td key={c}>{fmt(c, r[c])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Sample() {
  const [stage, select] = useState(0);
  const s = trace.turns[stage];
  return (
    <>
      <div className="grid metrics">
        {[
          ["Customer enquiries", "186"],
          ["Confirmed bookings", "18"],
          ["Contracted revenue", "₹42.80L"],
          ["Package contribution", "₹10.50L"],
        ].map(([k, v]) => (
          <div className="panel metric" key={k}>
            <span className="label">{k}</span>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <div className="grid twocol">
        <section className="panel">
          <h2>Revenue and expenditure</h2>
          <small>Illustrative monthly figures in ₹ lakh</small>
          <div style={{ height: 240, marginTop: 20 }}>
            <ResponsiveContainer>
              <BarChart data={months}>
                <XAxis dataKey="name" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Bar
                  dataKey="revenue"
                  name="Contracted revenue"
                  fill="#285c4a"
                />
                <Bar dataKey="cost" name="Direct costs" fill="#b9bea9" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="panel">
          <h2>Sales pipeline</h2>
          {pipeline.map(([k, v]) => (
            <div className="row" key={k}>
              <span>{k}</span>
              <strong>{v}</strong>
            </div>
          ))}
        </section>
      </div>
      <section className="panel" style={{ marginTop: 18 }}>
        <div className="row">
          <h2>Kadiyam family walkthrough</h2>
          <select
            aria-label="Walkthrough stage"
            value={stage}
            onChange={(e) => select(Number(e.target.value))}
          >
            {trace.turns.map((r, i) => (
              <option key={i} value={i}>
                Stage {r.stage} of 10
              </option>
            ))}
          </select>
        </div>
        <p className="chat">{s.customer}</p>
        <p>{s.reply}</p>
        <small>{s.agents.join(" → ")}</small>
        {s.owner_quote && (
          <div className="row">
            <span>Owner view · direct cost</span>
            <strong>{money(s.owner_quote.cost_paise)}</strong>
          </div>
        )}
      </section>
    </>
  );
}
const loginSchema = z.object({ email: z.email(), password: z.string().min(1) });
function Desk() {
  const [sb] = useState(() =>
    createBrowserClient(
      process.env.NEXT_PUBLIC_SUPABASE_URL!,
      process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!,
    ),
  );
  const [token, setToken] = useState("");
  const [mode, setMode] = useState<"sample" | "desk">("sample");
  const { module, choose } = useNav();
  const client = useQueryClient();
  const { register, handleSubmit } = useForm<{
    email: string;
    password: string;
  }>();
  const [partner, setPartner] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const { data } = sb.auth.onAuthStateChange((_event, s) => {
      setToken(s?.access_token ?? "");
      client.clear();
      if (s) setMode("desk");
    });
    return () => data.subscription.unsubscribe();
  }, [sb, client]);
  async function api(path: string, body?: unknown) {
    const r = await fetch("/api/" + path, {
      method: body ? "POST" : "GET",
      headers: {
        Authorization: "Bearer " + token,
        "Content-Type": "application/json",
      },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!r.ok) throw Error((await r.json()).detail ?? "Request failed");
    return r.json();
  }
  const me = useQuery({
    queryKey: ["me", token],
    queryFn: () => api("me"),
    enabled: !!token && mode === "desk",
    retry: false,
  });
  const partnerRole =
    me.data?.role === "vendor" || me.data?.role === "venue_manager";
  const data = useQuery({
    queryKey: ["desk", token, module, partnerRole],
    queryFn: () =>
      api(partnerRole ? "partner" : "desk/" + module.toLowerCase()),
    enabled: !!me.data && mode === "desk",
    retry: false,
  });
  useEffect(() => {
    if (!me.data || !token) return;
    void sb.realtime.setAuth(token);
    const ch = sb
      .channel("dealpilot:" + me.data.business, { config: { private: true } })
      .on(
        "broadcast",
        { event: "refresh" },
        () => void client.invalidateQueries({ queryKey: ["desk"] }),
      )
      .subscribe((status) => {
        if (status === "SUBSCRIBED")
          void client.invalidateQueries({ queryKey: ["desk"] });
      });
    return () => {
      void sb.removeChannel(ch);
    };
  }, [sb, me.data, token, client]);
  async function signIn(values: { email: string; password: string }) {
    if (!loginSchema.safeParse(values).success) {
      toast.error("Enter your email and password.");
      return;
    }
    setBusy(true);
    try {
      const { error } = await sb.auth.signInWithPassword(values);
      if (error) toast.error(error.message);
    } finally {
      setBusy(false);
    }
  }
  async function change(path: string, body: unknown) {
    try {
      await api(path, body);
      await client.invalidateQueries({ queryKey: ["desk"] });
      toast.success("Saved");
    } catch (e) {
      toast.error(String(e));
    }
  }
  const sample = mode === "sample";
  const title = sample
    ? "Business overview"
    : !token
      ? "Owner sign-in"
      : partnerRole
        ? "Partner workspace"
        : module;
  return (
    <div className="frame">
      <aside className="rail">
        <div className="brand">
          <Flower2 className="mark" size={28} />
          DealPilot AI
        </div>
        <nav>
          {(sample || !token
            ? ["Overview"]
            : partnerRole
              ? ["Partner"]
              : modules
          ).map((n, i) => {
            const Icon = icons[i];
            return (
              <button
                key={n}
                className={module === n ? "active" : ""}
                onClick={() => choose(n)}
              >
                <Icon size={16} />
                {n}
              </button>
            );
          })}
        </nav>
        <div className="foot">
          Godavari Events
          <br />
          Morampudi · Rajahmundry
        </div>
      </aside>
      <main className="main">
        <div className="top">
          <span>Godavari Events / Owner Desk</span>
          <div className="actions">
            <Button
              onClick={() => {
                setMode(sample ? "desk" : "sample");
                choose("Overview");
              }}
            >
              {sample ? "Open Owner Desk" : "PDF demo"}
            </Button>
            {token && (
              <Button onClick={() => sb.auth.signOut()}>Sign out</Button>
            )}
          </div>
        </div>
        <header className="hero">
          <div className="eyebrow">
            {sample
              ? "PDF demonstration · illustrative records"
              : "Business command centre"}
          </div>
          <h1>{title}</h1>
        </header>
        {sample ? (
          <Sample />
        ) : !token ? (
          <form className="panel login" onSubmit={handleSubmit(signIn)}>
            <h2>Sign in to Godavari Events</h2>
            <label>
              Email
              <input
                type="email"
                autoComplete="username"
                required
                {...register("email")}
              />
            </label>
            <label>
              Password
              <input
                type="password"
                autoComplete="current-password"
                required
                {...register("password")}
              />
            </label>
            <Button className="primary" disabled={busy}>
              Sign in
            </Button>
          </form>
        ) : me.error || data.error ? (
          <p role="alert">{String(me.error ?? data.error)}</p>
        ) : !data.data ? (
          <p>Loading business records…</p>
        ) : partnerRole ? (
          <>
            <PartnerView role={me.data.role} rows={data.data} change={change} />
            <DeskActions
              module="Partner"
              token={token}
              rows={data.data}
              role={me.data.role}
            />
          </>
        ) : module === "Overview" ? (
          <div className="grid metrics">
            {Object.entries(data.data as Row).map(([k, v]) => (
              <div className="panel metric" key={k}>
                <small>{k.replace("_paise", "").replaceAll("_", " ")}</small>
                <strong>{fmt(k, v)}</strong>
              </div>
            ))}
          </div>
        ) : module === "Settings" ? (
          <PolicyForm
            key={data.data.version}
            initial={data.data}
            save={(body) => change("settings", body)}
          />
        ) : (
          <section className="panel">
            {module === "Calendar" && (
              <FullCalendar
                plugins={[dayGridPlugin]}
                initialView="dayGridMonth"
                height="auto"
                events={data.data.map((r: Row) => ({
                  title: String(r.venue) + " · " + r.status,
                  start: String(r.starts_at),
                  end: String(r.ends_at),
                }))}
              />
            )}
            <Table rows={data.data} />
            <DeskActions
              module={module}
              token={token}
              rows={data.data}
              role={me.data.role}
            />
            {module === "Approvals" && (
              <>
                <label>
                  Partner confirmation reference
                  <input
                    value={partner}
                    onChange={(e) => setPartner(e.target.value)}
                  />
                </label>
                {(data.data as Row[])
                  .filter((r) => r.state === "pending")
                  .map((r) => (
                    <div className="row" key={String(r.id)}>
                      <span>
                        {String(r.kind)} · quote v{String(r.quote_version)} ·{" "}
                        {money(Number(r.amount_paise))}
                      </span>
                      <div className="actions">
                        {me.data.role === "staff" && r.kind === "booking" && (
                          <Button
                            onClick={() =>
                              change("bookings/partner-confirmation/" + r.id, {
                                reference: partner,
                              })
                            }
                          >
                            Record partner confirmation
                          </Button>
                        )}
                        {me.data.role === "owner" &&
                          ["approved", "rejected"].map((decision) => (
                            <Button
                              key={decision}
                              onClick={() =>
                                change("approvals/" + r.id, {
                                  decision,
                                  partner_reference: partner || null,
                                })
                              }
                            >
                              {decision === "approved" ? "Approve" : "Reject"}
                            </Button>
                          ))}
                      </div>
                    </div>
                  ))}
              </>
            )}
          </section>
        )}
      </main>
      <Toaster />
    </div>
  );
}
type PolicyData = {
  version: number;
  permissions: Record<string, boolean>;
  margin: number;
  discount: number;
};
function PolicyForm({
  initial,
  save,
}: {
  initial: PolicyData;
  save: (v: PolicyData) => void;
}) {
  const [v, set] = useState(initial);
  return (
    <form
      className="panel"
      onSubmit={(e) => {
        e.preventDefault();
        save(v);
      }}
    >
      <h2>Policy version {v.version}</h2>
      {Object.entries(v.permissions).map(([k, val]) => (
        <label className="row" key={k}>
          {k.replaceAll("_", " ")}
          <input
            type="checkbox"
            checked={val}
            onChange={(e) =>
              set({
                ...v,
                permissions: { ...v.permissions, [k]: e.target.checked },
              })
            }
          />
        </label>
      ))}
      {(["margin", "discount"] as const).map((k) => (
        <label key={k}>
          {k} (%)
          <input
            type="number"
            min={k === "margin" ? 5 : 0}
            max={k === "margin" ? 35 : 15}
            value={v[k] / 100}
            onChange={(e) => set({ ...v, [k]: Number(e.target.value) * 100 })}
          />
        </label>
      ))}
      <Button className="primary">Save policy</Button>
    </form>
  );
}
function PartnerView({
  role,
  rows,
  change,
}: {
  role: string;
  rows: Row[];
  change: (p: string, b: unknown) => void;
}) {
  const [day, setDay] = useState("");
  const [ref, setRef] = useState("");
  return (
    <section className="panel">
      <Table rows={rows} />
      <label>
        Supplier reference
        <input value={ref} onChange={(e) => setRef(e.target.value)} />
      </label>
      {role === "venue_manager" && (
        <input
          aria-label="Availability date"
          type="date"
          value={day}
          onChange={(e) => setDay(e.target.value)}
        />
      )}{" "}
      {rows.map((r, i) => (
        <div className="row" key={i}>
          <span>{String(r.name ?? r.scope_label)}</span>
          {(role === "vendor"
            ? ["accepted", "declined"]
            : ["available", "unavailable"]
          ).map((state) => (
            <Button
              key={state}
              onClick={() =>
                change("partner/" + r.id, {
                  state,
                  day: day || null,
                  reference: ref,
                })
              }
            >
              {state}
            </Button>
          ))}
        </div>
      ))}
    </section>
  );
}
export default function Page() {
  const [client] = useState(() => new QueryClient());
  return (
    <QueryClientProvider client={client}>
      <Desk />
    </QueryClientProvider>
  );
}
