/**
 * API integration layer for AI Self-Evolving Chat.
 */

const API_BASE = 'http://localhost:8000';

export interface Status {
  ollama_connected: boolean;
  model: string;
  conversation_length: number;
  project_files: number;
  project_lines: number;
}

export interface ChatResponse {
  response: string;
  tool_results: ToolResult[];
  conversation: Message[];
}

export interface StreamResult {
  response: string;
  tool_results: ToolResult[];
  patch?: string;
  filesAnalyzed?: number;
  totalLines?: number;
}

export interface ToolResult {
  tool: string;
  args: string;
  success: boolean;
  output: string;
  error: string;
}

export interface Message {
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  tool_name?: string;
  tool_result?: string;
}

export interface ImproveResult {
  success: boolean;
  patch: string | null;
  message: string;
  files_analyzed: number;
  total_lines: number;
}

export interface ApplyPatchResult {
  success: boolean;
  message: string;
  files_modified: string[];
  restart_required: boolean;
}

export interface ProjectInfo {
  total_files: number;
  total_lines: number;
  file_types: Record<string, number>;
  files: Array<{ path: string; lines: number }>;
}

/**
 * Fetch system status.
 */
export async function getStatus(): Promise<Status> {
  const response = await fetch(`${API_BASE}/status`);
  if (!response.ok) throw new Error('Failed to fetch status');
  return response.json();
}

/**
 * List available Ollama models.
 */
export async function listModels(): Promise<string[]> {
  const response = await fetch(`${API_BASE}/models`);
  if (!response.ok) throw new Error('Failed to list models');
  const data = await response.json();
  return data.models;
}

/**
 * Set the current Ollama model.
 */
export async function setModel(model: string): Promise<void> {
  const response = await fetch(`${API_BASE}/model?model=${encodeURIComponent(model)}`, {
    method: 'POST',
  });
  if (!response.ok) throw new Error('Failed to set model');
}

/**
 * Send a chat message and get a response.
 */
export async function sendMessage(message: string): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, stream: false }),
  });
  if (!response.ok) throw new Error('Failed to send message');
  return response.json();
}

/**
 * Stream a chat response.
 */
export async function streamMessage(
  message: string,
  onChunk: (chunk: string) => void
): Promise<StreamResult> {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, stream: true }),
  });

  if (!response.ok) throw new Error('Failed to stream message');

  const reader = response.body?.getReader();
  if (!reader) throw new Error('No reader available');

  const decoder = new TextDecoder();
  let buffer = '';
  let fullResponse = '';
  let toolResults: ToolResult[] = [];
  let patchData: { patch: string; filesAnalyzed: number; totalLines: number } | undefined;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        const data = line.slice(6);
        if (data === '[DONE]') continue;

        try {
          const parsed = JSON.parse(data);

          if (parsed.type === 'chunk') {
            fullResponse += parsed.content;
            onChunk(parsed.content);
          } else if (parsed.type === 'tools') {
            toolResults = parsed.results;
          } else if (parsed.type === 'improve') {
            patchData = {
              patch: parsed.patch,
              filesAnalyzed: parsed.files_analyzed,
              totalLines: parsed.total_lines,
            };
            fullResponse = parsed.message;
          } else if (parsed.type === 'error') {
            throw new Error(parsed.message);
          }
        } catch (e) {
          if (e instanceof Error) throw e;
          console.error('Parse error:', e);
        }
      }
    }
  }

  return {
    response: fullResponse,
    tool_results: toolResults,
    patch: patchData?.patch,
    filesAnalyzed: patchData?.filesAnalyzed,
    totalLines: patchData?.totalLines,
  };
}

/**
 * Generate an improvement suggestion.
 */
export async function generateImprovement(focus?: string): Promise<ImproveResult> {
  const response = await fetch(`${API_BASE}/improve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ focus }),
  });
  if (!response.ok) throw new Error('Failed to generate improvement');
  return response.json();
}

/**
 * Validate a patch.
 */
export async function validatePatch(patch: string): Promise<{ valid: boolean; message: string }> {
  const response = await fetch(`${API_BASE}/validate-patch?patch=${encodeURIComponent(patch)}`, {
    method: 'POST',
  });
  if (!response.ok) throw new Error('Failed to validate patch');
  return response.json();
}

/**
 * Apply a patch.
 */
export async function applyPatch(patch: string, description?: string): Promise<ApplyPatchResult> {
  const response = await fetch(`${API_BASE}/apply-patch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ patch, description: description || 'Applied via chat' }),
  });
  if (!response.ok) throw new Error('Failed to apply patch');
  return response.json();
}

/**
 * Get patch log.
 */
export async function getPatchLog(): Promise<string> {
  const response = await fetch(`${API_BASE}/patch-log`);
  if (!response.ok) throw new Error('Failed to get patch log');
  const data = await response.json();
  return data.log;
}

/**
 * Clear conversation history.
 */
export async function clearConversation(): Promise<void> {
  const response = await fetch(`${API_BASE}/clear`, { method: 'POST' });
  if (!response.ok) throw new Error('Failed to clear conversation');
}

/**
 * Get project information.
 */
export async function getProjectInfo(): Promise<ProjectInfo> {
  const response = await fetch(`${API_BASE}/project`);
  if (!response.ok) throw new Error('Failed to get project info');
  return response.json();
}

/**
 * Request backend restart.
 */
export async function restartBackend(): Promise<void> {
  const response = await fetch(`${API_BASE}/restart`, { method: 'POST' });
  if (!response.ok) throw new Error('Failed to restart backend');
}
