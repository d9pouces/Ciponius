// Fills the table of the home page. The requests are sent by the browser: each server is only
// reachable in IPv4 or in IPv6, and therefore sees the corresponding address of the visitor.
const texts = JSON.parse(document.getElementById("address-texts").textContent);
const table = document.getElementById("addresses");

function formatDate(text) {
  const date = new Date(`${text}T00:00`);
  return date.toLocaleDateString(document.documentElement.lang, { dateStyle: "long" });
}

// Displayed values, from the answer of the API (/api/ip/).
function format(info) {
  const { network, ptr, errors } = info;
  const values = {
    ip: info.ip,
    version: info.version,
    encapsulation: texts.mechanisms[info.encapsulation] ?? info.encapsulation,
    original_ipv4: info.original_ipv4,
    type: texts.types[info.type] ?? info.type,
    ptr: ptr && (ptr.join("\n") || texts.none),
    announced: network && (network.announced ? texts.yes : texts.no),
  };
  if (errors.ptr) values.ptr = texts.errors[errors.ptr] ?? errors.ptr;
  if (errors.network) values.announced = texts.errors[errors.network] ?? errors.network;
  if (network?.announced) {
    values.range = `${network.first_ip} – ${network.last_ip}`;
    values.operator = `AS${network.asn} – ${network.operator}`;
    values.country = network.country;
  }
  if (network) values.data_date = formatDate(network.data_date);
  return values;
}

async function load(url) {
  try {
    const options = { credentials: "omit", cache: "no-store", signal: AbortSignal.timeout(10000) };
    const response = await fetch(url, options);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return format(await response.json());
  } catch (error) {
    console.warn(url, error);
    return { ip: texts.unavailable };
  }
}

async function fillColumn(header) {
  const values = await load(header.dataset.url);
  for (const row of table.tBodies[0].rows) {
    const value = values[row.dataset.field] ?? "";
    row.cells[header.cellIndex].textContent = value;
    if (value !== "") row.hidden = false;
  }
}

table.querySelectorAll("[data-url]").forEach(fillColumn);
