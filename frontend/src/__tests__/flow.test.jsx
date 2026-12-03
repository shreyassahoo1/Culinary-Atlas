/**
 * End-to-end UI test: renders the real React app in jsdom and talks to a REAL Flask + MySQL backend
 * (started separately on ATLAS_API, using the throw-away `culinary_atlas_test` database).
 *   Run through:  ../scripts/run_ui_test.sh
 */
import { render, screen, waitFor, within, cleanup } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { BrowserRouter } from "react-router-dom";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import App from "../App.jsx";
import { AuthProvider } from "../context/AuthContext.jsx";

const API = process.env.ATLAS_API || "http://127.0.0.1:5000";
let cookie = "";
const realFetch = globalThis.fetch;

// Browser-like fetch: rewrites to the Flask server and keeps the session cookie.
globalThis.fetch = async (input, init = {}) => {
  const u = new URL(typeof input === "string" ? input : input.toString());
  const headers = { ...(init.headers || {}) };
  if (cookie) headers.Cookie = cookie;
  const res = await realFetch(`${API}${u.pathname}${u.search}`, { ...init, headers });
  const set = res.headers.getSetCookie?.() || [];
  if (set.length) cookie = set.map((c) => c.split(";")[0]).join("; ");
  return res;
};

const EMAIL = `ui${Date.now()}@example.com`;
const PW = "Masala2026";
const go = (path) => { window.history.pushState({}, "", path); window.dispatchEvent(new PopStateEvent("popstate")); };
const mount = () => render(<BrowserRouter><AuthProvider><App /></AuthProvider></BrowserRouter>);
const apiJson = async (path) => (await fetch(`http://x${path}`)).json();

afterEach(() => cleanup());
beforeAll(() => { window.history.pushState({}, "", "/"); });

describe("Culinary Atlas user journey", () => {
  it("welcome page offers Login and Create Account", async () => {
    mount();
    expect(await screen.findByText("Existing User?")).toBeTruthy();
    expect(screen.getByText("New to Culinary Atlas?")).toBeTruthy();
  });

  it("registers, lands on the dashboard with saved preferences", async () => {
    const user = userEvent.setup();
    go("/register");
    mount();
    await user.type(await screen.findByLabelText(/Full name/i), "Test Diner");
    await user.type(screen.getByLabelText(/E-mail address/i), EMAIL);
    await user.type(screen.getByLabelText(/^Password/i), PW);
    await user.type(screen.getByLabelText(/Confirm password/i), PW);
    await user.selectOptions(screen.getByLabelText(/Dietary preference/i), "Vegetarian");
    await user.selectOptions(screen.getByLabelText(/Allergen to avoid/i), "Milk");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: /Create Account/i }));
    expect(await screen.findByText("Welcome back, Test Diner")).toBeTruthy();
    expect(screen.getByText("Vegetarian")).toBeTruthy();
    expect(screen.getByText("Milk")).toBeTruthy();
  });

  it("dropdown lists only the backend-filtered dishes; search + View Dish shows full details", async () => {
    const user = userEvent.setup();
    go("/discover");
    mount();
    await screen.findByText("Discover India's Culinary Heritage");
    const expected = (await apiJson("/api/dishes/filtered")).dishes.map((d) => d.dish_name);
    expect(expected.length).toBeGreaterThan(0);
    await waitFor(() => expect(document.getElementById("discover-dish")).toBeTruthy());
    const box = document.getElementById("discover-dish");
    await user.click(box);
    const opts = within(await screen.findByRole("listbox")).getAllByRole("option");
    expect(opts.map((o) => o.querySelector("span").textContent)).toEqual(expected);

    // typing only filters; there is no way to submit arbitrary text
    await user.type(box, "zzz-not-a-dish");
    expect(screen.getByText(/No available dish matches/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "View Dish" }).disabled).toBe(true);

    await user.clear(box);
    await user.type(box, expected[0].slice(0, 4));
    await user.click(within(screen.getByRole("listbox")).getAllByRole("option")[0]);
    await user.click(screen.getByRole("button", { name: "View Dish" }));

    expect(await screen.findByRole("heading", { level: 1, name: expected[0] })).toBeTruthy();
    const id = window.location.pathname.split("/").pop();
    const detail = await apiJson(`/api/dishes/${id}`);
    const rowsShown = (await screen.findAllByRole("row")).length - 1;
    expect(rowsShown).toBe(detail.ingredients.length);
    expect(screen.getAllByText(detail.state.state_name, { exact: false }).length).toBeGreaterThan(0);
    expect(screen.getAllByText(detail.state.capital, { exact: false }).length).toBeGreaterThan(0);
    expect(screen.getAllByText(detail.state.primary_language, { exact: false }).length).toBeGreaterThan(0);
    expect(screen.getAllByText(detail.state.geographic_region, { exact: false }).length).toBeGreaterThan(0);
    expect(screen.getAllByText(detail.cuisine.staple_grain, { exact: false }).length).toBeGreaterThan(0);
    expect(screen.getAllByText(detail.cuisine.cooking_style, { exact: false }).length).toBeGreaterThan(0);
    expect(screen.getAllByText(String(detail.recipe.total_time), { exact: false }).length).toBeGreaterThan(0);
    expect(screen.getAllByText(detail.heritage.source_name).length).toBeGreaterThan(0);
    expect(screen.getByText(/Your dietary alert/i)).toBeTruthy();
  });

  it("shows a restricted message for a dish hidden by the allergen setting (direct URL)", async () => {
    const listed = new Set((await apiJson("/api/dishes/filtered?diet=Any")).dishes.map((d) => d.dish_id));
    const hiddenId = [201, 202, 203, 204, 205, 206, 207, 208, 209, 210, 211, 212, 213, 214, 215].find((i) => !listed.has(i));
    go(`/dishes/${hiddenId}`);
    mount();
    expect(await screen.findByText("Restricted result")).toBeTruthy();
    expect(screen.queryByText("Ingredients")).toBeNull();
  });

  it("updates preferences on the same account, logs out and logs back in with them restored", async () => {
    const user = userEvent.setup();
    go("/profile/preferences");
    mount();
    await user.selectOptions(await screen.findByLabelText(/Allergen to avoid/i), "Fish");
    await user.click(screen.getByRole("button", { name: /Save Preferences/i }));
    expect(await screen.findByText(/preferences have been saved/i)).toBeTruthy();

    await user.click(screen.getByRole("button", { name: /Logout/i }));
    expect(await screen.findByText("Existing User?")).toBeTruthy();

    cookie = ""; // "closing the browser": cookie gone, only MySQL remembers the account
    cleanup(); go("/"); mount();
    await user.click(await screen.findByText("Existing User?"));
    await user.type(await screen.findByLabelText(/E-mail address/i), EMAIL);
    await user.type(screen.getByLabelText(/^Password/i), PW);
    await user.click(screen.getByRole("button", { name: /^Login$/ }));
    expect(await screen.findByText("Welcome back, Test Diner")).toBeTruthy();
    expect(screen.getByText("Fish")).toBeTruthy();
    expect(screen.getByText("Vegetarian")).toBeTruthy();
  });

  it("wrong password shows a friendly error", async () => {
    const user = userEvent.setup();
    await user.click(screen.queryByRole("button", { name: /Logout/i }) || document.body);
    cookie = ""; cleanup(); go("/login"); mount();
    await user.type(await screen.findByLabelText(/E-mail address/i), EMAIL);
    await user.type(screen.getByLabelText(/^Password/i), "Wrong12345");
    await user.click(screen.getByRole("button", { name: /^Login$/ }));
    expect(await screen.findByText(/Incorrect e-mail or password/i)).toBeTruthy();
  });
});
