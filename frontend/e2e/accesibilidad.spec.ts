import { test, expect, Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const API = "http://localhost:8000";
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function mockApi(page: Page) {
  await page.route(`${API}/api/v1/**`, (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: "{}" }),
  );
  await page.route(`${API}/api/v1/threat-intel*`, (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        intel: [],
        stats: { total_threats: 0, active_campaigns: 0, users_affected: 0, countries_monitored: 0 },
        loading: false,
        error: null,
      }),
    }),
  );
  await page.route(`${API}/api/v1/reportes/publico/listar*`, (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: "[]" }),
  );
  await page.route(`${API}/api/v1/scan-history*`, (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: "[]" }),
  );
}

async function preparar(page: Page, conOnboarding = false) {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mockApi(page);
  if (!conOnboarding) {
    await page.addInitScript(() => {
      localStorage.setItem("agielshield_onboarding_done", "1");
      localStorage.setItem("agielshield_simple_mode", "1");
    });
  }
}

async function auditar(page: Page, nombre: string) {
  await page.waitForTimeout(900);
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  const graves = violations.filter((v) => v.impact === "critical" || v.impact === "serious");
  if (graves.length > 0) {
    const detalle = graves
      .map((v) => {
        const nodos = v.nodes.slice(0, 4).map((n) => "    " + n.target.join(" ")).join("\n");
        return `[${v.impact}] ${v.id}: ${v.help}\n${nodos}`;
      })
      .join("\n");
    console.log(`\n=== ${nombre}: ${graves.length} violaciones graves ===\n${detalle}\n`);
  }
  expect(graves, `${nombre} tiene ${graves.length} violaciones graves`).toEqual([]);
}

test.describe("Accesibilidad WCAG 2.2 AA", () => {
  test("Onboarding", async ({ page }) => {
    await preparar(page, true);
    await page.goto("/");
    await expect(page.getByRole("dialog", { name: /Bienvenida a AgielShield/i })).toBeVisible();
    await auditar(page, "Onboarding");
  });

  test("Inicio (invitado)", async ({ page }) => {
    await preparar(page);
    await page.goto("/");
    await expect(page.getByText(/Protege tus cuentas/i).first()).toBeVisible({ timeout: 10000 });
    await auditar(page, "Inicio");
  });

  test("Modal de inicio de sesion", async ({ page }) => {
    await preparar(page);
    await page.goto("/");
    await page.getByRole("button", { name: /Acceder \/ Registrarse/i }).click();
    await expect(page.getByRole("dialog", { name: /Autenticaci/i })).toBeVisible();
    await auditar(page, "Login");
  });

  test("Modal de registro", async ({ page }) => {
    await preparar(page);
    await page.goto("/");
    await page.getByRole("button", { name: /Acceder \/ Registrarse/i }).click();
    await page.getByRole("button", { name: /Registrate aqui/i }).click();
    await expect(page.locator("#auth-nombre")).toBeVisible();
    await auditar(page, "Registro");
  });

  test("Resultado compartido (solo lectura)", async ({ page }) => {
    await preparar(page);
    const payload = {
      score: 87,
      level: "HIGH",
      explanation: "El dominio imita a un banco y pide datos de la tarjeta.",
      recommendations: ["No ingreses datos", "Verifica el dominio oficial"],
      indicators: ["Dominio sospechoso"],
      t: "url",
    };
    const codificado = Buffer.from(JSON.stringify(payload), "utf8").toString("base64url");
    await page.goto(`/?r=${codificado}`);
    await expect(page.getByText(/Reporte compartido/i)).toBeVisible();
    await expect(page.getByText("87%")).toBeVisible();
    await auditar(page, "Resultado compartido");
  });

  for (const ruta of ["/legal/privacidad.html", "/legal/terminos.html", "/legal/aviso.html", "/legal/aviso-pt.html"]) {
    test(`Legal ${ruta}`, async ({ page }) => {
      await preparar(page);
      await page.goto(ruta);
      await expect(page.locator("h1").first()).toBeVisible();
      await auditar(page, ruta);
    });
  }
});