const $ = id => document.getElementById(id);
let endpoint = "", token = "", output;
const staticDemo = location.protocol === "file:" || !["127.0.0.1", "localhost"].includes(location.hostname);
const defaultMode = staticDemo ? "Browser demo" : "Local preview";
$("mode").textContent = defaultMode;
function renderResult(result, name) {
  output = result;
  for (const key of ["words","characters","lines","preview"]) $(key).textContent = output[key];
  $("keywords").replaceChildren(...output.keywords.map(item => {
    const element = document.createElement("span");
    element.className = "keyword";
    element.textContent = item.word + " · " + item.count;
    return element;
  }));
  $("empty").style.display = "none";
  $("result").hidden = false;
  $("status").textContent = "Completed · " + name;
}
async function extractPdf(buffer) {
  $("status").textContent = "Reading PDF…";
  const pdfjs = await import("https://cdn.jsdelivr.net/npm/pdfjs-dist@6.5.438/legacy/build/pdf.mjs");
  pdfjs.GlobalWorkerOptions.workerSrc = "https://cdn.jsdelivr.net/npm/pdfjs-dist@6.5.438/legacy/build/pdf.worker.mjs";
  const pdf = await pdfjs.getDocument({data:buffer, isEvalSupported:false}).promise;
  try {
    if (pdf.numPages > 50) throw new Error("PDFs must contain 50 pages or fewer.");
    const pages = [];
    for (let number = 1; number <= pdf.numPages; number++) {
      const page = await pdf.getPage(number);
      const content = await page.getTextContent();
      pages.push(content.items.map(item => item.str + (item.hasEOL ? "\n" : " ")).join(""));
    }
    const text = pages.join("\n");
    if (!text.trim()) throw new Error("This PDF contains no extractable text. Scanned PDFs require OCR.");
    return text;
  } finally { await pdf.destroy(); }
}
async function browserAnalysis(file) {
  if (!/\.(pdf|txt|md|csv|log)$/i.test(file.name) || file.size === 0 || file.size > 5 * 1024 * 1024) {
    throw new Error("Choose a PDF or text document up to 5 MB.");
  }
  const buffer = await file.arrayBuffer();
  const text = /\.pdf$/i.test(file.name)
    ? await extractPdf(buffer)
    : new TextDecoder("utf-8", {fatal:true}).decode(buffer);
  const words = text.toLowerCase().match(/[\p{L}\p{N}_'-]+/gu) || [];
  const stop = new Set("the and for that with this from are was you have".split(" "));
  const counts = new Map();
  for (const word of words) {
    if (word.length > 2 && !stop.has(word)) counts.set(word, (counts.get(word) || 0) + 1);
  }
  const keywords = [...counts].sort((a,b) => b[1]-a[1]).slice(0,8).map(([word,count]) => ({word,count}));
  renderResult({words:words.length,characters:[...text].length,lines:text ? text.trimEnd().split(/\r\n|\r|\n/).length : 0,keywords,preview:text.slice(0,12000)}, file.name);
}
$("sample").onclick = async () => {
  const sample = new File(["Document Cloud processes documents using event-driven AWS infrastructure.\nAmazon S3 stores uploads, SQS queues processing jobs, and Lambda analyzes documents. DynamoDB stores results. CloudWatch monitors the platform. AWS infrastructure is provisioned with Terraform."], "cloud-architecture.txt", {type:"text/plain"});
  await processDocument(sample);
};
const config = window.DOCUMENT_CLOUD;
let expiresAt = 0;
const headers = () => token ? {Authorization: "Bearer " + token} : {};
function base64Url(bytes) {
  return btoa(String.fromCharCode(...bytes)).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
}
function randomValue() {
  return base64Url(crypto.getRandomValues(new Uint8Array(32)));
}
function signedIn(accessToken, expiresIn) {
  token = accessToken;
  endpoint = config.endpoint;
  expiresAt = Date.now() + expiresIn * 1000;
  $("mode").textContent = "AWS connected";
  $("connect").hidden = true;
  $("logout").hidden = false;
  $("auth-status").textContent = "Signed in. Documents are processed privately on AWS.";
}
$("connect").onclick = async () => {
  if (!config.domain || !config.clientId) {
    $("auth-status").textContent = "Cloud sign-in is being configured.";
    return;
  }
  const verifier = randomValue(), state = randomValue();
  const challenge = base64Url(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))));
  sessionStorage.setItem("document-cloud-pkce", JSON.stringify({verifier, state}));
  const params = new URLSearchParams({client_id:config.clientId,response_type:"code",redirect_uri:config.callback,scope:"openid",state,code_challenge:challenge,code_challenge_method:"S256"});
  location.assign(config.domain + "/oauth2/authorize?" + params);
};
$("logout").onclick = () => {
  token = "";
  endpoint = "";
  output = undefined;
  $("result").hidden = true;
  sessionStorage.removeItem("document-cloud-pkce");
  location.assign(config.domain + "/logout?" + new URLSearchParams({client_id:config.clientId,logout_uri:config.callback}));
};
async function finishSignIn() {
  const params = new URLSearchParams(location.search);
  if (!params.has("code") && !params.has("error")) return;
  const stored = JSON.parse(sessionStorage.getItem("document-cloud-pkce") || "null");
  sessionStorage.removeItem("document-cloud-pkce");
  history.replaceState({}, "", location.pathname);
  if (!stored || params.get("state") !== stored.state || !params.has("code")) throw new Error("Sign-in could not be verified. Please try again.");
  const response = await fetch(config.domain + "/oauth2/token", {
    method:"POST", headers:{"Content-Type":"application/x-www-form-urlencoded"},
    body:new URLSearchParams({grant_type:"authorization_code",client_id:config.clientId,code:params.get("code"),redirect_uri:config.callback,code_verifier:stored.verifier})
  });
  const result = await response.json();
  if (!response.ok || !result.access_token) throw new Error("Sign-in failed. Please try again.");
  signedIn(result.access_token, result.expires_in);
}
finishSignIn().catch(error => {$("auth-status").textContent = error.message;});
$("file").onchange = () => { if ($("file").files[0]) $("filename").textContent = $("file").files[0].name; };
async function request(path, options = {}) {
  if (endpoint && Date.now() >= expiresAt) throw new Error("Your cloud session expired. Sign out and sign in again.");
  const response = await fetch(endpoint + path, {...options, headers: {...headers(), ...options.headers}});
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || "Request failed");
  return body;
}
$("form").onsubmit = async event => {
  event.preventDefault();
  const file = $("file").files[0];
  if (file) await processDocument(file);
};
async function processDocument(file) {
  $("submit").disabled = true;
  $("sample").disabled = true;
  $("result").hidden = true;
  $("empty").hidden = false;
  $("empty").style.display = "grid";
  try {
    if (staticDemo && !endpoint) { await browserAnalysis(file); return; }
    $("status").textContent = "Creating processing job…";
    const job = await request("/documents", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({name:file.name,size:file.size})});
    $("status").textContent = "Uploading document…";
    const upload = await fetch(job.uploadUrl, {method:"PUT",headers:job.uploadHeaders || {},body:file});
    if (!upload.ok) throw new Error("Upload failed.");
    for (let attempt = 0; attempt < 120; attempt++) {
      const current = await request("/documents/" + job.id);
      $("status").textContent = current.status.replaceAll("_"," ");
      if (current.status === "failed") throw new Error(current.result.error);
      if (current.status === "completed") {
        renderResult(current.result, file.name);
        return;
      }
      await new Promise(resolve => setTimeout(resolve, 1500));
    }
    throw new Error("Processing timed out. Job ID: " + job.id);
  } catch (error) {
    $("status").textContent = error.message;
  } finally { $("submit").disabled = false; $("sample").disabled = false; }
}
$("download").onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(output,null,2)], {type:"application/json"}));
  const link = document.createElement("a");
  link.href = url; link.download = "document-analysis.json"; link.click();
  URL.revokeObjectURL(url);
};
