import { API_BASE } from './client';
import { USE_MOCK, mockTraverseStream } from './mock';

/**
 * Opens a POST SSE stream to /api/traverse and invokes handlers as events arrive.
 * Returns an object { cancel } so the caller can abort the stream.
 *
 * handlers: {
 *   onLog(entry),
 *   onGraphUpdate({ new_nodes, new_edges }),
 *   onComplete({ message, total_nodes, total_edges, pruned_count }),
 *   onError(err),
 *   onDone(),
 * }
 */
export function traverseStream(
  { company_name, hs6_codes, max_depth },
  handlers = {},
) {
  if (USE_MOCK) {
    return mockTraverseStream({ company_name, hs6_codes, max_depth }, handlers);
  }

  const controller = new AbortController();
  let reader = null;
  let cancelled = false;

  const run = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/traverse`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'text/event-stream',
        },
        body: JSON.stringify({ company_name, hs6_codes, max_depth }),
        signal: controller.signal,
      });

      if (!response.ok || !response.body) {
        throw new Error(
          `Traverse stream failed: HTTP ${response.status} ${response.statusText}`,
        );
      }

      reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        // SSE events are separated by a blank line (\n\n or \r\n\r\n)
        let sepIndex;
        while (
          (sepIndex = findEventBoundary(buffer)) !== -1
        ) {
          const rawEvent = buffer.slice(0, sepIndex.end);
          buffer = buffer.slice(sepIndex.end);
          const parsed = parseSseEvent(rawEvent);
          if (!parsed) continue;
          dispatchEvent(parsed, handlers);
        }
      }

      // Flush any trailing event
      if (buffer.trim().length > 0) {
        const parsed = parseSseEvent(buffer);
        if (parsed) dispatchEvent(parsed, handlers);
      }

      handlers.onDone && handlers.onDone();
    } catch (err) {
      if (cancelled || err?.name === 'AbortError') return;
      handlers.onError && handlers.onError(err);
      handlers.onDone && handlers.onDone();
    }
  };

  run();

  return {
    cancel() {
      cancelled = true;
      try {
        controller.abort();
      } catch (_) {}
      try {
        reader && reader.cancel();
      } catch (_) {}
    },
  };
}

// Find end of an SSE event in buffer; returns { end } or -1
function findEventBoundary(buf) {
  const idxLF = buf.indexOf('\n\n');
  const idxCRLF = buf.indexOf('\r\n\r\n');
  if (idxLF === -1 && idxCRLF === -1) return -1;
  if (idxLF === -1) return { end: idxCRLF + 4 };
  if (idxCRLF === -1) return { end: idxLF + 2 };
  return idxLF < idxCRLF ? { end: idxLF + 2 } : { end: idxCRLF + 4 };
}

function parseSseEvent(raw) {
  const lines = raw.split(/\r?\n/);
  let event = 'message';
  const dataLines = [];
  for (const line of lines) {
    if (!line || line.startsWith(':')) continue;
    if (line.startsWith('event:')) {
      event = line.slice(6).trim();
    } else if (line.startsWith('data:')) {
      dataLines.push(line.slice(5).replace(/^ /, ''));
    }
  }
  if (dataLines.length === 0) return null;
  const dataStr = dataLines.join('\n');
  let data;
  try {
    data = JSON.parse(dataStr);
  } catch {
    data = dataStr;
  }
  return { event, data };
}

function dispatchEvent({ event, data }, handlers) {
  switch (event) {
    case 'log':
      handlers.onLog && handlers.onLog(data);
      break;
    case 'graph_update':
      handlers.onGraphUpdate && handlers.onGraphUpdate(data);
      break;
    case 'complete':
      handlers.onComplete && handlers.onComplete(data);
      break;
    case 'error':
      handlers.onError &&
        handlers.onError(new Error(data?.message || 'Traversal error'));
      break;
    default:
      break;
  }
}
