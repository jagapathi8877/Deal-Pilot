"use client";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { money } from "../lib/desk";

type Row = Record<string, unknown>;
type Props = { module: string; token: string; rows: Row[]; role: string };
export function DeskActions({ module, token, rows, role }: Props) {
  const client = useQueryClient();
  const [ref, setRef] = useState("");
  const [day, setDay] = useState("2027-02-14");
  const [scope, setScope] = useState("Traditional floral decoration");
  const [value, setValue] = useState("");
  const [target, setTarget] = useState("");
  async function api(path: string, body?: unknown) {
    const res = await fetch("/api/" + path, {
      method: body ? "POST" : "GET",
      headers: {
        Authorization: "Bearer " + token,
        "Content-Type": "application/json",
      },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) throw Error((await res.json()).detail || "Action failed");
    return res.json();
  }
  async function act(path: string, body: unknown) {
    try {
      await api(path, body);
      await client.invalidateQueries();
      toast.success("Saved");
    } catch (e) {
      toast.error(String(e));
    }
  }
  const vendor = module === "Vendors";
  const partner = role === "vendor";
  const compare = useQuery<Row[]>({
    queryKey: ["supplier-comparison", token, day],
    enabled: vendor,
    queryFn: () => api("vendor-quotes?service=decoration&day=" + day),
  });
  const requests = useQuery<Row[]>({
    queryKey: ["rfqs", token, module],
    enabled: vendor || partner,
    queryFn: () => api("procurement"),
  });
  async function download(id: string) {
    const r = await fetch("/api/quotes/" + id + "/pdf", {
      headers: { Authorization: "Bearer " + token },
    });
    if (!r.ok) {
      toast.error("Could not generate the quotation");
      return;
    }
    const a = document.createElement("a");
    const url = URL.createObjectURL(await r.blob());
    a.href = url;
    a.download = "quotation-" + id + ".pdf";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }
  if (module === "Packages")
    return (
      <div>
        {rows.map((r) => (
          <div className="row" key={String(r.id)}>
            <span>
              Quotation v{String(r.version)} · {money(Number(r.selling_paise))}
            </span>
            <Button onClick={() => download(String(r.id))}>
              Download customer PDF
            </Button>
          </div>
        ))}
      </div>
    );
  if (module === "Operations")
    return (
      <div>
        {rows
          .filter((r) => r.state === "proposed")
          .map((r) => (
            <div className="row" key={String(r.id)}>
              <span>{String(r.scope_label)}</span>
              <Button onClick={() => act("tasks/" + r.id + "/approve", {})}>
                Approve assignment
              </Button>
            </div>
          ))}
      </div>
    );
  if (!vendor && !partner) return null;
  return (
    <div style={{ marginTop: 22 }}>
      {vendor && (
        <>
          <h2>Supplier quotations</h2>
          <label>
            Event date
            <input
              type="date"
              value={day}
              onChange={(e) => setDay(e.target.value)}
            />
          </label>
          {compare.data?.map((r) => (
            <div className="row" key={String(r.id)}>
              <span>
                {String(r.name)} · {String(r.scope_label)}
              </span>
              <strong>{money(Number(r.amount_paise))}</strong>
            </div>
          ))}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void act("procurement", {
                vendor_id: target,
                event_date: day,
                scope,
                deadline: new Date(Date.now() + 86400000).toISOString(),
              });
            }}
          >
            <label>
              Approved vendor
              <select
                required
                value={target}
                onChange={(e) => setTarget(e.target.value)}
              >
                <option value="">Select vendor</option>
                {Array.from(
                  new Map(rows.map((r) => [String(r.id), r])).values(),
                ).map((r) => (
                  <option value={String(r.id)} key={String(r.id)}>
                    {String(r.name)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Requested service
              <input
                value={scope}
                required
                onChange={(e) => setScope(e.target.value)}
              />
            </label>
            <Button>Request quote · due in 24 hours</Button>
          </form>
        </>
      )}
      {partner && (
        <>
          <label>
            Supplier reference
            <input value={ref} onChange={(e) => setRef(e.target.value)} />
          </label>
          <label>
            Quoted price in rupees
            <input
              type="number"
              min="1"
              value={value}
              onChange={(e) => setValue(e.target.value)}
            />
          </label>
        </>
      )}
      {requests.data?.map((r) => (
        <div className="row" key={String(r.id)}>
          <span>
            {String(r.scope_label)} · {String(r.event_date)} · {String(r.state)}
          </span>
          {partner && r.state === "requested" && (
            <Button
              disabled={!ref || !value}
              onClick={() =>
                act("procurement/" + r.id, {
                  amount_paise: Math.round(Number(value) * 100),
                  available: true,
                  valid_until: new Date(Date.now() + 86400000).toISOString(),
                  reference: ref,
                })
              }
            >
              Submit quote
            </Button>
          )}
        </div>
      ))}
    </div>
  );
}
