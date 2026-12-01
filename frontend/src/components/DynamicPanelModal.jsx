import React, { useEffect, useState } from 'react';
import {
  X,
  Cpu,
  HardDrive,
  Info,
  Activity,
  MemoryStick,
  Folder,
  Package,
  Copy,
  Lightbulb,
  FileText,
  AlertCircle,
  LoaderCircle,
  RefreshCw,
  ArrowLeft,
  ChevronDown,
  ChevronRight,
  File,
  FolderOpen,
} from 'lucide-react';

function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return 'Unavailable';
  if (bytes < 1024) return `${bytes} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let value = bytes / 1024;
  let unitIndex = 0;
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024;
    unitIndex += 1;
  }
  return `${value.toFixed(2)} ${units[unitIndex]}`;
}

function FolderTreeNode({
  item,
  onLoadChildren,
  initialChildren = null,
  initialHasMore = false,
  initialNextOffset = null,
}) {
  const [expanded, setExpanded] = useState(false);
  const [children, setChildren] = useState(initialChildren);
  const [hasMore, setHasMore] = useState(initialHasMore);
  const [nextOffset, setNextOffset] = useState(initialNextOffset);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadChildren = async (offset = 0, append = false) => {
    setLoading(true);
    setError('');
    try {
      const result = await onLoadChildren(item.path, offset);
      setChildren((current) => append
        ? [...(current || []), ...(result.folders || [])]
        : result.folders || []);
      setHasMore(Boolean(result.has_more));
      setNextOffset(result.next_offset);
    } catch (loadError) {
      setError(loadError.message || 'Unable to load subfolders.');
    } finally {
      setLoading(false);
    }
  };

  const toggle = async () => {
    if (expanded) {
      setExpanded(false);
      return;
    }
    setExpanded(true);
    if (children === null) await loadChildren();
  };

  return (
    <div className="storage-tree-node">
      <div className="storage-tree-row">
        <button type="button" className="storage-tree-toggle" onClick={toggle} aria-expanded={expanded}>
          {loading
            ? <LoaderCircle size={15} className="storage-spinner" />
            : expanded ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
          <FolderOpen size={16} />
          <span>{item.name}</span>
          {children !== null && (
            <span className="storage-tree-count">
              {children.length} subfolders loaded{hasMore ? ' +' : ''}
            </span>
          )}
        </button>
      </div>
      {expanded && (
        <div className="storage-tree-children">
          {error && <div className="storage-inline-error">{error}</div>}
          {children?.length === 0 && !loading && !error && (
            <div className="storage-empty-state">No subfolders.</div>
          )}
          {(children || []).map((child) => (
            <FolderTreeNode
              key={child.path}
              item={child}
              onLoadChildren={onLoadChildren}
            />
          ))}
          {hasMore && nextOffset != null && (
            <button
              type="button"
              className="storage-load-more"
              onClick={() => loadChildren(nextOffset, true)}
              disabled={loading}
            >
              Load more subfolders
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export default function DynamicPanelModal({
  panel,
  onClose,
  onOpenStorage,
  onBrowseFolder,
  onLoadMore,
  onLoadHierarchyChildren,
  onRefresh,
}) {
  const type = panel?.type || '';
  const title = panel?.title;
  const status = panel?.status;
  const data = panel?.data || {};
  const [visibleCount, setVisibleCount] = useState(10);
  const [copyStatus, setCopyStatus] = useState('');
  const refreshablePanels = new Set([
    'storage_overview_panel',
    'drive_details_panel',
    'applications_panel',
    'games_panel',
    'recommendations_panel',
    'largest_files_panel',
    'largest_folders_panel',
    'duplicates_panel',
    'file_analysis_panel',
    'folder_browser_panel',
    'folder_hierarchy_panel',
    'folder_counts_panel',
    'storage_report_panel',
  ]);
  useEffect(() => {
    setVisibleCount(10);
    setCopyStatus('');
  }, [type, data.folder_path, data.query]);
  if (!panel) return null;

  const renderResultList = (items, renderItem, keyPrefix) => {
    if (!Array.isArray(items) || items.length === 0) {
      return <div className="storage-empty-state">No results returned.</div>;
    }
    return (
      <div className="storage-list">
        {items.slice(0, visibleCount).map((item, idx) => (
          <React.Fragment key={`${keyPrefix}-${idx}`}>
            {renderItem(item, idx)}
          </React.Fragment>
        ))}
        {items.length > visibleCount && (
          <button
            type="button"
            className="storage-load-more"
            onClick={() => setVisibleCount((count) => count + 10)}
          >
            Show 10 more
          </button>
        )}
      </div>
    );
  };

  const copyPath = async (path) => {
    if (!navigator.clipboard?.writeText) {
      setCopyStatus('Clipboard access is unavailable in this browser.');
      return;
    }
    try {
      await navigator.clipboard.writeText(path);
      setCopyStatus('Path copied.');
    } catch {
      setCopyStatus('Unable to copy the path. Select and copy it manually.');
    }
  };

  return (
    <div className="dynamic-panel-overlay" onClick={onClose}>
      <div
        className="dynamic-panel-modal"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="panel-modal-header">
          <div className="panel-title-with-icon">
            {type === 'cpu_panel' && <Activity className="panel-header-icon cyan" size={22} />}
            {type === 'system_panel' && <Info className="panel-header-icon blue" size={22} />}
            {type === 'disk_panel' && <HardDrive className="panel-header-icon amber" size={22} />}
            {type === 'process_panel' && <Cpu className="panel-header-icon purple" size={22} />}
            {type === 'memory_panel' && <MemoryStick className="panel-header-icon purple" size={22} />}
            {(type.includes('storage') || type.includes('drive_details')) && <HardDrive className="panel-header-icon amber" size={22} />}
            {type.includes('folder') || type.includes('file_analysis') || type.includes('file_locator') ? <Folder className="panel-header-icon cyan" size={22} /> : null}
            {(type.includes('applications') || type.includes('games')) && <Package className="panel-header-icon purple" size={22} />}
            {type.includes('duplicates') && <Copy className="panel-header-icon amber" size={22} />}
            {type.includes('recommendations') && <Lightbulb className="panel-header-icon cyan" size={22} />}
            <h3>{title || 'System Information'}</h3>
          </div>

          <div className="panel-header-actions">
              {onRefresh && refreshablePanels.has(type) && (
                <button className="panel-refresh-btn" onClick={onRefresh} title="Refresh live data">
                  <RefreshCw size={17} />
                </button>
              )}
            {status && <span className={`modal-status-badge ${status.toLowerCase()}`}>{status}</span>}
            <button className="panel-close-btn" onClick={onClose} title="Close panel">
              <X size={18} />
            </button>
          </div>
        </div>

        <div className="panel-modal-content">
          {type === 'storage_overview_panel' && (
            <div className="storage-panel-toolbar">
              <button type="button" onClick={() => onOpenStorage('applications')}>Installed apps</button>
              <button type="button" onClick={() => onOpenStorage('games')}>Installed games</button>
              <button type="button" onClick={() => onOpenStorage('recommendations')}>Recommendations</button>
            </div>
          )}

          {type === 'folder_browser_panel' && (
            <>
              <div className="storage-browser-toolbar">
                <button
                  type="button"
                  onClick={() => data.parent_path && onBrowseFolder(data.parent_path)}
                  disabled={!data.parent_path}
                >
                  <ArrowLeft size={16} /> Parent
                </button>
                <button type="button" onClick={() => onOpenStorage('folder_hierarchy', data.folder_path)}>
                  Folder hierarchy
                </button>
                <button type="button" onClick={() => onOpenStorage('file_analysis', data.folder_path)}>
                  Folder summary
                </button>
                <button type="button" onClick={() => onOpenStorage('largest_files', data.folder_path)}>
                  Largest files
                </button>
                <button type="button" onClick={() => onOpenStorage('largest_folders', data.folder_path)}>
                  Largest folders
                </button>
                <button type="button" onClick={() => onOpenStorage('duplicates', data.folder_path)}>
                  Duplicates
                </button>
                <button type="button" onClick={() => onOpenStorage('recommendations', data.folder_path)}>
                  Folder report
                </button>
              </div>
              <nav className="storage-breadcrumbs" aria-label="Folder breadcrumbs">
                {(data.breadcrumbs || []).map((crumb, index) => (
                  <React.Fragment key={crumb.path}>
                    {index > 0 && <ChevronRight size={14} />}
                    <button
                      type="button"
                      onClick={() => onBrowseFolder(crumb.path)}
                      aria-current={index === data.breadcrumbs.length - 1 ? 'location' : undefined}
                    >
                      {crumb.name}
                    </button>
                  </React.Fragment>
                ))}
              </nav>
              {data.limit_reached && (
                <div className="storage-partial-note">
                  Listing stopped at a configured scan budget{data.stop_reason ? ` (${data.stop_reason})` : ''}.
                </div>
              )}
              {data.skipped_items > 0 && (
                <div className="storage-partial-note">
                  {data.skipped_items} inaccessible or unsafe entries were skipped.
                </div>
              )}
              {data.pagination_error && <div className="storage-inline-error">{data.pagination_error}</div>}
              <div className="storage-listing-counts" aria-live="polite">
                Showing {(data.items || []).length} entries: {data.file_count ?? 0} files, {data.folder_count ?? 0} folders
                {data.has_more ? ' (more available)' : ''}
              </div>
              <div className="storage-folder-table">
                <div className="storage-folder-table-head">
                  <span>Name</span><span>Type</span><span>Size</span><span>Modified</span><span>Action</span>
                </div>
                {(data.items || []).map((item) => (
                  <div className="storage-folder-table-row" key={item.path}>
                    <span className="storage-folder-name">
                      {item.type === 'folder' ? <Folder size={16} /> : <File size={16} />}
                      {item.name}
                    </span>
                    <span>{item.type === 'folder' ? 'Folder' : item.extension || 'File'}</span>
                    <span>{item.type === 'file' ? formatBytes(item.size_bytes) : '—'}</span>
                    <span>{item.modified_at ? new Date(item.modified_at * 1000).toLocaleString() : 'Unavailable'}</span>
                    <span>
                      {item.type === 'folder' && (
                        <button type="button" onClick={() => onBrowseFolder(item.path)}>Open</button>
                      )}
                    </span>
                  </div>
                ))}
                {(!data.items || data.items.length === 0) && (
                  <div className="storage-empty-state">
                    {data.skipped_items ? 'No accessible entries were returned.' : 'This folder is empty.'}
                  </div>
                )}
              </div>
              {data.has_more && data.next_offset != null && (
                <button type="button" className="storage-load-more" onClick={onLoadMore}>
                  Load next page
                </button>
              )}
              {data.limit_reached && data.next_offset == null && (
                <div className="storage-partial-note">The maximum safe browsing offset was reached.</div>
              )}
            </>
          )}

          {type === 'folder_counts_panel' && (
            <div className="storage-detail-grid">
              <div className="storage-stat">
                <span>Files directly inside</span>
                <strong>{data.counts?.files ?? 0}</strong>
              </div>
              <div className="storage-stat">
                <span>Folders directly inside</span>
                <strong>{data.counts?.folders ?? 0}</strong>
              </div>
              <div className="storage-path">{data.folder_path}</div>
              {data.limit_reached && <div className="storage-partial-note">Counts are partial due to a scan limit.</div>}
            </div>
          )}

          {type === 'file_locator_panel' && (
            <div className="file-locator-results">
              {data.success === false ? (
                <>
                  {data.search_root_path && (
                    <div className="storage-path"><strong>Requested folder:</strong> {data.search_root_path}</div>
                  )}
                  <div className="storage-inline-error">{data.error || 'The file or folder search could not be completed.'}</div>
                </>
              ) : (
                <>
                  <div className="storage-listing-counts" aria-live="polite">
                    {data.total_count_exact
                      ? `Showing ${data.result_count || 0} of ${data.total_match_count || 0} matching result(s)`
                      : `Showing ${data.result_count || 0} result(s); total count is incomplete`}
                  </div>
                  {(data.search_root_path || (Array.isArray(data.roots_scanned) && data.roots_scanned.length > 0)) && (
                    <div className="storage-path">
                      <strong>Searched root(s):</strong>{' '}
                      {data.search_root_path || data.roots_scanned.join(', ')}
                    </div>
                  )}
                  {data.partial && (
                    <div className="storage-partial-note">
                      Search was incomplete{data.stop_reason ? ` (${data.stop_reason.replace(/_/g, ' ')})` : ''}.
                    </div>
                  )}
                  <div className="storage-partial-note">
                    Visited {data.directories_visited || 0} directories; scanned {data.files_and_directories_scanned || 0} entries within configured budgets.
                  </div>
                  {data.skipped_reparse_points > 0 && (
                    <div className="storage-partial-note">
                      Skipped {data.skipped_reparse_points} symbolic-link or reparse-point {data.skipped_reparse_points === 1 ? 'entry' : 'entries'}.
                    </div>
                  )}
                  {(data.skipped_hidden_or_system_entries > 0 || data.skipped_protected_directories > 0) && (
                    <div className="storage-partial-note">
                      Hidden/system entries and protected directories are excluded by default.
                    </div>
                  )}
                  {Array.isArray(data.errors) && data.errors.length > 0 && (
                    <div className="storage-partial-note">
                      {data.errors.length} location(s) were unavailable or excluded.
                    </div>
                  )}
                  <div className="storage-folder-table">
                    <div className="storage-folder-table-head">
                      <span>Name and exact path</span><span>Type</span><span>Size / children</span><span>Modified</span><span>Action</span>
                    </div>
                    {(data.results || []).slice(0, visibleCount).map((item) => {
                      const childCounts = item.immediate_child_counts;
                      const sizeOrChildren = item.kind === 'file'
                        ? item.size
                        : childCounts
                          ? `${childCounts.files} files, ${childCounts.folders} folders${item.child_counts_complete ? '' : ' (partial)'}`
                          : 'Unavailable';
                      return (
                        <div className="storage-folder-table-row" key={item.path}>
                          <span className="storage-folder-name file-locator-name">
                            {item.kind === 'folder' ? <Folder size={16} /> : <File size={16} />}
                            <span className="file-locator-name-details">
                              <span>{item.name}</span>
                              <span className="storage-path">{item.path}</span>
                            </span>
                          </span>
                          <span>{item.category}{item.extension ? ` (${item.extension})` : ''}</span>
                          <span>{sizeOrChildren}</span>
                          <span>{item.modified_at ? new Date(item.modified_at).toLocaleString() : 'Unavailable'}</span>
                          <span><button type="button" onClick={() => copyPath(item.path)}>Copy path</button></span>
                        </div>
                      );
                    })}
                    {(!data.results || data.results.length === 0) && (
                      <div className="storage-empty-state">No matching file or folder names were found.</div>
                    )}
                  </div>
                  {data.result_count > visibleCount && (
                    <button
                      type="button"
                      className="storage-load-more"
                      onClick={() => setVisibleCount((count) => count + 10)}
                    >
                      Show 10 more
                    </button>
                  )}
                  {copyStatus && <div className="storage-partial-note" role="status">{copyStatus}</div>}
                </>
              )}
            </div>
          )}

          {/* CPU / PERFORMANCE PANEL */}
          {type === 'cpu_panel' && (
            <div className="panel-body-grid">
              <div className="panel-gauge-col">
                <div className="circular-progress-box">
                  <svg viewBox="0 0 36 36" className="circular-chart">
                    <path
                      className="circle-bg"
                      d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                    />
                    <path
                      className="circle-fill"
                      strokeDasharray={`${data.overall_usage_percent || 0}, 100`}
                      d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                    />
                  </svg>
                  <div className="circular-value">
                    {data.overall_usage_percent !== undefined ? data.overall_usage_percent : 0}%
                  </div>
                </div>
                <span className="gauge-sub">Current CPU Load</span>
              </div>

              <div className="panel-info-col">
                <div className="info-row">
                  <span className="label">Cores:</span>
                  <span className="value">
                    {data.physical_cores || 'N/A'} Physical / {data.logical_cores || 'N/A'} Logical
                  </span>
                </div>
                {data.current_frequency_mhz && (
                  <div className="info-row">
                    <span className="label">Frequency:</span>
                    <span className="value">{data.current_frequency_mhz} MHz</span>
                  </div>
                )}
                <div className="info-row">
                  <span className="label">Status:</span>
                  <span className="value status-highlight">{status || 'Normal'}</span>
                </div>

                {data.per_core_usage_percent && data.per_core_usage_percent.length > 0 && (
                  <div className="per-core-section">
                    <span className="per-core-title">Per-Core Activity:</span>
                    <div className="per-core-bars">
                      {data.per_core_usage_percent.map((usage, idx) => (
                        <div key={idx} className="core-bar-track" title={`Core ${idx + 1}: ${usage}%`}>
                          <div className="core-bar-fill" style={{ height: `${usage}%` }}></div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {data.recommendation && (
                  <div className="recommendation-box">
                    💡 <strong>Insight:</strong> {data.recommendation}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* SYSTEM INFO PANEL */}
          {type === 'system_panel' && (
            <div className="specs-list">
              <div className="spec-item">
                <span className="spec-label">Operating System</span>
                <span className="spec-val">
                  {data.operating_system || data.os || 'Unavailable'} {data.os_release || ''}
                </span>
              </div>
              <div className="spec-item">
                <span className="spec-label">Computer Name</span>
                <span className="spec-val">{data.hostname || data.computer_name || 'Unavailable'}</span>
              </div>
              <div className="spec-item">
                <span className="spec-label">Processor</span>
                <span className="spec-val">{data.processor || 'Unavailable'}</span>
              </div>
              <div className="spec-item">
                <span className="spec-label">Architecture</span>
                <span className="spec-val">{data.architecture || 'Unavailable'}</span>
              </div>
              {(data.total_ram_gb !== undefined || data.total_memory_gb !== undefined) && (
                <div className="spec-item">
                  <span className="spec-label">Physical Memory (RAM)</span>
                  <span className="spec-val">{data.total_ram_gb ?? data.total_memory_gb} GB</span>
                </div>
              )}
              {data.cpu_physical_cores !== undefined && (
                <div className="spec-item">
                  <span className="spec-label">CPU Cores</span>
                  <span className="spec-val">
                    {data.cpu_physical_cores} Physical / {data.cpu_logical_cores ?? 'N/A'} Logical
                  </span>
                </div>
              )}
              {data.os_version && (
                <div className="spec-item">
                  <span className="spec-label">OS Version</span>
                  <span className="spec-val">{data.os_version}</span>
                </div>
              )}
            </div>
          )}

          {/* STORAGE / DISK PANEL */}
          {type === 'disk_panel' && (
            <div className="drives-list">
              {(data.drives || []).map((drive, idx) => (
                <div key={idx} className="drive-card">
                  <div className="drive-header">
                    <span className="drive-name">Drive {drive.device || drive.mountpoint || 'C:'}</span>
                    <span className="drive-pct">{drive.usage_percent || 0}% used</span>
                  </div>
                  <div className="drive-progress-bar">
                    <div
                      className="drive-fill"
                      style={{ width: `${drive.usage_percent || 0}%` }}
                    ></div>
                  </div>
                  <div className="drive-details">
                    <span>{drive.free_gb || 0} GB free of {drive.total_gb || 0} GB</span>
                    <span className="drive-fs">{drive.filesystem || 'NTFS'}</span>
                  </div>
                </div>
              ))}
            </div>
          )}

          {type === 'storage_loading' && (
            <div className="storage-loading-state">
              <LoaderCircle className="storage-spinner" size={30} />
              <span>Reading live storage information...</span>
            </div>
          )}

          {type === 'storage_error' && (
            <div className="storage-error-state">
              <AlertCircle size={24} />
              <span>{data.error || 'Storage analysis is unavailable.'}</span>
            </div>
          )}

          {(type === 'storage_overview_panel' || type === 'drive_details_panel') && (
            <div className="drives-list">
              {renderResultList(data.drives, (drive) => (
                <div className="drive-card">
                  <div className="drive-header">
                    <span className="drive-name">{drive.mountpoint || drive.name || 'Unknown drive'}</span>
                    <span className="drive-pct">{drive.usage_percent || 0}% used</span>
                  </div>
                  <div className="drive-progress-bar">
                    <div className="drive-fill" style={{ width: `${drive.usage_percent || 0}%` }} />
                  </div>
                  <div className="drive-details">
                    <span>{drive.free_gb || 0} GB free of {drive.total_gb || 0} GB</span>
                    <span className="drive-fs">{drive.filesystem || 'Unknown'}</span>
                    <button
                      type="button"
                      onClick={() => onBrowseFolder(drive.mountpoint)}
                      title={`Browse ${drive.mountpoint}`}
                    >
                      Browse
                    </button>
                  </div>
                </div>
              ), 'drive')}
              {data.summary && (
                <div className="storage-summary-grid">
                  <div><span>Total</span><strong>{data.summary.total_gb || 0} GB</strong></div>
                  <div><span>Used</span><strong>{data.summary.used_gb || 0} GB</strong></div>
                  <div><span>Free</span><strong>{data.summary.free_gb || 0} GB</strong></div>
                  <div><span>Most free</span><strong>{data.summary.drive_with_most_free || 'Unavailable'}</strong></div>
                </div>
              )}
              {data.skipped_volumes?.length > 0 && (
                <div className="storage-partial-note">
                  {data.skipped_volumes.length} drive(s) were unavailable or permission restricted.
                </div>
              )}
            </div>
          )}

          {type === 'file_analysis_panel' && (
            <div className="storage-detail-grid">
              {data.limit_reached && (
                <div className="storage-partial-note">Folder metadata reached its configured item/depth limit.</div>
              )}
              {data.skipped_items > 0 && (
                <div className="storage-partial-note">{data.skipped_items} inaccessible or unsafe entries were skipped.</div>
              )}
              <div className="storage-stat"><span>Files</span><strong>{data.counts?.files ?? 0}</strong></div>
              <div className="storage-stat"><span>Folders</span><strong>{data.counts?.folders ?? 0}</strong></div>
              <div className="storage-stat"><span>Empty files</span><strong>{data.counts?.empty_files ?? 0}</strong></div>
              <div className="storage-stat"><span>Empty folders</span><strong>{data.counts?.empty_folders ?? 0}</strong></div>
              {renderResultList(data.extensions, (extension) => (
                <div className="storage-result-row">
                  <span>{extension.extension}</span>
                  <strong>{extension.file_count} files</strong>
                </div>
              ), 'extension')}
            </div>
          )}

          {type === 'largest_files_panel' && (
            <div className="storage-detail-grid">
              {data.limit_reached && <div className="storage-partial-note">Ranking stopped at its item budget.</div>}
              {data.skipped_items > 0 && <div className="storage-partial-note">{data.skipped_items} items were skipped.</div>}
              {renderResultList(data.largest_files, (file) => (
                <div className="storage-result-row">
                  <span title={file.path}>{file.name}</span>
                  <strong>{file.size_mb || 0} MB</strong>
                </div>
              ), 'largest-file')}
            </div>
          )}

          {type === 'largest_folders_panel' && (
            <div className="storage-detail-grid">
              {data.limit_reached && <div className="storage-partial-note">Ranking stopped at its item budget.</div>}
              {data.skipped_items > 0 && <div className="storage-partial-note">{data.skipped_items} items were skipped.</div>}
              {renderResultList(data.largest_folders, (folder) => (
                <div className="storage-result-row">
                  <span title={folder.path}>{folder.name}</span>
                  <strong>{folder.size_mb || 0} MB</strong>
                </div>
              ), 'largest-folder')}
            </div>
          )}

          {(type === 'applications_panel' || type === 'games_panel') && renderResultList(
            data.applications,
            (app) => (
              <div className="storage-app-row">
                <div>
                  <strong>{app.name}</strong>
                  <span>{app.publisher || 'Publisher unavailable'} {app.version ? `• ${app.version}` : ''}</span>
                </div>
                <strong>{app.size_mb != null ? `${app.size_mb} MB` : 'Size unavailable'}</strong>
              </div>
            ),
            'application',
          )}
          {(type === 'applications_panel' || type === 'games_panel') && (
            <>
              {data.limit_reached && <div className="storage-partial-note">Application inventory reached its result limit.</div>}
              {data.skipped_entries > 0 && <div className="storage-partial-note">{data.skipped_entries} registry entries could not be read.</div>}
            </>
          )}

          {type === 'duplicates_panel' && (
            <div className="storage-detail-grid">
              {data.scan_status && <div className="storage-stat"><span>Scan status</span><strong>{data.scan_status}</strong></div>}
              {data.stopped_reasons?.length > 0 && (
                <div className="storage-partial-note">Stopped due to: {data.stopped_reasons.join(', ')}</div>
              )}
              {data.skipped_items > 0 && <div className="storage-partial-note">{data.skipped_items} files or folders were skipped.</div>}
              <div className="storage-stat"><span>Duplicate groups</span><strong>{data.total_duplicate_groups ?? 0}</strong></div>
              <div className="storage-stat"><span>Potential duplicate size</span><strong>{data.potential_duplicate_size_mb ?? 0} MB</strong></div>
              {renderResultList(data.duplicate_groups, (group) => (
                <div className="storage-result-card">
                  <strong>{group.file_count} identical files</strong>
                  <span>{group.file_size_bytes || 0} bytes each</span>
                  {(group.files || []).slice(0, 5).map((file) => (
                    <span className="storage-path" key={file.path}>{file.path}</span>
                  ))}
                </div>
              ), 'duplicate')}
            </div>
          )}

          {type === 'recommendations_panel' && (
            <div className="storage-detail-grid">
              {data.partial && (
                <div className="storage-partial-note">
                  This report is partial because one or more bounded scans reached their limits.
                </div>
              )}
              {data.folder_analysis?.success === false && (
                <div className="storage-inline-error">
                  Folder analysis: {data.folder_analysis.error || 'Unavailable'}
                </div>
              )}
              {data.duplicate_analysis?.success === false && (
                <div className="storage-inline-error">
                  Duplicate analysis: {data.duplicate_analysis.error || 'Unavailable'}
                </div>
              )}
              {data.junk_analysis?.success === false && (
                <div className="storage-inline-error">
                  Candidate analysis: {data.junk_analysis.error || 'Unavailable'}
                </div>
              )}
              {renderResultList(data.recommendations, (item) => (
                <div className={`storage-result-card severity-${item.severity}`}>
                  <strong>{item.title}</strong>
                  <span>{item.reason}</span>
                  {item.action && <span className="storage-action">Action: {item.action}</span>}
                </div>
              ), 'recommendation')}
              {renderResultList(data.findings, (item) => (
                <div className={`storage-result-card severity-${item.severity}`}>
                  <strong>{item.title}</strong>
                  <span>{item.reason}</span>
                  {item.path && <span className="storage-path">{item.path}</span>}
                </div>
              ), 'finding')}
            </div>
          )}

          {type === 'storage_report_panel' && (
            <div className="storage-detail-grid">
              <div className="storage-path">{data.folder_path}</div>
              {data.partial && (
                <div className="storage-partial-note">
                  Partial report: one or more scans reached a configured item, byte, or time budget.
                </div>
              )}
              {data.folder_analysis?.success === false && (
                <div className="storage-inline-error">
                  Folder analysis: {data.folder_analysis.error || 'Unavailable'}
                </div>
              )}
              {data.storage_inventory?.summary && (
                <div className="storage-summary-grid">
                  <div><span>Total capacity</span><strong>{data.storage_inventory.summary.total_gb} GB</strong></div>
                  <div><span>Used</span><strong>{data.storage_inventory.summary.used_gb} GB</strong></div>
                  <div><span>Available</span><strong>{data.storage_inventory.summary.free_gb} GB</strong></div>
                </div>
              )}
              <div className="storage-stat">
                <span>Findings / recommendations</span>
                <strong>{data.findings?.length ?? 0} / {data.recommendations?.length ?? 0}</strong>
              </div>
              {renderResultList(data.findings, (finding) => (
                <div className={`storage-result-card severity-${finding.severity}`}>
                  <strong>{finding.title}</strong>
                  <span>{finding.reason}</span>
                  {finding.path && <span className="storage-path">{finding.path}</span>}
                </div>
              ), 'report-finding')}
              {renderResultList(data.recommendations, (recommendation) => (
                <div className={`storage-result-card severity-${recommendation.severity}`}>
                  <strong>{recommendation.title}</strong>
                  <span>{recommendation.reason}</span>
                  {recommendation.action && <span className="storage-action">{recommendation.action}</span>}
                </div>
              ), 'report-recommendation')}
            </div>
          )}

          {type === 'folder_hierarchy_panel' && (
            <div>
              {data.folder_path ? (
                <div className="storage-hierarchy-root">
                  <Folder size={18} />
                  <strong>{data.folder_path}</strong>
                  {data.limit_reached && <span className="storage-partial-note">The initial child list reached a browsing limit.</span>}
                  <FolderTreeNode
                    item={{ name: data.folder_name || data.folder_path, path: data.folder_path }}
                    onLoadChildren={onLoadHierarchyChildren}
                    initialChildren={data.folders || []}
                    initialHasMore={Boolean(data.has_more)}
                    initialNextOffset={data.next_offset}
                  />
                </div>
              ) : (
                <div className="storage-empty-state">No folder hierarchy data returned.</div>
              )}
            </div>
          )}

          {type === 'memory_panel' && (
            <div className="memory-panel">
              <div className="memory-summary">
                <div className="memory-usage-ring" style={{ '--usage': `${data.usage_percent || 0}%` }}>
                  <span>{data.usage_percent || 0}%</span>
                </div>
                <div className="memory-summary-values">
                  <div className="info-row">
                    <span className="label">Used:</span>
                    <span className="value">{data.used_gb || 0} GB</span>
                  </div>
                  <div className="info-row">
                    <span className="label">Available:</span>
                    <span className="value">{data.available_gb || 0} GB</span>
                  </div>
                  <div className="info-row">
                    <span className="label">Total:</span>
                    <span className="value">{data.total_gb || 0} GB</span>
                  </div>
                  <div className="info-row">
                    <span className="label">Pressure:</span>
                    <span className="value status-highlight">{data.pressure || status || 'Normal'}</span>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* PROCESSES PANEL */}
          {type === 'process_panel' && (
            <div className="process-list">
              {data.top_cpu?.length > 0 && (
                <section>
                  <h4>Top CPU Consuming Applications:</h4>
                  {data.top_cpu.slice(0, 5).map((process, idx) => (
                    <div key={`cpu-${process.pid || idx}`} className="process-item">
                      <span className="p-name">{process.name} (PID: {process.pid})</span>
                      <span className="p-usage">{process.cpu_percent}% CPU</span>
                    </div>
                  ))}
                </section>
              )}
              {data.top_memory?.length > 0 && (
                <section>
                  <h4>Top Memory Consuming Applications:</h4>
                  {data.top_memory.slice(0, 5).map((process, idx) => (
                    <div key={`memory-${process.pid || idx}`} className="process-item">
                      <span className="p-name">{process.name} (PID: {process.pid})</span>
                      <span className="p-usage">{process.memory_rss_mb ?? process.memory_mb} MB</span>
                    </div>
                  ))}
                </section>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
