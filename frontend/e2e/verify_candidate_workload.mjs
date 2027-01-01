import { chromium } from "playwright";
import fs from "node:fs";
import { performance } from "node:perf_hooks";
import { setTimeout as delay } from "node:timers/promises";

const [base, seconds, mode, output] = process.argv.slice(2);
const duration = Number(seconds) * 1000;
if (!new URL(base).hostname.match(/^(127\.0\.0\.1|localhost)$/) || !Number.isFinite(duration) || duration <= 0) throw Error("Expected a local test server and positive duration.");
const observations = { mode, requestedSeconds: Number(seconds), cycles: 0, failures: [], browserErrors: [], externalOrigins: [], latenciesMs: [], maxCycleGapSeconds: 0 };
async function api(route, method = "GET", body, token) {
  const response = await fetch(base + route, {
    method, headers: { "Content-Type": "application/json", ...(token ? { "X-Session-Token": token } : {}) },
    body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(20000),
  });
  if (!response.ok) throw Error(method + " " + route.replace(/sess_[\w-]+/g,"{session}") + " " + response.status);
  return response.json();
}
async function cycle() {
  const turn = await api("/api/v1/conversation/start", "POST", { initial_message: "I have fever but no cough." });
  const path = "/api/v1/conversation/" + turn.session_id;
  try {
    if (turn.confirmed_evidence_count !== 0) throw Error("Unexpected initial evidence");
    const prop = turn.pending_proposals.find(p=>p.evidence_id==="E_91" && p.proposed_assertion==="PRESENT");
    if (!prop) throw Error("Missing fever proposal");
    const confirmed = await api(path+"/message","POST",{message:"Confirmed", expected_revision:turn.revision, proposal_actions:[{action:"CONFIRM",proposal_id:prop.proposal_id}]},turn.session_token);
    if (confirmed.confirmed_evidence_count!==1) throw Error("Confirmation did not apply exactly once");
    await api(path+"/summary","GET",undefined,turn.session_token);
  } finally { await api(path,"DELETE",undefined,turn.session_token); }
}
const browser = await chromium.launch({headless:true,args: mode==="hardware" ? ["--enable-gpu","--use-gl=angle","--use-angle=d3d11"] : []});
try {
  const context = await browser.newContext({viewport:{width:1366,height:768}});
  const page = await context.newPage();
  page.on("pageerror",e=>observations.browserErrors.push(e.message));
  await context.route("**/*",route=>{
    const url=new URL(route.request().url());
    if(url.protocol.startsWith("http") && url.origin!==base){observations.externalOrigins.push(url.origin);return route.abort()}
    return route.continue();
  });
  await page.goto(base+"/settings");
  await page.getByTestId("quality-btn-"+(mode==="hardware"?"BALANCED":"2D_FALLBACK")).click();
  await page.getByRole("link",{name:"Reception",exact:true}).first().click();
  await page.locator("#rec-complaint").fill("I have fever");
  await page.getByTestId("start-consultation-btn").click();
  await page.waitForURL("**/consultation/**");
  if (mode==="hardware") {
    await page.waitForFunction(()=>window.__SYMPAKIN_FACIAL__?.clip_count>0);
    observations.renderer = await page.locator("canvas").first().evaluate(canvas=>{
      const gl=canvas.getContext("webgl2"), ext=gl?.getExtension("WEBGL_debug_renderer_info");
      return ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):null;
    });
  } else await page.getByTestId("fallback-2d-panel").first().waitFor();
  const start=performance.now(); let previous=start;
  while(performance.now()-start < duration) {
    const began=performance.now();
    observations.maxCycleGapSeconds=Math.max(observations.maxCycleGapSeconds,(began-previous)/1000);previous=began;
    try {
      const ready=await api("/health/ready");
      if(ready.status!=="ready"||!ready.sqlite_integrity_ok)throw Error("Database readiness failed");
      await Promise.all([cycle(),cycle()]);
      if(observations.cycles%12===0) {
        await page.getByTestId("open-full-bodymap-link").click();
        await page.getByTestId("return-consultation-link").click();
        await page.getByTestId("symptom-nl-input").waitFor();
      }
    } catch(e){observations.failures.push(String(e))}
    observations.cycles++;
    observations.latenciesMs.push(Math.round(performance.now()-began));
    observations.elapsedSeconds=(performance.now()-start)/1000;
    fs.writeFileSync(output,JSON.stringify(observations));
    await delay(6500);
  }
  observations.elapsedSeconds=(performance.now()-start)/1000;
  observations.pass=observations.elapsedSeconds>=Number(seconds)&&!observations.failures.length&&!observations.browserErrors.length&&!observations.externalOrigins.length&&observations.maxCycleGapSeconds<45&&(mode!=="hardware"||Boolean(observations.renderer&&!/swiftshader|llvmpipe|basic render/i.test(observations.renderer)));
} catch(e){observations.failures.push(String(e));observations.pass=false}
finally{await browser.close(); fs.writeFileSync(output,JSON.stringify(observations,null,2))}
if(!observations.pass) process.exitCode=1;
