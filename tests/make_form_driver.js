/* Execute app.js against a DOM test double of the Make notes form; no browser needed.
   The form is rendered for one note type (data-chosen). Picking another type card must open that
   type's form, and a card left ticked by a reload or Back must be set back to the form shown. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function classes() {
  const names = new Set();
  return {
    names,
    add: name => names.add(name),
    remove: name => names.delete(name),
    toggle: (name, on) => { if (on === undefined ? !names.has(name) : on) names.add(name); else names.delete(name); },
    contains: name => names.has(name),
  };
}

function listening(target) {
  target.listeners = {};
  target.addEventListener = (type, handler) => { (target.listeners[type] = target.listeners[type] || []).push(handler); };
  target.fire = type => (target.listeners[type] || []).forEach(handler => handler({ target, preventDefault() {} }));
  return target;
}

const group = { querySelectorAll: () => cards };
const cards = [];
const radios = ["concise_handdrawn", "answer_copy"].map(value => {
  const card = { classList: classes() };
  cards.push(card);
  return listening({ value, checked: false, closest: selector => (selector === ".choice-card" ? card : group), card });
});
const [concise, answer] = radios;
answer.checked = true;                      // the browser restored an earlier tick over the page as rendered
answer.card.classList.add("on");

const form = {
  dataset: {},
  getAttribute: name => (name === "data-chosen" ? "concise_handdrawn" : null),
  querySelectorAll: selector => (selector === "input[type=radio][name=note_type]" ? radios : []),
  querySelector: selector => (selector === "input[name=category]" ? { value: "foundation" } : null),
};
const opened = [];
const win = listening({ location: { search: "", pathname: "/new", hash: "", assign: url => opened.push(url) } });
const doc = listening({
  body: listening({}),
  querySelector: () => null,
  getElementById: () => null,
  querySelectorAll: selector => {
    if (selector === "form[data-make-form][data-chosen]") return [form];
    if (selector === ".choice-card input[type=radio]") return radios;
    return [];
  },
});
const context = vm.createContext({
  document: doc, window: win, history: { replaceState() {} }, URLSearchParams, Event: class {},
  localStorage: { getItem: () => null, setItem() {} }, setTimeout: () => 1,
});
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), context);

// 1. On load the ticked card is the type whose form is on the page.
assert.equal(concise.checked, true);
assert.equal(answer.checked, false);
assert.ok(concise.card.classList.contains("on") && !answer.card.classList.contains("on"));
assert.deepEqual(opened, []);

// 2. Picking the answer copy card opens the answer copy form.
concise.checked = false;
answer.checked = true;
answer.fire("change");
assert.deepEqual(opened, ["/new?category=foundation&type=answer_copy"]);

// 3. Back to this page (kept in the browser's memory, answer copy still ticked): set back again.
win.fire("pageshow");
assert.equal(concise.checked, true);
assert.equal(answer.checked, false);
assert.ok(concise.card.classList.contains("on") && !answer.card.classList.contains("on"));

// 4. Picking the type already on the page opens nothing.
concise.fire("change");
assert.equal(opened.length, 1);
console.log("ok");
