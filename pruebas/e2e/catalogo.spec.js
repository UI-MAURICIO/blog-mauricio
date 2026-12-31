const { expect, test } = require("@playwright/test");

test("adds a solution, adjusts quantity and carries it to the contact form", async ({ page }) => {
  await page.goto("/catalogo/");
  const firstProduct = page.locator("[data-product-card]").first();
  const productName = await firstProduct.locator("h3").innerText();

  await firstProduct.getByTestId(/^add-to-cart-/).click();

  const drawer = page.getByRole("dialog", { name: /Tu selección comercial/ });
  await expect(drawer).toBeVisible();
  await expect(drawer.locator(".cart-row-title", { hasText: productName })).toBeVisible();
  await drawer.getByRole("button", { name: `Aumentar cantidad de ${productName}` }).click();
  await expect(drawer.locator(".cart-row .quantity-value")).toHaveText("2");

  await drawer.getByRole("link", { name: /Preparar presupuesto completo/ }).click();
  await expect(page).toHaveURL(/\/contacto\/(#presupuesto)?$/);
  await expect(page.locator("[data-budget-summary-items]")).toContainText(productName);
  const selectionValue = await page.locator("[data-budget-selection-input]").inputValue();
  expect(selectionValue).toContain('"quantity":2');
  await expect(page.locator('form[data-budget-form] input[name="csrfmiddlewaretoken"]')).toHaveCount(1);
});

test("opens and closes the accessible packaging lightbox", async ({ page }) => {
  await page.goto("/catalogo/");
  await page.locator(".product-card").first().locator("a.product-image").click();
  await page.getByTestId("product-image").click();

  const lightbox = page.getByRole("dialog", { name: "Vista ampliada de imagen" });
  await expect(lightbox).toBeVisible();
  await expect(lightbox.locator("img")).toHaveAttribute("alt", /.+/);
  await lightbox.getByRole("button", { name: "Cerrar imagen ampliada" }).click();
  await expect(lightbox).not.toBeVisible();
});

test("opens the full-width catalog menu and supports mobile navigation", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Qué hacemos/ }).click();
  await expect(page.getByText("De la idea al sistema.")).toBeVisible();
  const menuBounds = await page.locator("#mega-menu").boundingBox();
  const viewportWidth = await page.evaluate(() => window.innerWidth);
  expect(menuBounds.width).toBeGreaterThanOrEqual(viewportWidth - 1);

  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await page.getByRole("button", { name: "Abrir menú" }).click();
  await expect(page.getByRole("navigation", { name: "Navegación principal" }).getByRole("link", { name: "Journal" })).toBeVisible();

  const cards = await page.locator(".stack-card").evaluateAll((elements) => (
    elements.map((element) => {
      const { top, bottom } = element.getBoundingClientRect();
      return { top, bottom };
    })
  ));
  for (let index = 1; index < cards.length; index += 1) {
    expect(cards[index].top).toBeGreaterThanOrEqual(cards[index - 1].bottom);
  }
});

test("keeps split hero words together on mobile screens", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");

  const word = page.locator(".split-word").filter({ hasText: "merece" });
  await expect(word).toBeVisible();
  const linePositions = await word.locator(".split-char").evaluateAll((letters) => (
    letters.map((letter) => Math.round(letter.offsetTop))
  ));

  expect(new Set(linePositions).size).toBe(1);
});

test("keeps the header within compact desktop and tablet viewports", async ({ page }) => {
  await page.setViewportSize({ width: 1005, height: 800 });
  await page.goto("/panel/iniciar-sesion/");

  await expect(page.getByRole("button", { name: "Abrir menú" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Navegación principal" }).getByRole("link", { name: "Journal" })).toBeHidden();
  expect(await page.evaluate(() => document.documentElement.scrollWidth))
    .toBeLessThanOrEqual(await page.evaluate(() => window.innerWidth));

  await page.getByRole("button", { name: "Abrir menú" }).click();
  await expect(page.getByRole("navigation", { name: "Navegación principal" }).getByRole("link", { name: "Journal" })).toBeVisible();
});

test("keeps public pages and the admin entry inside common viewport widths", async ({ page }) => {
  const routes = [
    "/",
    "/catalogo/",
    "/catalogo/galeria/",
    "/publicaciones/",
    "/proyectos/",
    "/servicios/",
    "/contacto/",
    "/panel/iniciar-sesion/",
    "/admin/login/",
  ];

  for (const width of [390, 768, 1005]) {
    await page.setViewportSize({ width, height: 844 });
    for (const route of routes) {
      await page.goto(route);
      const documentWidth = await page.evaluate(() => document.documentElement.scrollWidth);
      expect(documentWidth, `${route} overflows at ${width}px`).toBeLessThanOrEqual(width);
      if (route === "/admin/login/") {
        const headerDirection = await page.locator("#header").evaluate(
          (header) => getComputedStyle(header).flexDirection,
        );
        expect(headerDirection).toBe(width > 850 ? "row" : "column");
      }
    }
  }
});

test("opens the public gallery and filters it", async ({ page }) => {
  await page.goto("/catalogo/galeria/");
  await expect(page.getByRole("heading", { name: /El proceso, también/ })).toBeVisible();
  await page.getByRole("link", { name: "Videos" }).click();
  await expect(page).toHaveURL(/tipo=videos/);
});

test("opens the catalog assistant and asks for packaging", async ({ page }) => {
  for (const viewport of [
    { width: 1280, height: 800 },
    { width: 390, height: 844 },
  ]) {
    await page.setViewportSize(viewport);
    await page.goto("/");
    await page.getByRole("button", { name: /Abrir opciones de contacto/ }).click();
    await page.getByRole("button", { name: /Hablar con el asistente/ }).click();
    await expect(page.getByRole("heading", { name: "¿Qué quieres resolver?" })).toBeVisible();
    await page.getByRole("button", { name: "Packaging", exact: true }).click();
    await expect(page.locator("[data-chat-messages]").getByText(/Packaging system \+ dieline/)).toBeVisible();

    for (const selector of [".chat-panel", ".chat-messages", ".chat-suggestions"]) {
      const noHorizontalScroll = await page.locator(selector).evaluate(
        (el) => el.scrollWidth <= el.clientWidth + 1,
      );
      expect(noHorizontalScroll, `${selector} has horizontal scroll at ${viewport.width}px`).toBe(true);
    }
  }
});

test("adds desktop 3D tilt and disables it for reduced-motion preferences", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const card = page.locator(".product-card").first();
  const bounds = await card.boundingBox();
  await page.mouse.move(bounds.x + bounds.width * 0.85, bounds.y + bounds.height * 0.2);
  const tilt = await card.evaluate((element) => element.style.getPropertyValue("--tilt-y"));
  expect(tilt).not.toBe("0deg");

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.reload();
  const reducedCard = page.locator(".product-card").first();
  const reducedBounds = await reducedCard.boundingBox();
  await page.mouse.move(reducedBounds.x + reducedBounds.width * 0.85, reducedBounds.y + reducedBounds.height * 0.2);
  const reducedTilt = await reducedCard.evaluate((element) => element.style.getPropertyValue("--tilt-y"));
  expect(reducedTilt).toBe("");
});

test("shows the company brand and Mauricio Arguinzones signature", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");

  await expect(page).toHaveTitle(/Impulso Digital/);
  await expect(page.getByRole("link", { name: "Impulso Digital, inicio" })).toHaveCount(2);
  await expect(page.locator(".brand-signature")).toHaveText("Firma: Mauricio Arguinzones.");
  expect(await page.evaluate(() => document.documentElement.scrollWidth))
    .toBeLessThanOrEqual(await page.evaluate(() => window.innerWidth));
});

test("shows dynamic visuals for operations and growth cards", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");

  const operationCards = page.locator(".operation-card.has-visual");
  await expect(operationCards).toHaveCount(3);
  for (const card of await operationCards.all()) {
    await expect.poll(() => card.locator(".operation-image").evaluate((image) => image.naturalWidth))
      .toBeGreaterThan(0);
    const bounds = await card.boundingBox();
    await page.mouse.move(bounds.x + bounds.width * 0.85, bounds.y + bounds.height * 0.2);
    await expect.poll(() => card.evaluate((element) => element.style.getPropertyValue("--parallax-x")))
      .not.toBe("0px");
  }
});

test("displays the modular contact grid hub without internal scroll on mobile and desktop", async ({ page }) => {
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 1280, height: 800 },
  ]) {
    await page.setViewportSize(viewport);
    await page.goto("/");
    await page.getByRole("button", { name: /Abrir opciones de contacto/ }).click();

    const hub = page.locator("#contact-shortcuts");
    await expect(hub).toBeVisible();
    await expect(hub.getByRole("button", { name: /Hablar con el asistente/ })).toBeVisible();
    await expect(hub.locator("[data-chat-whatsapp]")).toBeVisible();

    const noScroll = await hub.evaluate((el) => el.scrollHeight <= el.clientHeight + 2);
    expect(noScroll, `hub has internal scroll at ${viewport.width}px`).toBe(true);

    const expandBtn = hub.locator("[data-chat-expand]");
    if (await expandBtn.isVisible()) {
      await expandBtn.click();
      await expect(expandBtn).toHaveAttribute("aria-expanded", "true");
      await expect(hub.locator(".chat-social-tile").last()).toBeVisible();
      const noScrollExpanded = await hub.evaluate((el) => el.scrollHeight <= el.clientHeight + 2);
      expect(noScrollExpanded, `expanded hub has internal scroll at ${viewport.width}px`).toBe(true);
    }

    const box = await hub.boundingBox();
    expect(box.x).toBeGreaterThanOrEqual(0);
    expect(box.x + box.width).toBeLessThanOrEqual(viewport.width + 1);
    expect(box.y).toBeGreaterThanOrEqual(0);
    expect(box.y + box.height).toBeLessThanOrEqual(viewport.height + 1);

    await page.getByRole("button", { name: "Cerrar opciones de contacto" }).click();
    await expect(hub).toBeHidden();
  }
});
