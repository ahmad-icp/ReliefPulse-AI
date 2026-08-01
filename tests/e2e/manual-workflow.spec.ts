import {test,expect} from "@playwright/test";
test("public intake renders the structured request workflow",async({page})=>{await page.goto("/request");await expect(page.getByRole("heading",{name:/Tell us/})).toBeVisible();await expect(page.getByRole("button",{name:"Submit relief request"})).toBeVisible()});
