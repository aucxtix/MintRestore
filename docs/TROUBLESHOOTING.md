# Troubleshooting Guide

## Desktop or Panel Icons Look Unchanged After Restore

1. Rebuild icon cache if needed:
   ```bash
   gtk-update-icon-cache -f -t ~/.icons/<your-icon-theme>
   ```
2. Restart Nemo desktop icons:
   ```bash
   killall nemo-desktop && nemo-desktop &
   ```
3. Refresh Cinnamon panel: press `Alt+F2`, type `r`, and press `Enter`.

## GitHub Push Rejected Due to Large File Limit

MintRestore enforces a 50 MB default file-size guard (`max_file_size_mb` in `~/.config/mintrestore/settings.json`). Enable Git LFS in settings (`enable_git_lfs: true`) or add large media patterns to `exclude_patterns`.

## Rollback a Failed or Unwanted Restore

Every non-dry-run restore writes a timestamped rollback snapshot under `~/.local/share/mintrestore/rollbacks/` and logs its path in the restore report.
