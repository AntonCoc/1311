import { useState, useEffect, useRef } from 'react';
import { Send, Sparkles, Loader2, AlertCircle } from 'lucide-react';
import { ChatMessage } from './components/ChatMessage';
import { PatchPreview } from './components/PatchPreview';
import { Sidebar } from './components/Sidebar';
import { FileListModal } from './components/FileListModal';
import { PatchLogModal } from './components/PatchLogModal';
import {
  getStatus,
  listModels,
  setModel,
  streamMessage,
  getProjectInfo,
  getPatchLog,
  clearConversation,
  restartBackend,
  type Status,
  type ProjectInfo,
} from './api';

interface Message {
  id: string;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  toolName?: string;
  toolResult?: string;
  isStreaming?: boolean;
}

interface PatchData {
  patch: string;
  filesAnalyzed: number;
  totalLines: number;
}

function App() {
  // State
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const [projectInfo, setProjectInfo] = useState<ProjectInfo | null>(null);
  const [models, setModels] = useState<string[]>(['llama3.2']);
  const [isOllamaLoading, setIsOllamaLoading] = useState(true);
  const [showPatch, setShowPatch] = useState(false);
  const [patchData, setPatchData] = useState<PatchData | null>(null);
  const [showFileList, setShowFileList] = useState(false);
  const [showPatchLog, setShowPatchLog] = useState(false);
  const [patchLog, setPatchLog] = useState('');

  // Refs
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const selectedModel = status?.model || 'llama3.2';

  // Fetch initial data
  useEffect(() => {
    let mounted = true;

    const fetchData = async () => {
      try {
        const [statusData, modelsData, projectData] = await Promise.all([
          getStatus(),
          listModels(),
          getProjectInfo(),
        ]);

        if (mounted) {
          setStatus(statusData);
          setModels(modelsData.length > 0 ? modelsData : ['llama3.2']);
          setProjectInfo(projectData);
          setIsOllamaLoading(false);
        }
      } catch (e) {
        if (mounted) {
          setError('Failed to connect to backend. Is it running?');
          setIsOllamaLoading(false);
        }
      }
    };

    fetchData();
    const interval = setInterval(fetchData, 10000); // Poll every 10s

    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, []);

  // Scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Generate unique ID
  const genId = () => Math.random().toString(36).substring(2, 9);

  // Handle sending message
  const handleSend = async () => {
    if (!input.trim() || isLoading) return;

    const userMessage: Message = {
      id: genId(),
      role: 'user',
      content: input.trim(),
    };

    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setIsLoading(true);
    setError(null);

    // Create placeholder for assistant response
    const assistantId = genId();
    setMessages(prev => [
      ...prev,
      { id: assistantId, role: 'assistant', content: '', isStreaming: true },
    ]);

    try {
      const response = await streamMessage(input.trim(), (chunk) => {
        // Update streaming content
        setMessages(prev =>
          prev.map(msg =>
            msg.id === assistantId
              ? { ...msg, content: msg.content + chunk }
              : msg
          )
        );
      });

      if (response) {
        // Check if this was an /improve response with patch
        if (response.patch) {
          setPatchData({
            patch: response.patch,
            filesAnalyzed: response.filesAnalyzed || 0,
            totalLines: response.totalLines || 0,
          });
          setShowPatch(true);
        }

        // Finalize message
        setMessages(prev =>
          prev.map(msg =>
            msg.id === assistantId
              ? { ...msg, content: response.response, isStreaming: false }
              : msg
          )
        );
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to send message');
      // Remove placeholder on error
      setMessages(prev => prev.filter(msg => msg.id !== assistantId));
    } finally {
      setIsLoading(false);
    }
  };

  // Handle key press
  const handleKeyPress = (e: { key: string; shiftKey: boolean; preventDefault: () => void }) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // Handle model change
  const handleModelChange = async (model: string) => {
    try {
      await setModel(model);
      setStatus(prev => prev ? { ...prev, model } : null);
    } catch (e) {
      console.error('Failed to set model:', e);
    }
  };

  // Handle clear
  const handleClear = async () => {
    try {
      await clearConversation();
      setMessages([]);
    } catch (e) {
      console.error('Failed to clear:', e);
    }
  };

  // Handle restart
  const handleRestart = async () => {
    try {
      await restartBackend();
      setError('Backend restarting...');
      setTimeout(() => setError(null), 3000);
    } catch (e) {
      console.error('Failed to restart:', e);
    }
  };

  // Handle view files
  const handleViewFiles = async () => {
    try {
      const data = await getProjectInfo();
      setProjectInfo(data);
      setShowFileList(true);
    } catch (e) {
      console.error('Failed to get project info:', e);
    }
  };

  // Handle view log
  const handleViewLog = async () => {
    try {
      const log = await getPatchLog();
      setPatchLog(log);
      setShowPatchLog(true);
    } catch (e) {
      console.error('Failed to get patch log:', e);
    }
  };

  // Handle patch applied
  const handlePatchApplied = () => {
    setShowPatch(false);
    setPatchData(null);
    // Add success message
    setMessages(prev => [
      ...prev,
      {
        id: genId(),
        role: 'assistant',
        content: 'Patch applied successfully! You may need to restart the backend for changes to take effect.',
      },
    ]);
  };

  return (
    <div className="h-screen flex bg-gray-100">
      {/* Sidebar */}
      <Sidebar
        status={status}
        projectInfo={projectInfo}
        isOllamaLoading={isOllamaLoading}
        selectedModel={selectedModel}
        models={models}
        onModelChange={handleModelChange}
        onViewFiles={handleViewFiles}
        onViewLog={handleViewLog}
        onClear={handleClear}
        onRestart={handleRestart}
      />

      {/* Main content */}
      <div className="flex-1 flex flex-col h-full">
        {/* Header */}
        <div className="bg-white border-b border-gray-200 px-6 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-xl font-semibold text-gray-900">AI Self-Evolving Chat</h1>
              <div className="flex items-center gap-2 mt-1">
                <p className="text-sm text-gray-500">Experimental sandbox with file tools and self-improvement</p>
                <span className="text-xs px-2 py-0.5 bg-emerald-100 text-emerald-700 rounded-full font-medium">
                  {selectedModel}
                </span>
              </div>
            </div>
            <button
              onClick={() => {
                setInput('/improve');
                setTimeout(handleSend, 0);
              }}
              disabled={isLoading}
              className="flex items-center gap-2 px-4 py-2 bg-emerald-600 text-white rounded-lg hover:bg-emerald-700 transition-colors disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4" />
              /improve
            </button>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-auto p-6">
          {messages.length === 0 ? (
            <div className="h-full flex items-center justify-center">
              <div className="text-center max-w-md">
                <div className="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-emerald-500 to-blue-600 rounded-2xl flex items-center justify-center">
                  <Sparkles className="w-8 h-8 text-white" />
                </div>
                <h2 className="text-xl font-semibold text-gray-900 mb-2">
                  Welcome to AI Sandbox
                </h2>
                <div className="flex items-center justify-center gap-2 mb-3">
                  <span className="text-sm text-gray-500">Using model:</span>
                  <span className="text-sm px-3 py-1 bg-emerald-100 text-emerald-700 rounded-full font-medium">
                    {selectedModel}
                  </span>
                </div>
                <p className="text-gray-600 mb-4">
                  Chat with an AI that can read files, analyze your project, and suggest improvements.
                </p>
                <div className="text-left bg-gray-50 rounded-lg p-4 text-sm">
                  <p className="font-medium text-gray-700 mb-2">Try these:</p>
                  <ul className="space-y-1 text-gray-600">
                    <li>• <code className="bg-gray-200 px-1 rounded">/improve</code> - AI analyzes project and suggests improvements</li>
                    <li>• Ask about a file and the AI will read it</li>
                    <li>• Request code changes via unified diff</li>
                  </ul>
                </div>
              </div>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto">
              {messages.map(msg => (
                <ChatMessage
                  key={msg.id}
                  role={msg.role}
                  content={msg.content}
                  isStreaming={msg.isStreaming}
                />
              ))}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Error */}
        {error && (
          <div className="px-6 py-3 bg-red-50 border-t border-red-200">
            <div className="flex items-center gap-2 text-red-700">
              <AlertCircle className="w-4 h-4" />
              <span className="text-sm">{error}</span>
            </div>
          </div>
        )}

        {/* Input */}
        <div className="bg-white border-t border-gray-200 p-4">
          <div className="max-w-3xl mx-auto">
            <div className="relative">
              <textarea
                ref={inputRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyPress}
                placeholder="Type a message... (/improve to analyze project)"
                rows={1}
                className="w-full px-4 py-3 pr-12 bg-gray-50 border border-gray-200 rounded-xl resize-none focus:bg-white focus:border-emerald-500 focus:outline-none transition-colors"
                disabled={isLoading}
                style={{ maxHeight: '200px' }}
              />
              <button
                onClick={handleSend}
                disabled={!input.trim() || isLoading}
                className="absolute right-2 bottom-2 p-2 bg-emerald-600 text-white rounded-lg hover:bg-emerald-700 transition-colors disabled:opacity-50 disabled:bg-gray-300"
              >
                {isLoading ? (
                  <Loader2 className="w-5 h-5 animate-spin" />
                ) : (
                  <Send className="w-5 h-5" />
                )}
              </button>
            </div>
            <p className="text-xs text-gray-400 mt-2 text-center">
              Press Enter to send, Shift+Enter for new line
            </p>
          </div>
        </div>
      </div>

      {/* Modals */}
      {showPatch && patchData && (
        <PatchPreview
          patch={patchData.patch}
          filesAnalyzed={patchData.filesAnalyzed}
          totalLines={patchData.totalLines}
          onClose={() => {
            setShowPatch(false);
            setPatchData(null);
          }}
          onApplied={handlePatchApplied}
        />
      )}

      {showFileList && (
        <FileListModal
          projectInfo={projectInfo}
          onClose={() => setShowFileList(false)}
        />
      )}

      {showPatchLog && (
        <PatchLogModal
          log={patchLog}
          onClose={() => setShowPatchLog(false)}
        />
      )}
    </div>
  );
}

export default App;
