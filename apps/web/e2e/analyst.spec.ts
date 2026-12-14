import {expect,test} from "@playwright/test";

test("offline analyst preserves investigation context and shows real verification coverage",async({page})=>{
 const errors:string[]=[];
 page.on("pageerror",error=>errors.push(error.message));
 await page.goto("/analyst");
 await expect(page.getByRole("heading",{name:"Run an investigation"})).toBeVisible();
 await expect(page.getByText("Offline analysis",{exact:true})).toBeVisible();
 await page.getByLabel("Analyst question").fill("Why has my ROAS changed over the last 14 days?");
 await page.getByRole("button",{name:"Ask analyst"}).click();
 await expect(page.getByRole("heading",{name:"Why has my ROAS changed over the last 14 days?"})).toBeVisible();
 await expect(page.getByText("14-day periods",{exact:true})).toBeVisible();
 await expect(page.getByText("Investigate Performance Drop",{exact:true})).toBeVisible();
 await page.getByLabel("Analyst question").fill("Which campaign contributed most to that decline?");
 await page.getByRole("button",{name:"Ask analyst"}).click();
 await expect(page.getByRole("heading",{name:"Which campaign contributed most to that decline?"})).toBeVisible();
 await expect(page.getByText("14-day periods",{exact:true})).toBeVisible();
 await page.getByRole("button",{name:"New investigation"}).click();
 await expect(page.getByRole("heading",{name:"Which campaign contributed most to that decline?"})).toHaveCount(0);
 await page.goto("/evaluation");
 await expect(page.getByText("Semantic Extraction Accuracy",{exact:true})).toBeVisible();
 await page.goto("/ai-settings");
 await expect(page.getByRole("heading",{name:"Provider status"})).toBeVisible();
 await expect(page.getByRole("combobox",{name:"Provider",exact:true})).toHaveValue("offline");
 await expect(page.getByLabel(/Allow OpenAI/)).not.toBeChecked();
 expect(errors).toEqual([]);
});
