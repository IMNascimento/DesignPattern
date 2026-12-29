import assert from "node:assert/strict";
import { AppSettings, PrototypeRegistry, StyleFactory, clone, deep, settings, shallow, type Document } from "./editor.ts";

// Singleton
AppSettings.resetForTests();
assert.equal(AppSettings.getInstance(), AppSettings.getInstance());
assert.equal(AppSettings.created, 1);
AppSettings.getInstance().debug = true;
assert.equal(AppSettings.getInstance().debug, true); // estado global: o próximo teste veria true
AppSettings.resetForTests();
assert.equal(AppSettings.getInstance().debug, false);
assert.equal(settings, settings);

// Prototype
const doc: Document = {
  name: "modelo",
  meta: { autor: "x" },
  sections: [
    { title: "a", paragraphs: ["1"] },
    { title: "b", paragraphs: ["2"] },
    { title: "c", paragraphs: ["3"] },
  ],
};
const sh = shallow(doc);
sh.sections[0]!.paragraphs.push("novo");
assert.ok(doc.sections[0]!.paragraphs.includes("novo")); // raso vaza
const dp = deep(doc);
const cl = clone(doc);
dp.sections[1]!.paragraphs.push("x");
cl.sections[2]!.paragraphs.push("y");
assert.ok(!doc.sections[1]!.paragraphs.includes("x") && !doc.sections[2]!.paragraphs.includes("y"));
assert.deepEqual(deep(doc), clone(doc));
const reg = new PrototypeRegistry();
reg.register("m", doc);
const d1 = reg.create("m");
const d2 = reg.create("m");
d1.meta["k"] = 1;
assert.ok(!("k" in d2.meta));

// Flyweight
const f = new StyleFactory();
const styles = Array.from({ length: 1000 }, (_, i) => f.get("Inter", 10 + (i % 4) * 2, ["preto", "cinza", "azul"][i % 3]!, i % 2 === 1));
assert.equal(f.size, 12);
assert.equal(new Set(styles).size, 12);
assert.equal(f.get("Inter", 10, "preto", false), f.get("Inter", 10, "preto", false));
assert.ok(Object.isFrozen(styles[0]));
console.log("ok: todos os testes de TypeScript passaram");
