import { Cpu, GitBranch, Settings, Files, RotateCcw, Check, ChevronDown } from 'lucide-react';
import { useState, useRef, useEffect } from 'react';
import type { Status, ProjectInfo } from '../api';

interface SidebarProps {
  status: Status | null;
  projectInfo: ProjectInfo | null;
  isOllamaLoading: boolean;
  selectedModel: string;
  models: string[];
  onModelChange: (model: string) => void;
  onViewFiles: () => void;
  onViewLog: () => void;
  onClear: () => void;
  onRestart: () => void;
}

export function Sidebar({
  status,
  projectInfo,
  isOllamaLoading,
  selectedModel,
  models,
  onModelChange,
  onViewFiles,
  onViewLog,
  onClear,
  onRestart,
}: SidebarProps) {
  const [showModelDropdown, setShowModelDropdown] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setShowModelDropdown(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleModelSelect = (model: string) => {
    onModelChange(model);
    setShowModelDropdown(false);
  };

  return (
    <div className="w-72 bg-gray-900 text-gray-100 flex flex-col h-full">
      {/* Header */}
      <div className="p-4 border-b border-gray-800">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-gradient-to-br from-emerald-500 to-blue-600 rounded-lg flex items-center justify-center">
            <Cpu className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="font-semibold text-white">AI Sandbox</h1>
            <p className="text-xs text-gray-400">Self-Evolving Chat</p>
          </div>
        </div>
      </div>

      {/* Status & Model Selector */}
      <div className="p-4 border-b border-gray-800">
        {/* Connection Status */}
        <div className="flex items-center gap-2 mb-4">
          <div className={`w-2.5 h-2.5 rounded-full ${
            status?.ollama_connected ? 'bg-green-500 animate-pulse' : 'bg-red-500'
          }`} />
          <span className="text-sm text-gray-300">
            {status?.ollama_connected ? 'Ollama Connected' : 'Ollama Disconnected'}
          </span>
          {isOllamaLoading && (
            <span className="text-xs text-gray-500 animate-pulse">...</span>
          )}
        </div>

        {/* Model Selector - More Prominent */}
        <div className="mb-4" ref={dropdownRef}>
          <label className="text-xs text-gray-400 block mb-2 uppercase tracking-wider font-medium">
            Select Model
          </label>
          <div className="relative">
            <button
              onClick={() => setShowModelDropdown(!showModelDropdown)}
              className="w-full bg-gray-800 hover:bg-gray-750 text-white rounded-lg px-4 py-3 border border-gray-700 focus:border-emerald-500 focus:outline-none flex items-center justify-between transition-colors"
            >
              <div className="flex items-center gap-2">
                <div className="w-2 h-2 rounded-full bg-emerald-500" />
                <span className="font-medium">{selectedModel}</span>
              </div>
              <ChevronDown className={`w-4 h-4 text-gray-400 transition-transform ${showModelDropdown ? 'rotate-180' : ''}`} />
            </button>

            {/* Dropdown */}
            {showModelDropdown && (
              <div className="absolute top-full left-0 right-0 mt-2 bg-gray-800 border border-gray-700 rounded-lg shadow-xl z-50 overflow-hidden">
                {models.length === 0 ? (
                  <div className="px-4 py-3 text-gray-400 text-sm">
                    No models found. Make sure Ollama is running.
                  </div>
                ) : (
                  models.map(model => (
                    <button
                      key={model}
                      onClick={() => handleModelSelect(model)}
                      className={`w-full px-4 py-2.5 text-left flex items-center justify-between hover:bg-gray-700 transition-colors ${
                        model === selectedModel ? 'bg-gray-750 text-emerald-400' : 'text-gray-200'
                      }`}
                    >
                      <span className="text-sm">{model}</span>
                      {model === selectedModel && (
                        <Check className="w-4 h-4 text-emerald-400" />
                      )}
                    </button>
                  ))
                )}
              </div>
            )}
          </div>

          {/* Model count hint */}
          <p className="text-xs text-gray-500 mt-2">
            {models.length} model{models.length !== 1 ? 's' : ''} available
          </p>
        </div>

        {/* Stats */}
        {projectInfo && (
          <div className="grid grid-cols-2 gap-2 text-center">
            <div className="bg-gray-800 rounded-lg p-2.5">
              <div className="text-lg font-semibold text-white">{projectInfo.total_files}</div>
              <div className="text-xs text-gray-500">Files</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-2.5">
              <div className="text-lg font-semibold text-white">{projectInfo.total_lines.toLocaleString()}</div>
              <div className="text-xs text-gray-500">Lines</div>
            </div>
          </div>
        )}
      </div>

      {/* Tools */}
      <div className="p-4 border-b border-gray-800">
        <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">Tools</h3>
        <div className="space-y-1">
          <button
            onClick={onViewFiles}
            className="w-full flex items-center gap-2 px-3 py-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-colors text-left"
          >
            <Files className="w-4 h-4" />
            <span className="text-sm">View Files</span>
          </button>
          <button
            onClick={onViewLog}
            className="w-full flex items-center gap-2 px-3 py-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-colors text-left"
          >
            <GitBranch className="w-4 h-4" />
            <span className="text-sm">Patch Log</span>
          </button>
        </div>
      </div>

      {/* Actions */}
      <div className="p-4 mt-auto border-t border-gray-800">
        <div className="space-y-1">
          <button
            onClick={onClear}
            className="w-full flex items-center gap-2 px-3 py-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-colors text-left"
          >
            <RotateCcw className="w-4 h-4" />
            <span className="text-sm">Clear Chat</span>
          </button>
          <button
            onClick={onRestart}
            className="w-full flex items-center gap-2 px-3 py-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-colors text-left"
          >
            <Settings className="w-4 h-4" />
            <span className="text-sm">Restart Backend</span>
          </button>
        </div>
      </div>

      {/* Footer */}
      <div className="p-4 text-center text-xs text-gray-600">
        Experimental Sandbox v0.1
      </div>
    </div>
  );
}
