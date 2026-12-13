const API_BASE_URL = "/api/v1";
async function apiRequest(path, options={}) {
  const headers = new Headers(options.headers || {});
  const token = sessionStorage.getItem("access_token");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(options.body instanceof FormData) && options.body) headers.set("Content-Type","application/json");
  const response = await fetch(API_BASE_URL + path, {...options, headers});
  if (!response.ok) { let msg = `Request failed (${response.status})`; try {msg=(await response.json()).detail || msg} catch{} throw new Error(msg); }
  const type = response.headers.get("content-type") || "";
  return type.includes("application/json") ? response.json() : response.blob();
}
