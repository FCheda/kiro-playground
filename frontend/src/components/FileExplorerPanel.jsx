import { useState, useEffect, useRef } from 'react';
import axios from 'axios';

const STATUS_COLORS = {
  false: { bg: '#e9ecef', color: '#495057' },
  true: { bg: '#d1e7dd', color: '#0f5132' },
  processing: { bg: '#fff3cd', color: '#664d03' },
  error: { bg: '#f8d7da', color: '#842029' },
};

function formatBytes(bytes) {
  if (bytes == null) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleString();
}

const styles = {
  container: { display: 'flex', flexDirection: 'column', height: '100%', fontFamily: 'sans-serif', border: '1px solid #ddd', borderRadius: '8px', overflow: 'hidden', backgroundColor: '#fff' },
  header: { padding: '12px 16px', borderBottom: '1px solid #ddd', fontWeight: 'bold', fontSize: '16px', backgroundColor: '#f8f9fa', display: 'flex', justifyContent: 'space-between', alignItems: 'center' },
  uploadBtn: { padding: '6px 14px', borderRadius: '6px', border: 'none', backgroundColor: '#0d6efd', color: '#fff', cursor: 'pointer', fontWeight: 'bold', fontSize: '13px' },
  body: { flex: 1, overflowY: 'auto', padding: '12px' },
  table: { width: '100%', borderCollapse: 'collapse', fontSize: '13px' },
  th: { textAlign: 'left', padding: '8px 10px', borderBottom: '2px solid #dee2e6', color: '#495057', fontWeight: '600' },
  td: { padding: '8px 10px', borderBottom: '1px solid #f0f0f0', verticalAlign: 'middle' },
  badge: (status) => ({ display: 'inline-block', padding: '2px 8px', borderRadius: '12px', fontSize: '11px', fontWeight: '600', ...STATUS_COLORS[status] || STATUS_COLORS.false }),
  actionBtn: (color, disabled) => ({ padding: '4px 10px', borderRadius: '4px', border: 'none', backgroundColor: disabled ? '#adb5bd' : color, color: '#fff', cursor: disabled ? 'not-allowed' : 'pointer', fontSize: '12px', marginRight: '4px' }),
  errorBanner: { margin: '8px 12px', padding: '10px 14px', backgroundColor: '#f8d7da', color: '#842029', borderRadius: '6px', fontSize: '13px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' },
  dismissBtn: { background: 'none', border: 'none', cursor: 'pointer', color: '#842029', fontWeight: 'bold', fontSize: '16px', lineHeight: 1, padding: '0 4px' },
  rowError: { color: '#842029', fontSize: '11px', marginTop: '2px' },
  empty: { textAlign: 'center', color: '#6c757d', padding: '32px', fontSize: '14px' },
};

export default function FileExplorerPanel() {
  const [files, setFiles] = useState([]);
  const [globalError, setGlobalError] = useState(null);
  const [processingFiles, setProcessingFiles] = useState({});  // filename -> true
  const [rowErrors, setRowErrors] = useState({});              // filename -> error string
  const [isUploading, setIsUploading] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef(null);

  const fetchFiles = async () => {
    try {
      const { data } = await axios.get('/files/');
      setFiles(data);
    } catch (err) {
      setGlobalError(err.response?.data?.detail || err.message || 'Failed to load files.');
    }
  };

  useEffect(() => { fetchFiles(); }, []);

  const uploadFileList = async (selected) => {
    if (!selected.length) return;
    setGlobalError(null);
    setIsUploading(true);
    try {
      const formData = new FormData();
      selected.forEach((f) => formData.append('files', f));
      await axios.post('/files/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } });
      await fetchFiles();
    } catch (err) {
      setGlobalError(err.response?.data?.detail || err.message || 'Upload failed.');
    } finally {
      setIsUploading(false);
    }
  };

  const handleUploadClick = () => fileInputRef.current?.click();

  const handleFileChange = async (e) => {
    const selected = Array.from(e.target.files || []);
    e.target.value = '';
    await uploadFileList(selected);
  };

  const handleDragOver = (e) => { e.preventDefault(); setIsDragging(true); };
  const handleDragLeave = () => setIsDragging(false);
  const handleDrop = async (e) => {
    e.preventDefault();
    setIsDragging(false);
    const selected = Array.from(e.dataTransfer.files || []);
    await uploadFileList(selected);
  };

  const handleDelete = async (filename) => {
    if (!window.confirm(`Delete "${filename}"?`)) return;
    setGlobalError(null);
    try {
      await axios.delete(`/files/${encodeURIComponent(filename)}`);
      await fetchFiles();
    } catch (err) {
      setGlobalError(err.response?.data?.detail || err.message || 'Delete failed.');
    }
  };

  const handleProcess = async (filename) => {
    setRowErrors((prev) => ({ ...prev, [filename]: null }));
    setProcessingFiles((prev) => ({ ...prev, [filename]: true }));
    try {
      await axios.post(`/files/${encodeURIComponent(filename)}/process`);
      await fetchFiles();
    } catch (err) {
      setRowErrors((prev) => ({ ...prev, [filename]: err.response?.data?.detail || err.message || 'Processing failed.' }));
    } finally {
      setProcessingFiles((prev) => ({ ...prev, [filename]: false }));
    }
  };

  return (
    <div
      style={{ ...styles.container, outline: isDragging ? '2px dashed #0d6efd' : 'none' }}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      <div style={styles.header}>
        <span>Files</span>
        <button style={styles.uploadBtn} onClick={handleUploadClick} disabled={isUploading}>
          {isUploading ? 'Uploading…' : 'Upload'}
        </button>
        <input ref={fileInputRef} type="file" multiple style={{ display: 'none' }} onChange={handleFileChange} />
      </div>

      {globalError && (
        <div style={styles.errorBanner}>
          <span>{globalError}</span>
          <button style={styles.dismissBtn} onClick={() => setGlobalError(null)} aria-label="Dismiss">×</button>
        </div>
      )}

      <div style={styles.body}>
        {files.length === 0 ? (
          <div style={styles.empty}>No files yet. Upload some files to get started.</div>
        ) : (
          <table style={styles.table}>
            <thead>
              <tr>
                <th style={styles.th}>Name</th>
                <th style={styles.th}>Size</th>
                <th style={styles.th}>Uploaded</th>
                <th style={styles.th}>Status</th>
                <th style={styles.th}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {files.map((file) => {
                const isProc = !!processingFiles[file.filename];
                return (
                  <tr key={file.filename}>
                    <td style={styles.td}>
                      <a
                        href={`/files/${encodeURIComponent(file.filename)}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        style={{ color: '#0d6efd', textDecoration: 'none' }}
                        onMouseOver={e => e.target.style.textDecoration = 'underline'}
                        onMouseOut={e => e.target.style.textDecoration = 'none'}
                      >
                        {file.filename}
                      </a>
                    </td>
                    <td style={styles.td}>{formatBytes(file.file_size)}</td>
                    <td style={styles.td}>{formatDate(file.upload_timestamp)}</td>
                    <td style={styles.td}>
                      <span style={styles.badge(isProc ? 'processing' : file.processed)}>
                        {isProc ? 'processing' : file.processed}
                      </span>
                    </td>
                    <td style={styles.td}>
                      <button style={styles.actionBtn('#198754', isProc)} onClick={() => handleProcess(file.filename)} disabled={isProc}>
                        {isProc ? '…' : 'Process'}
                      </button>
                      <button style={styles.actionBtn('#dc3545', isProc)} onClick={() => handleDelete(file.filename)} disabled={isProc}>
                        Delete
                      </button>
                      {rowErrors[file.filename] && (
                        <div style={styles.rowError}>{rowErrors[file.filename]}</div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
