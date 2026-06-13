import { User, Bot, Wrench } from 'lucide-react';

interface ChatMessageProps {
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  toolName?: string;
  toolResult?: string;
  isStreaming?: boolean;
}

export function ChatMessage({ role, content, toolName, toolResult, isStreaming }: ChatMessageProps) {
  const isUser = role === 'user';
  const isTool = role === 'tool';

  return (
    <div className={`flex gap-4 p-4 ${isUser ? 'bg-white' : 'bg-gray-50'} rounded-lg mb-4`}>
      <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
        isUser ? 'bg-blue-600' : isTool ? 'bg-amber-500' : 'bg-emerald-600'
      }`}>
        {isUser && <User className="w-5 h-5 text-white" />}
        {!isUser && isTool && <Wrench className="w-5 h-5 text-white" />}
        {!isUser && !isTool && <Bot className="w-5 h-5 text-white" />}
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-1">
          <span className="font-medium text-gray-900">
            {isUser ? 'You' : isTool ? `Tool: ${toolName}` : 'Assistant'}
          </span>
          {isStreaming && (
            <span className="animate-pulse text-gray-500 text-sm">typing...</span>
          )}
        </div>
        <div className="prose prose-sm max-w-none">
          <MessageContent content={content} />
        </div>
        {toolResult && (
          <div className="mt-2 p-3 bg-gray-100 rounded text-sm font-mono overflow-x-auto">
            {toolResult}
          </div>
        )}
      </div>
    </div>
  );
}

function MessageContent({ content }: { content: string }) {
  // Simple markdown-like rendering
  const parts = parseContent(content);

  return (
    <div className="text-gray-800 whitespace-pre-wrap">
      {parts.map((part, i) => {
        if (part.type === 'code') {
          return (
            <pre key={i} className="bg-gray-900 text-gray-100 p-3 rounded-lg overflow-x-auto my-2 text-sm">
              <code>{part.content}</code>
            </pre>
          );
        }
        if (part.type === 'inline-code') {
          return (
            <code key={i} className="bg-gray-200 text-gray-800 px-1.5 py-0.5 rounded text-sm font-mono">
              {part.content}
            </code>
          );
        }
        if (part.type === 'bold') {
          return <strong key={i}>{part.content}</strong>;
        }
        return <span key={i}>{part.content}</span>;
      })}
    </div>
  );
}

function parseContent(content: string): Array<{ type: string; content: string }> {
  const parts: Array<{ type: string; content: string }> = [];

  // Code blocks
  const codeBlockRegex = /```(?:\w*\n)?([\s\S]*?)```/g;
  let lastIndex = 0;
  let match;

  while ((match = codeBlockRegex.exec(content)) !== null) {
    if (match.index > lastIndex) {
      parts.push({ type: 'text', content: content.slice(lastIndex, match.index) });
    }
    parts.push({ type: 'code', content: match[1].trim() });
    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < content.length) {
    const rest = content.slice(lastIndex);
    // Parse inline elements in remaining text
    const inlineCodeRegex = /`([^`]+)`/g;
    const boldRegex = /\*\*([^*]+)\*\*/g;

    let restParts = [{ type: 'text', content: rest }];

    // Inline code
    restParts = restParts.flatMap(p => {
      if (p.type !== 'text') return [p];
      const newParts: Array<{ type: string; content: string }> = [];
      const matches = [...p.content.matchAll(inlineCodeRegex)];
      if (matches.length === 0) return [p];

      let idx = 0;
      for (const m of matches) {
        if (m.index! > idx) {
          newParts.push({ type: 'text', content: p.content.slice(idx, m.index) });
        }
        newParts.push({ type: 'inline-code', content: m[1] });
        idx = m.index! + m[0].length;
      }
      if (idx < p.content.length) {
        newParts.push({ type: 'text', content: p.content.slice(idx) });
      }
      return newParts;
    });

    // Bold
    restParts = restParts.flatMap(p => {
      if (p.type !== 'text') return [p];
      const newParts: Array<{ type: string; content: string }> = [];
      const matches = [...p.content.matchAll(boldRegex)];
      if (matches.length === 0) return [p];

      let idx = 0;
      for (const m of matches) {
        if (m.index! > idx) {
          newParts.push({ type: 'text', content: p.content.slice(idx, m.index) });
        }
        newParts.push({ type: 'bold', content: m[1] });
        idx = m.index! + m[0].length;
      }
      if (idx < p.content.length) {
        newParts.push({ type: 'text', content: p.content.slice(idx) });
      }
      return newParts;
    });

    parts.push(...restParts);
  }

  return parts;
}
