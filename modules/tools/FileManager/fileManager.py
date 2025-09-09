import os
import re
import tarfile
from typing import Literal, TextIO, BinaryIO, List, Union

OpenMode = Literal['r', 'r+', 'w', 'w+', 'a', 'a+', 'rb', 'rb+', 'wb', 'wb+', 'ab', 'ab+']

def open_file(file_path: str, mode: OpenMode) -> TextIO | BinaryIO:
    """
    Safely opens a file with validation.
    
    Args:
        file_path: Path to the file
        mode: Opening mode (must be one of valid modes)
    
    Returns:
        File object
    
    Raises:
        OSError: If path doesn't exist (for read modes)
        ValueError: If invalid mode is provided
    """
    if mode in ('r', 'r+', 'rb', 'rb+') and not os.path.exists(file_path):
        raise OSError(f"The path '{file_path}' doesn't exist")
    
    valid_modes = ('r', 'r+', 'w', 'w+', 'a', 'a+', 'rb', 'rb+', 'wb', 'wb+', 'ab', 'ab+')
    if mode not in valid_modes:
        raise ValueError(f"Invalid mode '{mode}'. Use one of: {valid_modes}")
    
    return open(file_path, mode=mode)

def get_files_with_pattern(dir_path: str, pattern: str, extract_tar: bool = False) -> List[Union[str, List[str]]]:
    """
    Get files matching pattern, with support for .tar.gz extraction
    
    Args:
        dir_path: Directory path or path to .tar.gz file
        pattern: Regex pattern to match files
        extract_tar: Whether to extract .tar.gz files (default: False)
    
    Returns:
        List of matched files or list of extracted files from archives
    
    Raises:
        OSError: If path doesn't exist
        ValueError: If invalid pattern or tar extraction fails
    """
    # Validate path
    if not os.path.exists(dir_path):
        raise OSError(f"Path '{dir_path}' doesn't exist")
    
    # Validate pattern
    try:
        compiled_pattern = re.compile(pattern)
    except re.error as e:
        raise ValueError(f"Invalid regex pattern: {e}")

    # Handle .tar.gz file directly
    if dir_path.endswith('.tar.gz'):
        return extract_and_match_from_tar(dir_path, compiled_pattern)

    # Normal directory processing
    matched_files = []
    
    for root, _, files in os.walk(dir_path):
        for filename in files:
            file_path = os.path.join(root, filename)
            
            # Handle .tar.gz files in directory
            if filename.endswith('.tar.gz'):
                if extract_tar:
                    matched_files.extend(extract_and_match_from_tar(file_path, compiled_pattern))
                elif compiled_pattern.search(filename):
                    matched_files.append(file_path)
            elif compiled_pattern.search(filename):
                matched_files.append(file_path)
    
    return matched_files

def extract_and_match_from_tar(tar_path: str, pattern: re.Pattern) -> List[str]:
    """Extract files from tar.gz and match against pattern"""
    matched_files = []
    
    try:
        with tarfile.open(tar_path, 'r:gz') as tar:
            for member in tar.getmembers():
                if member.isfile() and pattern.search(member.name):
                    # Extract to temporary location
                    extract_path = os.path.join('/tmp', os.path.basename(tar_path) + '_extracted')
                    os.makedirs(extract_path, exist_ok=True)
                    
                    tar.extract(member, path=extract_path)
                    matched_files.append(os.path.join(extract_path, member.name))
    
    except (tarfile.TarError, OSError) as e:
        raise ValueError(f"Failed to extract {tar_path}: {e}")
    
    return matched_files
