import {expect,test} from "@playwright/test";

test("creative image and copy use recorded evidence without granting approval",async({page})=>{
 await page.goto("/creatives");
 await expect(page.getByRole("heading",{name:"Creative inspection"})).toBeVisible();
 const raw=await page.evaluate(()=>{
  const canvas=document.createElement("canvas");canvas.width=480;canvas.height=320;
  const context=canvas.getContext("2d")!;
  context.fillStyle="#d5e6dc";context.fillRect(0,0,480,320);
  context.fillStyle="#144b3b";context.font="30px Arial";context.fillText("Original ad proof",24,62);
  return canvas.toDataURL("image/png").split(",")[1];
 });
 await page.getByLabel("Creative file").setInputFiles({name:"proof.png",mimeType:"image/png",buffer:Buffer.from(raw,"base64")});
 await expect(page.getByText("480 × 320 pixels")).toBeVisible();
 await expect(page.getByText("Semantic interpretation and creative approval require review.")).toBeVisible();
 await page.getByText("Inspect ad copy instead").click();
 await page.getByLabel("Creative name").fill("Weekend promotion");
 await page.getByLabel("Ad copy",{exact:true}).fill("Buy now for ₹499. 15% off!");
 await page.getByRole("button",{name:"Inspect copy"}).click();
 await expect(page.getByRole("heading",{name:"Weekend promotion"})).toBeVisible();
 await expect(page.getByText(/Characters 0–7/)).toBeVisible();
 await page.screenshot({path:"test-results/adwise-creatives.png",fullPage:true});
});
