import { useState } from 'react';
import { Check, X, FileText, AlertTriangle } from 'lucide-react';
import { applyPatch, validatePatch } from '../api';

interface PatchPreviewProps {
  patch: string;
  filesAnalyzed?: number;
  totalLines?: number;
  onClose: () => void;
  onApplied: () => void;
}

export function PatchPreview({ patch, filesAnalyzed, totalLines, onClose, onApplied }: PatchPreviewProps) {
  const [isValidating, setIsValidating] = useState(false);
  const [isApplying, setIsApplying] = useState(false);
  const [validation, setValidation] = useState<{ valid: boolean; message: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleValidate = async () => {
    setIsValidating(true);
    setError(null);
    try {
      const result = await validatePatch(patch);
      setValidation(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Validation failed');
    } finally {
      setIsValidating(false);
    }
  };

  const handleApply = async () => {
    if (!validation?.valid) {
      await handleValidate();
      if (!validation?.valid) return;
    }

    setIsApplying(true);
    setError(null);
    try {
      const result = await applyPatch(patch, 'Applied via /improve');
      if (result.success) {
        setSuccess(`Applied changes to ${result.files_modified.length} file(s): ${result.files_modified.join(', ')}`);
        setTimeout(() => {
          onApplied();
        }, 2000);
      } else {
        setError(result.message);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to apply patch');
    } finally {
      setIsApplying(false);
    }
  };

  // Extract file names from patch
  const fileMatches = patch.match(/--- a\/(.+)/g) || [];
  const files = fileMatches.map(m => m.replace('--- a/', ''));

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="p-6 border-b border-gray-200">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-xl font-semibold text-gray-900">Patch Preview</h2>
              {filesAnalyzed !== undefined && (
                <p className="text-sm text-gray-500 mt-1">
                  Analyzed {filesAnalyzed} files ({totalLines?.toLocaleString()} lines)
                </p>
              )}
            </div>
            <button
              onClick={onClose}
              className="p-2 hover:bg-gray-100 rounded-full transition-colors"
            >
              <X className="w-5 h-5 text-gray-500" />
            </button>
          </div>
        </div>

        {/* Files affected */}
        {files.length > 0 && (
          <div className="px-6 py-3 bg-gray-50 border-b border-gray-200">
            <p className="text-sm font-medium text-gray-700 mb-2">Files to be modified:</p>
            <div className="flex flex-wrap gap-2">
              {files.map(file => (
                <span key={file} className="inline-flex items-center gap-1.5 px-2.5 py-1 bg-white rounded-md text-sm text-gray-700 border border-gray-200">
                  <FileText className="w-4 h-4 text-gray-400" />
                  {file}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Patch content */}
        <div className="flex-1 overflow-auto p-6">
          <pre className="bg-gray-900 text-gray-100 p-4 rounded-lg text-sm font-mono overflow-x-auto">
            {patch.split('\n').map((line, i) => (
              <div key={i} className={`${
                line.startsWith('+') ? 'text-green-400 bg-green-900/20' :
                line.startsWith('-') ? 'text-red-400 bg-red-900/20' :
                line.startsWith('@@') ? 'text-blue-400 bg-blue-900/20' :
                ''
              }`}>
                {line}
              </div>
            ))}
          </pre>
        </div>

        {/* Status messages */}
        {(error || success || validation) && (
          <div className={`px-6 py-4 border-t border-gray-200 ${
            error ? 'bg-red-50' : success ? 'bg-green-50' : 'bg-blue-50'
          }`}>
            {error && (
              <div className="flex items-center gap-2 text-red-700">
                <AlertTriangle className="w-5 h-5" />
                <span>{error}</span>
              </div>
            )}
            {success && (
              <div className="flex items-center gap-2 text-green-700">
                <Check className="w-5 h-5" />
                <span>{success}</span>
              </div>
            )}
            {validation && !error && !success && (
              <div className={`flex items-center gap-2 ${
                validation.valid ? 'text-green-700' : 'text-red-700'
              }`}>
                {validation.valid ? (
                  <Check className="w-5 h-5" />
                ) : (
                  <AlertTriangle className="w-5 h-5" />
                )}
                <span>{validation.message}</span>
              </div>
            )}
          </div>
        )}

        {/* Actions */}
        <div className="p-6 border-t border-gray-200 flex gap-3 justify-end">
          <button
            onClick={handleValidate}
            disabled={isValidating}
            className="px-4 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors disabled:opacity-50"
          >
            {isValidating ? 'Validating...' : 'Validate'}
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
          >
            Reject
          </button>
          <button
            onClick={handleApply}
            disabled={isApplying || isValidating || validation?.valid === false}
            className="px-4 py-2 bg-emerald-600 text-white rounded-lg hover:bg-emerald-700 transition-colors disabled:opacity-50 flex items-center gap-2"
          >
            <Check className="w-4 h-4" />
            {isApplying ? 'Applying...' : 'Apply Patch'}
          </button>
        </div>
      </div>
    </div>
  );
}
