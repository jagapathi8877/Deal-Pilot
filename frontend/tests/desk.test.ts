import { expect, it } from "vitest";
import { modules, money, months, pipeline } from "../src/lib/desk";
import trace from "../src/lib/walkthrough.json";
it("keeps the 13 modules and the PDF reference figures", () => {
  expect(modules).toHaveLength(13);
  expect(months[3].revenue - months[3].cost).toBeCloseTo(10.5);
  expect(pipeline[4][1]).toBe(18);
});
it("shows paise as Indian rupees and distinguishes the two quote versions", () => {
  expect(money(45000000)).toBe("₹4,50,000");
  expect(trace.turns[5].owner_quote?.cost_paise).toBe(42500000);
  expect(trace.turns[6].reply).toContain("manager decision");
});
