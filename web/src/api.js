/** Request errors retain the status for session recovery and show the API's public detail. */
export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

/** Send an authenticated same-origin request. Utterances and credentials stay in the body or headers. */
export async function request(path, { token, body, headers, ...options } = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
      ...headers,
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    cache: 'no-store',
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    throw new ApiError(response.status, typeof problem?.detail === 'string'
      ? problem.detail : 'The request failed. Please try again.');
  }
  return response;
}

/** Read a JSON API response, including logout and other empty responses. */
export async function json(path, options) {
  const response = await request(path, options);
  return response.status === 204 ? null : response.json();
}

/** Decode one event with multiline data and optional ID. Comments and empty frames have no event. */
export function parseFrame(frame) {
  let id, event = 'message';
  const lines = [];
  for (const row of frame.split(/\r\n|\n|\r/)) {
    const colon = row.indexOf(':');
    const field = colon < 0 ? row : row.slice(0, colon);
    const value = colon < 0 ? '' : row.slice(colon + 1).replace(/^ /, '');
    if (field === 'data') lines.push(value);
    if (field === 'id' && !value.includes('\0')) id = value;
    if (field === 'event') event = value;
  }
  return lines.length ? { id, event, data: JSON.parse(lines.join('\n')) } : null;
}

/** Read UTF-8 SSE from fetch so bearer headers work, even when frames split across chunks. */
export async function* events(response) {
  if (response.status === 204) return;
  const reader = response.body?.getReader();
  if (!reader) throw new Error('The stream could not be opened.');
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    for (let read = await reader.read(); !read.done; read = await reader.read()) {
      buffer += decoder.decode(read.value, { stream: true });
      for (let divider = buffer.match(/\r\n\r\n|\n\n|\r\r/); divider; divider = buffer.match(/\r\n\r\n|\n\n|\r\r/)) {
        const frame = parseFrame(buffer.slice(0, divider.index));
        buffer = buffer.slice(divider.index + divider[0].length);
        if (frame) yield frame;
      }
      if (buffer.length > 1024 * 1024) throw new Error('The stream response was too large.');
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

/** Call one cart tool through the same MCP surface available to external clients. A refusal has the status 422. */
export async function callTool(token, name, args = {}) {
  const [{ Client }, { StreamableHTTPClientTransport }] = await Promise.all([
    import('@modelcontextprotocol/sdk/client/index.js'),
    import('@modelcontextprotocol/sdk/client/streamableHttp.js'),
  ]);
  const transport = new StreamableHTTPClientTransport(new URL('/mcp', location.origin), {
    requestInit: { headers: { Authorization: 'Bearer ' + token } },
  });
  const client = new Client({ name: 'twiggy-web', version: '0.1.0' });
  try {
    await client.connect(transport);
    const result = await client.callTool({ name, arguments: args });
    if (result.isError) throw new ApiError(422, result.content[0].text.replace(`Error executing tool ${name}: `, ''));
    return result.structuredContent || JSON.parse(result.content[0].text);
  } finally {
    await client.close();
  }
}
