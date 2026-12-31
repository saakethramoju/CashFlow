"""A floating calculator. While it is open, clicking a number on the page adds it."""
import streamlit as st

HTML = '<button type="button" title="Add up numbers by clicking them on the page">Calculator</button>'

CSS = """
button { width: 100%; padding: .45rem .75rem; font: inherit; color: var(--st-text-color); cursor: pointer;
         background: transparent; border: 1px solid var(--st-border-color); border-radius: .5rem; }
button:hover { border-color: var(--st-primary-color); color: var(--st-primary-color); }
"""

JS = r"""
const NUMBER = /[-\u2212]?\$?\d[\d,]*(?:\.\d+)?%?/g

// ---- The math: + - * / ^ ( ) and %, and loan(amount, yearly rate, months). Nothing else can run. ----

function calculate(text) {
  const tokens = text.replace(/[$\s]/g, (c) => c === "$" ? "" : " ").replace(/\u00d7/g, "*").replace(/\u00f7/g, "/")
    .replace(/\u2212/g, "-").match(/\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.?\d*|\.\d+|[a-z]+|\S/gi) || []
  let at = 0
  const take = (t) => tokens[at] === t && ++at
  const need = (t) => { if (!take(t)) throw new Error() }
  function sum() {
    let x = product()
    for (;;) if (take("+")) x += product(); else if (take("-")) x -= product(); else return x
  }
  function product() {
    let x = signed()
    for (;;) if (take("*")) x *= signed(); else if (take("/")) x /= signed(); else return x
  }
  function signed() { return take("-") ? -signed() : take("+") ? signed() : power() }
  function power() {
    let x = value()
    while (take("%")) x /= 100
    return take("^") ? x ** signed() : x
  }
  function value() {
    if (take("(")) { const x = sum(); need(")"); return x }
    if ((tokens[at] || "").toLowerCase() === "loan") {
      at++; need("("); const amount = sum(); need(","); const rate = sum() / 12; need(","); const months = sum(); need(")")
      return rate ? amount * rate / (1 - (1 + rate) ** -months) : amount / months
    }
    const token = tokens[at++]
    if (!/^[\d.]/.test(token || "")) throw new Error()
    return Number(token.replace(/,/g, ""))
  }
  const x = sum()
  if (at < tokens.length || !Number.isFinite(x)) throw new Error()
  return x
}

function shown(x) {
  return x.toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: Math.abs(x) < 1 ? 4 : 2})
}

// ---- Finding the number that was clicked ----

function clean(text) { return text.replace(/[$,]/g, "").replace("\u2212", "-") }

function numberAt(x, y) {
  let node, offset
  if (document.caretPositionFromPoint) {
    const p = document.caretPositionFromPoint(x, y)
    if (p) [node, offset] = [p.offsetNode, p.offset]
  } else if (document.caretRangeFromPoint) {  // Safari
    const p = document.caretRangeFromPoint(x, y)
    if (p) [node, offset] = [p.startContainer, p.startOffset]
  }
  if (!node || node.nodeType !== Node.TEXT_NODE) return null
  for (const m of node.data.matchAll(NUMBER)) {
    if (offset < m.index || offset > m.index + m[0].length) continue
    const range = document.createRange()
    range.setStart(node, m.index); range.setEnd(node, m.index + m[0].length)
    const box = [...range.getClientRects()].find((r) => x >= r.left - 3 && x <= r.right + 3 && y >= r.top - 3 && y <= r.bottom + 3)
    if (box) return {text: clean(m[0]), box}
  }
  return null
}

function selectedCells(table) {  // tables are pictures, with a hidden copy of the cells for screen readers
  return [...table.querySelectorAll('[role="gridcell"][aria-selected="true"]')].map((c) => c.textContent.trim())
    .filter((t) => /^[-\u2212]?\$?\d[\d,]*(\.\d+)?%?$/.test(t)).map(clean)
}

// ---- The window ----

function build() {
  const panel = document.createElement("div")
  panel.id = "cashflow-calculator"
  panel.hidden = true
  panel.setAttribute("role", "region")
  panel.setAttribute("aria-label", "Calculator")
  panel.innerHTML = `
    <style>
      #cashflow-calculator { position: fixed; right: 24px; bottom: 24px; width: 300px; z-index: 999999; padding: 14px;
        box-sizing: border-box; font: 14px/1.4 var(--font); color: var(--text); background: var(--back);
        border: 1px solid var(--line); border-radius: 12px; box-shadow: 0 8px 30px rgb(0 0 0 / .35); }
      #cashflow-calculator[hidden] { display: none; }
      #cashflow-calculator header { display: flex; justify-content: space-between; align-items: center; font-weight: 600;
        cursor: move; touch-action: none; user-select: none; }
      #cashflow-calculator p { margin: 4px 0 10px; opacity: .75; font-size: 13px; }
      #cashflow-calculator textarea { width: 100%; box-sizing: border-box; resize: none; padding: 8px; font: inherit; color: inherit;
        background: var(--field); border: 1px solid var(--line); border-radius: 8px; }
      #cashflow-calculator output { display: block; min-height: 34px; margin: 8px 0; font-size: 24px; font-weight: 600;
        text-align: right; overflow-wrap: anywhere; }
      #cashflow-calculator div { display: grid; grid-template-columns: repeat(6, 1fr); gap: 6px; }
      #cashflow-calculator div + div { grid-template-columns: repeat(4, 1fr); margin-top: 6px; }
      #cashflow-calculator button { padding: 6px 0; font: inherit; color: inherit; background: transparent; cursor: pointer;
        border: 1px solid var(--line); border-radius: 8px; }
      #cashflow-calculator button:hover { border-color: var(--accent); color: var(--accent); }
      #cashflow-calculator header button { width: 28px; padding: 2px 0; }
      body.cashflow-picking [data-testid="stMain"] { cursor: cell; }
      .cashflow-picked { position: fixed; z-index: 999998; pointer-events: none; border-radius: 4px; background: var(--accent);
        opacity: .45; transition: opacity .6s; }
    </style>
    <header><span>Calculator</span><button type="button" data-do="close" aria-label="Close the calculator">\u00d7</button></header>
    <p>Click any number on the page to add it. In a table, drag over several.</p>
    <textarea rows="3" aria-label="Your math" placeholder="Or type, such as 25000 - 2000" spellcheck="false"></textarea>
    <output aria-live="polite"></output>
    <div>${["+", "\u2212", "\u00d7", "\u00f7", "(", ")"].map((s) => `<button type="button" data-add="${s}">${s}</button>`).join("")}</div>
    <div><button type="button" data-do="loan" title="The monthly payment on a loan: amount, yearly rate, months">Loan</button>
      <button type="button" data-do="undo" title="Take back the last thing you added">Undo</button>
      <button type="button" data-do="clear">Clear</button><button type="button" data-do="copy">Copy</button></div>`
  document.body.append(panel)
  const math = panel.querySelector("textarea"), result = panel.querySelector("output"), before = []
  let answer = null

  function update() {
    try { answer = math.value.trim() ? calculate(math.value) : null; result.textContent = answer === null ? "" : shown(answer) }
    catch { answer = null; result.textContent = "\u2026" }  // not finished yet
    math.scrollTop = math.scrollHeight
  }
  function set(text) { before.push(math.value); math.value = text; update() }
  function add(number) {
    const old = math.value.trimEnd()
    set(!old || /[-+*/^(,\u2212\u00d7\u00f7]$/.test(old) ? `${old}${old && !old.endsWith("(") ? " " : ""}${number}` : `${old} + ${number}`)
  }
  function flash(box) {
    const mark = document.createElement("i")
    mark.className = "cashflow-picked"
    mark.style.cssText = `left:${box.left - 3}px;top:${box.top - 1}px;width:${box.width + 6}px;height:${box.height + 2}px;` +
      `--accent:${panel.style.getPropertyValue("--accent")}`
    document.body.append(mark)
    requestAnimationFrame(() => { mark.style.opacity = 0 })
    setTimeout(() => mark.remove(), 700)
  }
  const does = {
    close: () => show(false),
    clear: () => { set(""); math.focus() },
    undo: () => { if (before.length) { math.value = before.pop(); update() } },
    copy: () => answer !== null && navigator.clipboard?.writeText(String(Math.round(answer * 1e6) / 1e6)),
    loan: () => { set("loan(amount, rate%, months)"); math.focus(); math.setSelectionRange(5, 11) },
  }
  function show(open) {
    panel.hidden = !open
    document.body.classList.toggle("cashflow-picking", open)
    if (open) math.focus()
  }

  math.addEventListener("input", update)
  panel.addEventListener("click", (e) => {
    const button = e.target.closest("button")
    if (button?.dataset.do) does[button.dataset.do]()
    if (button?.dataset.add) { set(`${math.value.trimEnd()} ${button.dataset.add} `.trimStart()); math.focus() }
  })
  document.addEventListener("click", (e) => {
    if (panel.hidden || !e.target.closest('[data-testid="stMain"], [role="dialog"]')) return
    if (e.target.closest("button, input, textarea, a, label, summary, [role=button], [data-testid=stDataFrame]")) return
    const found = numberAt(e.clientX, e.clientY)
    if (found) { add(found.text); flash(found.box) }
  }, true)
  let table = null
  document.addEventListener("pointerdown", (e) => { table = panel.hidden ? null : e.target.closest('[data-testid="stMain"] [data-testid="stDataFrame"]') }, true)
  document.addEventListener("pointerup", () => {
    const picked = table
    table = null
    if (picked) setTimeout(() => selectedCells(picked).forEach(add), 400)  // the hidden copy updates a moment later
  }, true)

  const top = panel.querySelector("header")  // drag it out of the way
  top.addEventListener("pointerdown", (e) => {
    if (e.target.closest("button")) return
    const box = panel.getBoundingClientRect(), dx = e.clientX - box.left, dy = e.clientY - box.top
    const move = (m) => {
      panel.style.left = `${Math.max(0, Math.min(innerWidth - box.width, m.clientX - dx))}px`
      panel.style.top = `${Math.max(0, Math.min(innerHeight - box.height, m.clientY - dy))}px`
      panel.style.right = panel.style.bottom = "auto"
    }
    top.setPointerCapture(e.pointerId)
    top.addEventListener("pointermove", move)
    top.addEventListener("pointerup", () => top.removeEventListener("pointermove", move), {once: true})
  })
  return {panel, toggle: () => show(panel.hidden)}
}

export default function ({parentElement}) {
  const calculator = window.cashflowCalculator ||= build()
  const look = getComputedStyle(parentElement.host || parentElement), theme = (name) => look.getPropertyValue(`--st-${name}`)
  for (const [name, value] of Object.entries({
    font: theme("font"), text: theme("text-color"), back: theme("background-color"), field: theme("secondary-background-color"),
    line: theme("border-color"), accent: theme("primary-color")})) calculator.panel.style.setProperty(`--${name}`, value)
  parentElement.querySelector("button").onclick = calculator.toggle
}
"""

calculator = st.components.v2.component("cashflow_calculator", html=HTML, css=CSS, js=JS)


def button():
    """Opens and closes it. It keeps its numbers as you change pages."""
    calculator(key="calculator")
