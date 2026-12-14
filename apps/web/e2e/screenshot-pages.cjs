const fs=require("node:fs");
const path=require("node:path");
const {chromium}=require("@playwright/test");

const url="http://127.0.0.1:3000";
const output=path.resolve(__dirname,"../../../runtime/screenshots");
const routes=[
 ["welcome","/welcome","Know where to spend next."],
 ["overview","/","Performance trend"],
 ["campaigns","/campaigns","Campaign performance"],
 ["recommendations","/recommendations","Campaign"],
 ["budget","/budget","Estimated impact"],
 ["creative-intelligence","/creatives","Creative inspection"],
 ["experiments","/experiments","Design a controlled test"],
 ["reports","/reports","Campaign audit"],
 ["data-sources","/data","Import performance data"],
 ["settings","/settings","Business profile"],
 ["ai-settings","/ai-settings","Provider status"],
 ["new-workspace","/new-workspace","Business profile"]
];

(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const browser=await chromium.launch({channel:"msedge"});
 const page=await browser.newPage({viewport:{width:1366,height:768}});
 const errors=[];
 page.on("pageerror",error=>errors.push(error.message));
 async function capture(name){
  if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)) throw Error("Horizontal overflow on "+name);
  await page.screenshot({path:path.join(output,name+".png"),fullPage:true,animations:"disabled"});
  console.log(name);
 }
 try {
  for(const [name,route,heading] of routes) {
   await page.goto(url+route);
   if(name==="recommendations")await page.getByRole("button",{name:"Save for review"}).first().waitFor();
   else await page.getByRole("heading",{name:heading,exact:true}).waitFor();
   if(name==="budget")await page.getByTestId("proposed-spend").waitFor();
   await capture(name);
  }
  await page.goto(url+"/");
  await page.getByRole("link",{name:"Everyday Essentials",exact:true}).click();
  await page.getByRole("heading",{name:"How these metrics were calculated"}).waitFor();
  await capture("campaign-detail");
  await page.goto(url+"/analyst");
  await page.getByLabel("Analyst question").fill("Why has my ROAS changed over the last 14 days?");
  await page.getByRole("button",{name:"Ask analyst"}).click();
  await page.getByRole("heading",{name:"Why has my ROAS changed over the last 14 days?"}).waitFor();
  await capture("analyst");
  await page.goto(url+"/evaluation");
  await page.getByText("Semantic Extraction Accuracy",{exact:true}).waitFor();
  await capture("evaluation");
  await page.goto(url+"/recommendations");
  await page.getByRole("button",{name:"Save for review"}).first().click();
  await page.getByRole("status").getByText("Manager decision saved.").waitFor();
  await page.getByRole("link",{name:"Decision history"}).click();
  await page.getByText("Dataset v1",{exact:false}).first().waitFor();
  await capture("recommendation-history");
  await page.setViewportSize({width:390,height:844});
  await page.goto(url+"/");
  await page.getByRole("heading",{name:"Performance trend"}).waitFor();
  await capture("overview-mobile");
  await page.goto(url+"/welcome");
  await page.getByRole("heading",{name:"Know where to spend next.",exact:true}).waitFor();
  await capture("welcome-mobile");
  if(errors.length)throw Error(errors.join("\n"));
 } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
