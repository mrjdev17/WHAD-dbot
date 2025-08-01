"""
File Management Service
Handles Excel file generation, cleanup, and download management
"""
import os
import time
import threading
from typing import Optional
from legacy_whad import log_info, log_warn, log_error


class FileManager:
    """Manages file operations for WHAD application"""
    
    def __init__(self, upload_folder: str = 'temp_excel_files'):
        self.upload_folder = upload_folder
        self._ensure_upload_folder()
    
    def _ensure_upload_folder(self):
        """Ensure upload folder exists"""
        if not os.path.exists(self.upload_folder):
            os.makedirs(self.upload_folder)
            log_info(f"Created upload folder: {self.upload_folder}")
    
    def schedule_file_deletion(self, file_path: str, delay_minutes: int = 30):
        """Schedule a file for deletion after specified delay"""
        def delete_file():
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    log_info(f"🗑️ Auto-deleted Excel file after {delay_minutes} minutes: {os.path.basename(file_path)}")
            except Exception as e:
                log_warn(f"Failed to auto-delete file {file_path}: {e}")
        
        # Schedule deletion
        timer = threading.Timer(delay_minutes * 60, delete_file)
        timer.daemon = True  # Dies when main thread dies
        timer.start()
        log_info(f"⏰ Scheduled deletion of {os.path.basename(file_path)} in {delay_minutes} minutes")
    
    def delete_file_immediately(self, file_path: str, delay_seconds: float = 2.0):
        """Delete file immediately after download with small delay"""
        def delete_file():
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    log_info(f"✅ Immediately deleted Excel file after download: {os.path.basename(file_path)}")
            except Exception as e:
                log_warn(f"Failed to delete file immediately {file_path}: {e}")
        
        # Schedule deletion with delay to ensure download completes
        timer = threading.Timer(delay_seconds, delete_file)
        timer.daemon = True
        timer.start()
    
    def cleanup_old_files(self, max_age_hours: int = 24) -> int:
        """Clean up old files in the upload folder"""
        try:
            if not os.path.exists(self.upload_folder):
                return 0
            
            current_time = time.time()
            max_age_seconds = max_age_hours * 3600
            deleted_count = 0
            
            for filename in os.listdir(self.upload_folder):
                file_path = os.path.join(self.upload_folder, filename)
                
                try:
                    # Check if file is older than max age
                    if os.path.isfile(file_path):
                        file_age = current_time - os.path.getmtime(file_path)
                        if file_age > max_age_seconds:
                            os.remove(file_path)
                            deleted_count += 1
                            log_info(f"Cleaned up old file: {filename}")
                except Exception as e:
                    log_warn(f"Error cleaning up file {filename}: {e}")
            
            if deleted_count > 0:
                log_info(f"Cleaned up {deleted_count} old files")
            
            return deleted_count
            
        except Exception as e:
            log_error(f"Error during file cleanup: {e}")
            return 0
    
    def get_file_stats(self) -> dict:
        """Get statistics about files in upload folder"""
        try:
            if not os.path.exists(self.upload_folder):
                return {
                    'total_files': 0,
                    'total_size_mb': 0.0,
                    'oldest_file': None,
                    'newest_file': None
                }
            
            files = []
            total_size = 0
            
            for filename in os.listdir(self.upload_folder):
                file_path = os.path.join(self.upload_folder, filename)
                if os.path.isfile(file_path):
                    stat = os.stat(file_path)
                    files.append({
                        'name': filename,
                        'size': stat.st_size,
                        'modified': stat.st_mtime
                    })
                    total_size += stat.st_size
            
            if not files:
                return {
                    'total_files': 0,
                    'total_size_mb': 0.0,
                    'oldest_file': None,
                    'newest_file': None
                }
            
            # Sort by modification time
            files.sort(key=lambda x: x['modified'])
            
            return {
                'total_files': len(files),
                'total_size_mb': round(total_size / (1024 * 1024), 2),
                'oldest_file': files[0]['name'],
                'newest_file': files[-1]['name']
            }
            
        except Exception as e:
            log_error(f"Error getting file stats: {e}")
            return {
                'total_files': 0,
                'total_size_mb': 0.0,
                'oldest_file': None,
                'newest_file': None,
                'error': str(e)
            }
    
    def file_exists(self, filename: str) -> bool:
        """Check if file exists in upload folder"""
        file_path = os.path.join(self.upload_folder, filename)
        return os.path.exists(file_path) and os.path.isfile(file_path)
    
    def get_file_path(self, filename: str) -> Optional[str]:
        """Get full path to file if it exists"""
        file_path = os.path.join(self.upload_folder, filename)
        if self.file_exists(filename):
            return file_path
        return None
    
    def get_safe_filename(self, filename: str) -> str:
        """Generate a safe filename by removing/replacing problematic characters"""
        import re
        # Remove or replace problematic characters
        safe_name = re.sub(r'[<>:"/\\|?*]', '_', filename)
        # Limit length
        if len(safe_name) > 255:
            name, ext = os.path.splitext(safe_name)
            safe_name = name[:255-len(ext)] + ext
        return safe_name 