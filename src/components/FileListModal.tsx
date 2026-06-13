import { X, FileCode, FileText } from 'lucide-react';
import type { ProjectInfo } from '../api';

interface FileListModalProps {
  projectInfo: ProjectInfo | null;
  onClose: () => void;
}

export function FileListModal({ projectInfo, onClose }: FileListModalProps) {
  if (!projectInfo) return null;

  const getFileIcon = (path: string) => {
    const ext = path.split('.').pop()?.toLowerCase();
    if (['ts', 'tsx', 'js', 'jsx', 'py'].includes(ext || '')) {
      return <FileCode className="w-4 h-4 text-emerald-500" />;
    }
    if (['json', 'yaml', 'yml', 'toml', 'ini', 'cfg'].includes(ext || '')) {
      return <FileText className="w-4 h-4 text-blue-500" />;
    }
    return <FileText className="w-4 h-4 text-gray-500" />;
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-2xl shadow-2xl max-w-2xl w-full max-h-[80vh] flex flex-col">
        <div className="p-6 border-b border-gray-200 flex items-center justify-between">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">Project Files</h2>
            <p className="text-sm text-gray-500">
              {projectInfo.total_files} files, {projectInfo.total_lines.toLocaleString()} lines
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 rounded-full transition-colors"
          >
            <X className="w-5 h-5 text-gray-500" />
          </button>
        </div>

        <div className="flex-1 overflow-auto p-4">
          <div className="space-y-1">
            {projectInfo.files.map(file => (
              <div
                key={file.path}
                className="flex items-center gap-3 px-3 py-2 hover:bg-gray-50 rounded-lg"
              >
                {getFileIcon(file.path)}
                <span className="text-sm text-gray-700 flex-1">{file.path}</span>
                <span className="text-xs text-gray-400">{file.lines} lines</span>
              </div>
            ))}
          </div>
        </div>

        <div className="p-4 border-t border-gray-200 bg-gray-50 rounded-b-2xl">
          <div className="flex flex-wrap gap-2">
            {Object.entries(projectInfo.file_types).map(([ext, count]) => (
              <span
                key={ext}
                className="px-2 py-1 bg-white rounded text-xs text-gray-600 border border-gray-200"
              >
                {ext || 'no-ext'}: {count}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
