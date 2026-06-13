import { X, GitBranch } from 'lucide-react';

interface PatchLogModalProps {
  log: string;
  onClose: () => void;
}

export function PatchLogModal({ log, onClose }: PatchLogModalProps) {
  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[80vh] flex flex-col">
        <div className="p-6 border-b border-gray-200 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <GitBranch className="w-6 h-6 text-emerald-600" />
            <div>
              <h2 className="text-xl font-semibold text-gray-900">Patch History</h2>
              <p className="text-sm text-gray-500">All applied changes logged</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 rounded-full transition-colors"
          >
            <X className="w-5 h-5 text-gray-500" />
          </button>
        </div>

        <div className="flex-1 overflow-auto p-6">
          {log === 'No patches have been applied yet.' ? (
            <div className="text-center py-12 text-gray-500">
              <GitBranch className="w-12 h-12 mx-auto mb-4 text-gray-300" />
              <p>No patches have been applied yet.</p>
              <p className="text-sm mt-2">Use /improve to generate suggestions.</p>
            </div>
          ) : (
            <pre className="bg-gray-900 text-gray-100 p-4 rounded-lg text-sm font-mono overflow-x-auto whitespace-pre-wrap">
              {log}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
