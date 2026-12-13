// ─── Strategy Builder (#/builder, #/builder/<run id>) ───────────────────────
// A Quantman-like form for our own backtests (docs/BUILDER_PLAN_2026-12-13.md): indicators, Entry When /
// Exit When conditions, legs, window; runs on the VM (POST /lab/builder/runs, cloud/api/builder_routes.py)
// on real ICICI Breeze option prices at 2026 costs, and shows our five gates next to the P&L.
// Every completed distinct rule is a logged trial (N in the deflated Sharpe). Research only: no orders.
import { useEffect, useMemo, useRef, useState } from "react";
import { createChart } from "lightweight-charts";
import Shell, { getJson, postJson } from "./Shell.jsx";
import { T } from "./theme.js";

const IND_PARAMS = { supertrend: ["period", "mult"], rsi: ["period"], bb: ["period", "mult"], ema: ["period"], sma: ["period"], atr: ["period"] };
const OP_LABEL = { ">": "is above", "<": "is below", ">=": "≥", "<=": "≤", crosses_above: "crosses above", crosses_below: "crosses below" };
const PAGE = 50;
const rs = v => (v == null ? "—" : `₹${Math.round(v).toLocaleString("en-IN")}`);
const bp = v => (v == null ? "—" : `${v >= 0 ? "+" : ""}${Number(v).toFixed(2)}`);
const tone = v => (v == null || v === 0 ? T.muted : v > 0 ? T.green : T.red);
const clone = x => JSON.parse(JSON.stringify(x));

function operandNames(spec, meta) {
  const out = [...(meta?.price || ["open", "high", "low", "close"])];
  Object.entries(spec.indicators || {}).forEach(([n, ind]) => {
    if (ind.type === "supertrend") out.push(n, `${n}.dir`);
    else if (ind.type === "bb") out.push(`${n}.upper`, `${n}.mid`, `${n}.lower`);
    else out.push(n);
  });
  Object.entries(meta?.daily || {}).forEach(([k, fs]) => (fs.length ? fs.forEach(f => out.push(`${k}.${f}`)) : out.push(k)));
  return out;
}

const toOperand = v => (v !== "" && !isNaN(Number(v)) ? Number(v) : v);

// ── form pieces ─────────────────────────────────────────────────────────────
function Indicators({ spec, set }) {
  const inds = Object.entries(spec.indicators || {});
  const upd = (old, name, ind) => {
    const next = {};
    Object.entries(spec.indicators).forEach(([k, v]) => { if (k === old) next[name] = ind; else next[k] = v; });
    set({ ...spec, indicators: next });
  };
  const del = k => { const n = { ...spec.indicators }; delete n[k]; set({ ...spec, indicators: n }); };
  const add = () => { let i = 1; while (spec.indicators[`ind${i}`]) i++; set({ ...spec, indicators: { ...spec.indicators, [`ind${i}`]: { type: "ema", period: 20 } } }); };
  return (
    <div>
      <div className="q-label">Indicators</div>
      {inds.map(([name, ind]) => (
        <div key={name} className="q-row" style={{ gap: 6, marginTop: 6, flexWrap: "wrap", alignItems: "center" }}>
          <input className="q-input" style={{ width: 90 }} defaultValue={name} onBlur={e => e.target.value && e.target.value !== name && upd(name, e.target.value, ind)} />
          <select className="q-input" value={ind.type} onChange={e => upd(name, name, { type: e.target.value, period: ind.period || 14, ...(IND_PARAMS[e.target.value].includes("mult") ? { mult: ind.mult || 2 } : {}) })}>
            {Object.keys(IND_PARAMS).map(t => <option key={t}>{t}</option>)}
          </select>
          {IND_PARAMS[ind.type].map(p => (
            <label key={p} className="q-muted" style={{ fontSize: 12 }}>{p}{" "}
              <input className="q-input" style={{ width: 64 }} type="number" step={p === "mult" ? 0.1 : 1} value={ind[p] ?? ""}
                     onChange={e => upd(name, name, { ...ind, [p]: Number(e.target.value) })} />
            </label>
          ))}
          <button className="q-btn ghost" onClick={() => del(name)}>✕</button>
        </div>
      ))}
      <button className="q-btn ghost" style={{ marginTop: 6 }} onClick={add}>+ Add indicator</button>
    </div>
  );
}

function Conditions({ label, group, onChange, names, tint }) {
  const key = Object.keys(group || { all: [] })[0] || "all";
  const items = (group || {})[key] || [];
  const flat = items.every(c => Array.isArray(c));
  const setItems = xs => onChange({ [key]: xs });
  return (
    <div style={{ borderLeft: `3px solid ${tint}`, paddingLeft: 10, marginTop: 14 }}>
      <div className="q-row" style={{ gap: 8, alignItems: "center" }}>
        <div className="q-label" style={{ margin: 0 }}>{label}</div>
        <select className="q-input" value={key} onChange={e => onChange({ [e.target.value]: items })}>
          <option value="all">ALL of (AND)</option><option value="any">ANY of (OR)</option>
        </select>
      </div>
      {!flat && <div className="q-banner amber" style={{ marginTop: 6 }}>Nested groups: edit them in the JSON view.</div>}
      {flat && items.map((c, i) => (
        <div key={i} className="q-row" style={{ gap: 6, marginTop: 6, flexWrap: "wrap", alignItems: "center" }}>
          <input className="q-input" list="bld-ops" style={{ width: 130 }} value={c[0]} onChange={e => { const x = clone(items); x[i][0] = toOperand(e.target.value); setItems(x); }} />
          <select className="q-input" value={c[1]} onChange={e => { const x = clone(items); x[i][1] = e.target.value; setItems(x); }}>
            {Object.entries(OP_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <input className="q-input" list="bld-ops" style={{ width: 130 }} value={c[2]} onChange={e => { const x = clone(items); x[i][2] = toOperand(e.target.value); setItems(x); }} />
          <button className="q-btn ghost" onClick={() => setItems(items.filter((_, j) => j !== i))}>✕</button>
        </div>
      ))}
      {flat && <button className="q-btn ghost" style={{ marginTop: 6 }} onClick={() => setItems([...items, ["close", ">", names[4] || "close"]])}>+ Condition</button>}
    </div>
  );
}

function Legs({ spec, set }) {
  const legs = spec.legs || [];
  const upd = (i, k, v) => { const x = clone(legs); x[i][k] = v; if (k === "kind" && v === "future") { delete x[i].right; delete x[i].sl_pct; delete x[i].tp_pct; delete x[i].trail_pct; }
    if (x[i][k] === null) delete x[i][k]; if (k === "kind" && v === "option") x[i].right = "CE"; set({ ...spec, legs: x }); };
  return (
    <div style={{ marginTop: 14 }}>
      <div className="q-label">Legs (1 lot = NIFTY 65 / BANKNIFTY 30)</div>
      {legs.map((l, i) => (
        <div key={i} className="q-row" style={{ gap: 6, marginTop: 6, flexWrap: "wrap", alignItems: "center" }}>
          <select className="q-input" value={l.action} onChange={e => upd(i, "action", e.target.value)}><option>buy</option><option>sell</option></select>
          <select className="q-input" value={l.kind || "option"} onChange={e => upd(i, "kind", e.target.value)}><option>option</option><option>future</option></select>
          {(l.kind || "option") === "option" && <>
            <select className="q-input" value={l.right} onChange={e => upd(i, "right", e.target.value)}><option>CE</option><option>PE</option></select>
            <label className="q-muted" style={{ fontSize: 12 }}>ATM±{" "}<input className="q-input" style={{ width: 54 }} type="number" value={l.strike_offset || 0} onChange={e => upd(i, "strike_offset", Number(e.target.value))} /></label>
            <select className="q-input" value={l.expiry || "current"} onChange={e => upd(i, "expiry", e.target.value)}><option value="current">current week</option><option value="next">next week</option><option value="monthly">monthly</option></select>
            <label className="q-muted" style={{ fontSize: 12 }}>SL %{" "}<input className="q-input" style={{ width: 58 }} type="number" value={l.sl_pct ?? ""} onChange={e => upd(i, "sl_pct", e.target.value === "" ? null : Number(e.target.value))} /></label>
            <label className="q-muted" style={{ fontSize: 12 }}>TP %{" "}<input className="q-input" style={{ width: 58 }} type="number" value={l.tp_pct ?? ""} onChange={e => upd(i, "tp_pct", e.target.value === "" ? null : Number(e.target.value))} /></label>
            <label className="q-muted" style={{ fontSize: 12 }} title="Each X% the premium moves in your favour moves the SL Y% of the entry premium (needs SL %)">trail X/Y %{" "}
              <input className="q-input" style={{ width: 50 }} type="number" value={l.trail_pct?.[0] ?? ""} placeholder="X"
                     onChange={e => upd(i, "trail_pct", e.target.value === "" ? null : [Number(e.target.value), l.trail_pct?.[1] ?? 10])} />
              <input className="q-input" style={{ width: 50 }} type="number" value={l.trail_pct?.[1] ?? ""} placeholder="Y"
                     onChange={e => upd(i, "trail_pct", e.target.value === "" ? null : [l.trail_pct?.[0] ?? 20, Number(e.target.value)])} /></label>
          </>}
          <label className="q-muted" style={{ fontSize: 12 }}>lots{" "}<input className="q-input" style={{ width: 54 }} type="number" min={1} value={l.lots || 1} onChange={e => upd(i, "lots", Number(e.target.value))} /></label>
          <button className="q-btn ghost" disabled={legs.length < 2} onClick={() => set({ ...spec, legs: legs.filter((_, j) => j !== i) })}>✕</button>
        </div>
      ))}
      {legs.length < 4 && <button className="q-btn ghost" style={{ marginTop: 6 }} onClick={() => set({ ...spec, legs: [...legs, { action: "buy", kind: "option", right: "CE", strike_offset: 0, expiry: "current", lots: 1 }] })}>+ Leg</button>}
    </div>
  );
}

function Form({ spec, set, meta }) {
  const names = useMemo(() => operandNames(spec, meta), [spec, meta]);
  const w = spec.window || { first: "09:18", last: "15:00", square_off: "15:15" };
  const [json, setJson] = useState(null);
  return (
    <div className="q-card">
      <datalist id="bld-ops">{names.map(n => <option key={n} value={n} />)}</datalist>
      <div className="q-row" style={{ gap: 8, flexWrap: "wrap", alignItems: "center" }}>
        <input className="q-input" style={{ minWidth: 240, fontFamily: T.sans }} value={spec.name || ""} onChange={e => set({ ...spec, name: e.target.value })} placeholder="Rule name" />
        <select className="q-input" value={spec.underlying} onChange={e => set({ ...spec, underlying: e.target.value })}><option>NIFTY</option><option>BANKNIFTY</option></select>
        <select className="q-input" value={spec.timeframe} onChange={e => set({ ...spec, timeframe: Number(e.target.value) })}><option value={3}>3 min</option><option value={5}>5 min</option></select>
        <button className="q-btn ghost" onClick={() => setJson(json == null ? JSON.stringify(spec, null, 2) : null)}>{json == null ? "JSON view" : "Form view"}</button>
      </div>
      {json != null ? (
        <div style={{ marginTop: 12 }}>
          <textarea className="q-input" style={{ width: "100%", minHeight: 360 }} value={json} onChange={e => setJson(e.target.value)} />
          <button className="q-btn" style={{ marginTop: 6 }} onClick={() => { try { set(JSON.parse(json)); setJson(null); } catch (e) { alert(`Not valid JSON: ${e.message}`); } }}>Apply JSON</button>
        </div>
      ) : <>
        <div style={{ marginTop: 14 }}><Indicators spec={spec} set={set} /></div>
        <Conditions label="Entry When" group={spec.entry} names={names} tint={T.green} onChange={g => set({ ...spec, entry: g })} />
        <Conditions label="Exit When" group={spec.exit} names={names} tint={T.red} onChange={g => set({ ...spec, exit: g })} />
        <div className="q-row" style={{ gap: 10, marginTop: 14, flexWrap: "wrap", alignItems: "center" }}>
          {[["first", "Entries from"], ["last", "until"], ["square_off", "square-off"]].map(([k, lab]) => (
            <label key={k} className="q-muted" style={{ fontSize: 12 }}>{lab}{" "}
              <input className="q-input" type="time" value={w[k]} onChange={e => set({ ...spec, window: { ...w, [k]: e.target.value } })} /></label>
          ))}
          <select className="q-input" value={spec.days || "all"} onChange={e => set({ ...spec, days: e.target.value })}>
            <option value="all">all days</option><option value="skip_expiry">skip expiry days</option><option value="expiry_only">expiry days only</option>
          </select>
          <label className="q-muted" style={{ fontSize: 12 }}>trades/day{" "}<input className="q-input" style={{ width: 54 }} type="number" min={1} max={5} value={spec.max_trades_per_day || 1} onChange={e => set({ ...spec, max_trades_per_day: Number(e.target.value) })} /></label>
          <label className="q-muted" style={{ fontSize: 12 }}>index stop × daily ATR{" "}<input className="q-input" style={{ width: 64 }} type="number" step={0.05} value={spec.index_stop_atr ?? ""} placeholder="off"
                 onChange={e => { const s = { ...spec }; if (e.target.value === "") delete s.index_stop_atr; else s.index_stop_atr = Number(e.target.value); set(s); }} /></label>
          <label className="q-muted" style={{ fontSize: 12 }} title="Once the index has moved trigger x daily ATR in your favour, the stop locks keep x that move">index trail: trigger × ATR{" "}
            <input className="q-input" style={{ width: 60 }} type="number" step={0.1} value={spec.index_trail?.trigger_atr ?? ""} placeholder="off"
                   onChange={e => { const s = { ...spec }; if (e.target.value === "") delete s.index_trail; else s.index_trail = { keep: 0.5, ...s.index_trail, trigger_atr: Number(e.target.value) }; set(s); }} />
            {" "}keep{" "}
            <input className="q-input" style={{ width: 60 }} type="number" step={0.05} value={spec.index_trail?.keep ?? ""} disabled={!spec.index_trail}
                   onChange={e => set({ ...spec, index_trail: { ...spec.index_trail, keep: Number(e.target.value) } })} /></label>
        </div>
        <Legs spec={spec} set={set} />
      </>}
    </div>
  );
}

// ── results ─────────────────────────────────────────────────────────────────
function Equity({ points }) {
  const ref = useRef(null);
  useEffect(() => {
    if (!ref.current || !points?.length) return undefined;
    const c = createChart(ref.current, {
      width: ref.current.clientWidth, height: 260,
      layout: { background: { color: T.surface }, textColor: T.muted, fontFamily: T.sans },
      grid: { vertLines: { color: T.border }, horzLines: { color: T.border } },
      rightPriceScale: { borderColor: T.border }, timeScale: { borderColor: T.border },
    });
    const s = c.addLineSeries({ color: T.blue, lineWidth: 2, title: "₹ at 1 lot" });
    const m = new Map(); points.forEach(p => m.set(p.t, p.rs));
    s.setData([...m.entries()].sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([time, value]) => ({ time, value })));
    c.timeScale().fitContent();
    const ro = new ResizeObserver(() => ref.current && c.applyOptions({ width: ref.current.clientWidth }));
    ro.observe(ref.current);
    return () => { ro.disconnect(); c.remove(); };
  }, [points]);
  return <div ref={ref} style={{ width: "100%" }} />;
}

function Gates({ g, n }) {
  if (!g) return null;
  const rows = [
    ["G1", "Profit factor 2019–23 > 1.15", g.disc?.pf?.toFixed(2)],
    ["G2", "Sharpe 2019–23 > 0.60", g.disc?.sh?.toFixed(2)],
    ["G3", "Beats random entries (95th pct, index move)", `${bp(g.placebo_real)} vs ${bp(g.placebo_p95)} bps`],
    ["G4", "2024–26 net > 0 (seen years)", `${bp(g.seen?.net)} bps, n ${g.seen?.n}`],
    ["G5", `Deflated Sharpe > 0.50 (N ${n})`, g.dsr?.toFixed(3)],
  ];
  return (
    <table className="q-table">
      <thead><tr><th>Gate</th><th>Test</th><th>Value</th><th>Result</th></tr></thead>
      <tbody>{rows.map(([k, lab, v]) => (
        <tr key={k}><td>{k}</td><td className="w">{lab}</td><td>{v ?? "—"}</td>
          <td><span className={`q-pill ${g[k] ? "green" : "red"}`}>{g[k] ? "pass" : "fail"}</span></td></tr>
      ))}</tbody>
    </table>
  );
}

function Result({ r }) {
  const [page, setPage] = useState(0);
  const g = r.gates;
  const pages = Math.max(1, Math.ceil(r.trades.length / PAGE));
  return <>
    <div className="q-card">
      <div className="q-row" style={{ gap: 10, alignItems: "center", flexWrap: "wrap" }}>
        <h2 className="q-h" style={{ margin: 0, fontSize: 18 }}>{r.name} · {r.underlying}</h2>
        {g && <span className={`q-pill ${g.pass ? "green" : "red"}`}>{g.pass ? "passes all five gates" : "fails"}</span>}
        <span className="q-muted">{r.window?.[0]} → {r.window?.[1]} · {r.signals} signals · {r.n_trades} priced trades
          {r.missing && Object.keys(r.missing).length > 0 && ` · not priced: ${Object.entries(r.missing).map(([k, v]) => `${v} ${k}`).join(", ")}`}</span>
      </div>
      <div className="q-banner blue" style={{ marginTop: 10 }}>
        A backtest is research, not a pass: going to paper needs a written pre-registration. 2024–26 has been seen. This run is trial {r.n_trials} in the deflated Sharpe.
      </div>
      <div className="q-stats" style={{ marginTop: 12 }}>
        <div className="q-stat"><div className="q-label">Net, ₹ at 1 lot</div><div className="v" style={{ color: tone(r.rupees_total) }}>{rs(r.rupees_total)}</div><div className="s">after 2026 charges + spread</div></div>
        <div className="q-stat"><div className="q-label">Quantman-style (no costs)</div><div className="v">{rs(r.gross_rupees_total)}</div></div>
        <div className="q-stat"><div className="q-label">Net / trade 2019–23</div><div className="v" style={{ color: tone(g?.disc?.net) }}>{bp(g?.disc?.net)} bps</div></div>
        <div className="q-stat"><div className="q-label">Net / trade 2024–26</div><div className="v" style={{ color: tone(g?.seen?.net) }}>{bp(g?.seen?.net)} bps</div></div>
      </div>
    </div>
    <div className="q-card"><div className="q-label" style={{ marginBottom: 8 }}>The five gates</div><Gates g={g} n={r.n_trials} /></div>
    <div className="q-card"><div className="q-label" style={{ marginBottom: 8 }}>Equity, ₹ at 1 lot (after costs)</div><Equity points={r.equity} /></div>
    <div className="q-card">
      <div className="q-label" style={{ marginBottom: 8 }}>By year (bps of index per trade; ₹ at 1 lot)</div>
      <div className="q-scroll"><table className="q-table">
        <thead><tr><th>Year</th><th>Trades</th><th>Net / trade</th><th>PF</th><th>Net ₹</th><th>No-cost ₹</th><th></th></tr></thead>
        <tbody>{r.by_year.map(y => (
          <tr key={y.year}><td>{y.year}</td><td>{y.n}</td><td style={{ color: tone(y.net) }}>{bp(y.net)}</td><td>{y.pf == null ? "—" : Number(y.pf).toFixed(2)}</td>
            <td style={{ color: tone(y.rupees) }}>{rs(y.rupees)}</td><td>{rs(y.gross_rupees)}</td><td>{y.seen && <span className="q-pill amber">seen</span>}</td></tr>
        ))}</tbody>
      </table></div>
    </div>
    <div className="q-card">
      <div className="q-label" style={{ marginBottom: 8 }}>Trades</div>
      <div className="q-scroll"><table className="q-table">
        <thead><tr><th>Day</th><th>#</th><th>Signal</th><th>Exit</th><th>Why</th><th>Index</th><th>Legs</th><th>Net bps</th><th>₹</th></tr></thead>
        <tbody>{r.trades.slice(page * PAGE, page * PAGE + PAGE).map((t, i) => (
          <tr key={i}><td>{t.d}</td><td>{t.n}</td><td>{t.entry}</td><td>{t.exit}</td><td>{t.reason}</td><td>{t.idx_in} → {t.idx_out}</td>
            <td className="w" style={{ fontSize: 12 }}>{t.legs.map(l => `${l.contract} ${l.p0}→${l.p1}${l.how !== t.reason ? ` (${l.how})` : ""}`).join("; ")}</td>
            <td style={{ color: tone(t.net_bps) }}>{bp(t.net_bps)}</td><td style={{ color: tone(t.rupees) }}>{rs(t.rupees)}</td></tr>
        ))}</tbody>
      </table></div>
      <div className="q-row" style={{ gap: 8, marginTop: 10, alignItems: "center" }}>
        <button className="q-btn" disabled={page === 0} onClick={() => setPage(p => p - 1)}>Prev</button>
        <span className="q-muted">Page {page + 1} of {pages}</span>
        <button className="q-btn" disabled={page >= pages - 1} onClick={() => setPage(p => p + 1)}>Next</button>
      </div>
    </div>
  </>;
}

function Status({ run, onFetch, onSkip, busy }) {
  const s = run?.status || {};
  if (!run) return null;
  if (s.state === "needs_fetch") return (
    <div className="q-banner amber">
      {s.message}. Fetching them from ICICI Breeze takes about {s.est_minutes} min and needs today's ICICI login (chip, top right).
      <div className="q-row" style={{ gap: 8, marginTop: 8 }}>
        <button className="q-btn primary" disabled={busy} onClick={onFetch}>Fetch and run</button>
        <button className="q-btn ghost" disabled={busy} onClick={onSkip}>Run without them</button>
      </div>
    </div>
  );
  if (s.state === "fetching") return (
    <div className="q-banner blue">Fetching option prices: {s.done || 0} of {s.total}{s.eta_s ? `, about ${Math.ceil(s.eta_s / 60)} min left` : ""}.
      <div className="q-bar" style={{ marginTop: 8 }}><div style={{ width: `${(100 * (s.done || 0)) / (s.total || 1)}%`, height: "100%", background: T.blue, borderRadius: 99 }} /></div></div>
  );
  if (s.state === "error") return <div className="q-banner red">{s.message}</div>;
  if (s.state && s.state !== "done") return <div className="q-banner blue">{s.message || s.state}…</div>;
  return null;
}

export default function BuilderPage({ hash }) {
  const [meta, setMeta] = useState(null);
  const [spec, setSpec] = useState(null);
  const [runs, setRuns] = useState([]);
  const [run, setRun] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  const rid = (hash || "").split("/")[2] || "";

  const loadRuns = () => getJson("/lab/builder/runs").then(d => d && setRuns(d.runs));
  useEffect(() => { getJson("/lab/builder/meta").then(m => { setMeta(m); if (m) setSpec(s => s || clone(m.presets[0].spec)); }); loadRuns(); }, []);
  useEffect(() => {
    if (!rid) return undefined;
    let stop = false, t;
    const poll = () => getJson(`/lab/builder/runs/${rid}`).then(d => {
      if (stop || !d) return;
      setRun(d);
      if (["done", "error", "needs_fetch"].includes(d.status?.state)) { loadRuns(); return; }
      t = setTimeout(poll, 2500);
    });
    poll();
    return () => { stop = true; clearTimeout(t); };
  }, [rid, tick]);
  const shown = run && run.id === rid ? run : null;

  const start = async () => {
    setErr(""); setBusy(true);
    try { const d = await postJson("/lab/builder/runs", { spec }); window.location.hash = `#/builder/${d.id}`; }
    catch (e) { setErr(e.message); } finally { setBusy(false); }
  };
  const fetchRun = async (skip = false) => {
    setErr(""); setBusy(true);
    try { await postJson(`/lab/builder/runs/${rid}/fetch${skip ? "?skip=true" : ""}`); setTick(x => x + 1); }
    catch (e) { setErr(e.message); } finally { setBusy(false); }
  };

  return (
    <Shell active="builder">
      <div className="q-row q-between" style={{ alignItems: "flex-end", flexWrap: "wrap", gap: 12, marginBottom: 18 }}>
        <div>
          <h1 className="q-h" style={{ margin: 0 }}>Strategy Builder</h1>
          <div className="q-muted">
            NIFTY / BANKNIFTY rules on real option prices{meta?.window ? ` (${meta.window[0]} → ${meta.window[1]})` : ""}, 2026 costs, our five gates.
            {meta && ` Trials so far: ${meta.trials.base} + ${meta.trials.builder_rules} builder rules.`}
          </div>
        </div>
        {meta && (
          <select className="q-input" defaultValue="" onChange={e => { const p = meta.presets.find(x => x.id === e.target.value); if (p) setSpec(clone(p.spec)); }} style={{ minWidth: 320 }}>
            <option value="" disabled>Start from a preset…</option>
            {meta.presets.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}
          </select>
        )}
      </div>
      {!meta && <div className="q-card q-empty">Loading the builder…</div>}
      {spec && <Form spec={spec} set={setSpec} meta={meta} />}
      {spec && (
        <div className="q-row" style={{ gap: 10, alignItems: "center", margin: "4px 0 16px" }}>
          <button className="q-btn primary" disabled={busy} onClick={start}>Run backtest</button>
          {err && <span style={{ color: T.red }}>{err}</span>}
        </div>
      )}
      <Status run={shown} onFetch={() => fetchRun(false)} onSkip={() => fetchRun(true)} busy={busy} />
      {shown?.result && shown.status?.state === "done" && <Result key={shown.id} r={shown.result} />}
      {runs.length > 0 && (
        <div className="q-card">
          <div className="q-label" style={{ marginBottom: 8 }}>Recent runs</div>
          <table className="q-table"><tbody>{runs.map(x => (
            <tr key={x.id} style={{ cursor: "pointer" }} onClick={() => { window.location.hash = `#/builder/${x.id}`; }}>
              <td>{x.id.slice(0, 15)}</td><td className="w">{x.name}</td><td>{x.underlying}</td><td>{x.state}</td>
              <td>{x.n_trades ?? ""}</td><td>{x.passed == null ? "" : <span className={`q-pill ${x.passed ? "green" : "red"}`}>{x.passed ? "pass" : "fail"}</span>}</td>
              <td><button className="q-btn ghost" onClick={e => { e.stopPropagation(); getJson(`/lab/builder/runs/${x.id}`).then(d => d && setSpec(d.spec)); }}>Load rule</button></td>
            </tr>
          ))}</tbody></table>
        </div>
      )}
    </Shell>
  );
}
